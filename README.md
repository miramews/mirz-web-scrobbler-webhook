# Personal Scrobble Archive

A small private listening-history page that receives Web Scrobbler webhook events and stores completed scrobbles in PostgreSQL.

## What it does

- Stores completed `scrobble` events only (not now-playing, pause, or love events).
- Handles Web Scrobbler payloads containing one song or a batch of songs.
- Keeps artist, track, album, album artist, play time, duration, source, track link, cover art, and the original song data.
- Avoids duplicate inserts for the same artist, track, and timestamp.
- Provides a dark archive page with search across artist, track, and album.
- Protects the archive page with a password. The webhook URL has its own secret.

## Deploy on Render (beginner-friendly)

1. Sign in to Render and choose **New +** then **Blueprint**.
2. Connect GitHub and select **miramews/mirz-web-scrobbler-webhook**.
3. Render will read `render.yaml` and create a Python web service plus a PostgreSQL database. Approve the setup.
4. Wait for the service to finish deploying. Render generates two private values: `WEBHOOK_SECRET` and `ARCHIVE_PASSWORD`. Find them in the service's **Environment** page. Do not share or post them.
5. Your webhook address is your service's public address followed by `/webhook/` and the value of `WEBHOOK_SECRET`. Example shape: `https://your-service.onrender.com/webhook/your-secret` (this is a format example, not a real URL).
6. In the Web Scrobbler extension settings, add the new webhook URL. Keep your existing B-CD setup intact; this archive is an additional receiver if your extension settings support multiple webhook/scrobbler connections.
7. To open your archive, visit the service's main URL. When the browser asks you to sign in, use any username and the value of `ARCHIVE_PASSWORD` as the password.
8. Play and scrobble a track, then refresh the archive page.

## Security and privacy

- Do not put webhook or archive passwords in this repository or share them publicly.
- The archive page requires a password; the receiver accepts only the generated webhook secret.
- The raw Web Scrobbler song payload is retained in the database for possible future features.
- This is a personal starter project, not a public multi-user service.

## Troubleshooting

- `/health` should show a small JSON response with `status: ok`.
- If the archive says the database is unavailable, check that Render created the PostgreSQL database and attached `DATABASE_URL`.
- Web Scrobbler's webhook API expects the receiver to respond with HTTP 200. This app returns 200 for valid-secret webhook requests, including event types it doesn't store.
- Web Scrobbler webhook documentation: https://github.com/web-scrobbler/web-scrobbler/wiki/Webhook-API
