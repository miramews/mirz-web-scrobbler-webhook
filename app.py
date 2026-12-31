import os
import json
from datetime import datetime, timezone
from flask import Flask, request, jsonify, render_template
import psycopg2
from psycopg2.extras import RealDictCursor

app = Flask(__name__)
DATABASE_URL = os.environ.get("DATABASE_URL", "")
WEBHOOK_SECRET = os.environ.get("WEBHOOK_SECRET", "")

def db():
    if not DATABASE_URL:
        raise RuntimeError("DATABASE_URL is not configured. Add a Render PostgreSQL database and set DATABASE_URL.")
    return psycopg2.connect(DATABASE_URL)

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

@app.get("/")
def index():
    try:
        init_db()
        with db() as conn, conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("SELECT artist, track, album, played_at, duration, source, artwork_url FROM scrobbles ORDER BY played_at DESC NULLS LAST, id DESC LIMIT 500")
            rows = cur.fetchall()
        return render_template("index.html", tracks=rows, error=None)
    except Exception as exc:
        return render_template("index.html", tracks=[], error=str(exc)), 500

@app.get("/health")
def health():
    return jsonify(status="ok")

@app.post("/webhook/<secret>")
def webhook(secret):
    if not WEBHOOK_SECRET or secret != WEBHOOK_SECRET:
        return jsonify(error="unauthorized"), 401
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        return jsonify(error="Expected JSON body"), 400
    if payload.get("eventName") != "scrobble":
        return jsonify(status="ignored", event=payload.get("eventName")), 200

    data = payload.get("data") or {}
    songs = data.get("songs") or ([data["song"]] if data.get("song") else [])
    saved = 0
    init_db()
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
            played_at = datetime.fromtimestamp(timestamp, timezone.utc) if timestamp else None
            duration = parsed.get("duration") or processed.get("duration")
            source = song.get("connectorLabel")
            track_url = metadata.get("trackUrl")
            artwork = parsed.get("trackArt") or metadata.get("trackArtUrl")
            cur.execute("""
                INSERT INTO scrobbles (artist, track, album, album_artist, played_at, duration, source, track_url, artwork_url, raw_json)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                ON CONFLICT (artist, track, played_at) DO NOTHING
            """, (artist, track, processed.get("album") or parsed.get("album"),
                  processed.get("albumArtist") or parsed.get("albumArtist"),
                  played_at, duration, source, track_url, artwork, json.dumps(song)))
            saved += cur.rowcount
    return jsonify(status="ok", received=len(songs), stored=saved), 200

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))
