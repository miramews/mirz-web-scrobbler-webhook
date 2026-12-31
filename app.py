import json
import os
from datetime import datetime, timedelta, timezone
from functools import wraps

import psycopg2
from psycopg2.extras import RealDictCursor
from flask import Flask, abort, jsonify, render_template, request

app = Flask(__name__)
DATABASE_URL = os.environ.get("DATABASE_URL", "")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")
ARCHIVE_PASSWORD = os.environ.get("ARCHIVE_PASSWORD", "")


def _env_int(name, default):
    try:
        return int(os.environ.get(name, "") or default)
    except ValueError:
        return default


RETENTION_DAYS = _env_int("RETENTION_DAYS", 30)
PAGE_LIMIT = _env_int("PAGE_LIMIT", 2000)
MYT = timezone(timedelta(hours=8), "MYT")


def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured. Connect the Render PostgreSQL database.")
    return psycopg2.connect(DATABASE_URL, sslmode="require")


def init_db():
    with db() as conn, conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS scrobbles (
                id BIGSERIAL PRIMARY KEY,
                artist TEXT NOT NULL,
                track TEXT NOT NULL,
                album TEXT,
                album_artist TEXT,
                played_at TIMESTAMPTZ,
                duration INTEGER,
                source TEXT,
                track_url TEXT,
                artwork_url TEXT,
                raw_json JSONB,
                received_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                UNIQUE (artist, track, played_at)
            )
        """)


def prune_old_scrobbles(cur):
    cur.execute(
        "DELETE FROM scrobbles WHERE COALESCE(played_at, received_at) < NOW() - make_interval(days => %s)",
        (RETENTION_DAYS,),
    )


def day_label(day):
    if day is None:
        return "Undated"
    return f"{day:%A} {day.day} {day:%B}"


def group_by_day(rows):
    days = []
    by_key = {}
    for row in rows:
        utc = row["played_at"]
        if isinstance(utc, datetime) and utc.tzinfo is None:
            utc = utc.replace(tzinfo=timezone.utc)
        myt = utc.astimezone(MYT) if utc else None
        row["utc"] = utc
        row["myt"] = myt
        key = myt.date() if myt else None
        group = by_key.get(key)
        if group is None:
            group = {"label": day_label(key), "tracks": []}
            by_key[key] = group
            days.append(group)
        group["tracks"].append(row)
    return days


def archive_auth():
    if not ARCHIVE_PASSWORD:
        # Fail closed: do not accidentally expose the listening history.
        return False
    auth = request.authorization
    return bool(auth and auth.password == ARCHIVE_PASSWORD)


def require_archive_auth(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not archive_auth():
            return ("Archive is private. Sign in using any username and your Render ARCHIVE_PASSWORD.",
                    401, {"WWW-Authenticate": 'Basic realm="Personal Scrobble Archive"'})
        return view(*args, **kwargs)
    return wrapped


@app.get("/")
@require_archive_auth
def index():
    try:
        init_db()
        search = request.args.get("q", "").strip()[:100]
        with db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            if search:
                pattern = "%" + search + "%"
                cur.execute("""
                    SELECT artist, track, album, played_at, duration, source, artwork_url, track_url
                    FROM scrobbles
                    WHERE artist ILIKE %s OR track ILIKE %s OR album ILIKE %s
                    ORDER BY played_at DESC NULLS LAST, id DESC LIMIT %s
                """, (pattern, pattern, pattern, PAGE_LIMIT))
            else:
                cur.execute("""
                    SELECT artist, track, album, played_at, duration, source, artwork_url, track_url
                    FROM scrobbles
                    ORDER BY played_at DESC NULLS LAST, id DESC LIMIT %s
                """, (PAGE_LIMIT,))
            rows = cur.fetchall()
            cur.execute("SELECT COUNT(*) AS total FROM scrobbles")
            total = cur.fetchone()["total"]
        days = group_by_day(rows)
        return render_template("index.html", days=days, error=None, search=search, total=total,
                               page_limit=PAGE_LIMIT, retention_days=RETENTION_DAYS)
    except Exception:
        app.logger.exception("Archive page could not load")
        return render_template("index.html", days=[], error="The database is not ready or could not be reached.",
                               search=request.args.get("q", ""), total=0,
                               page_limit=PAGE_LIMIT, retention_days=RETENTION_DAYS), 500


@app.get("/health")
def health():
    return jsonify(status="ok")


@app.post("/webhook/<secret>")
def webhook(secret):
    if not WEBHOOK_SECRET or secret != WEBHOOK_SECRET:
        return jsonify(status="ignored"), 200

    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(status="ignored", reason="JSON body expected"), 200

    # Web Scrobbler sends several event types. Save only completed scrobble events.
    if payload.get("eventName") != "scrobble":
        return jsonify(status="ok", ignored=True), 200

    data = payload.get("data") or {}
    songs = data.get("songs") or ([data["song"]] if isinstance(data.get("song"), dict) else [])
    if not isinstance(songs, list):
        songs = []

    init_db()
    saved = 0
    with db() as conn, conn.cursor() as cur:
        for song in songs:
            if not isinstance(song, dict):
                continue
            processed = song.get("processed") or {}
            parsed = song.get("parsed") or {}
            metadata = song.get("metadata") or {}
            artist = processed.get("artist") or parsed.get("artist")
            track = processed.get("track") or parsed.get("track")
            if not artist or not track:
                continue

            timestamp = metadata.get("startTimestamp")
            try:
                played_at = datetime.fromtimestamp(float(timestamp), timezone.utc) if timestamp else None
            except (ValueError, TypeError, OverflowError):
                played_at = None

            duration = parsed.get("duration") or processed.get("duration")
            try:
                duration = int(float(duration)) if duration else None
            except (ValueError, TypeError, OverflowError):
                duration = None

            source = song.get("connectorLabel") or metadata.get("label")
            track_url = metadata.get("trackUrl")
            artwork = parsed.get("trackArt") or metadata.get("trackArtUrl")
            album = processed.get("album") or parsed.get("album")
            album_artist = processed.get("albumArtist") or parsed.get("albumArtist")

            cur.execute("""
                INSERT INTO scrobbles
                    (artist, track, album, album_artist, played_at, duration, source, track_url, artwork_url, raw_json)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (artist, track, played_at) DO NOTHING
            """, (artist, track, album, album_artist, played_at, duration, source,
                  track_url, artwork, json.dumps(song)))
            saved += cur.rowcount

        prune_old_scrobbles(cur)

    return jsonify(status="ok", received=len(songs), stored=saved), 200


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
