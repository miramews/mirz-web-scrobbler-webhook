# Scrobble Archive

A small personal webhook receiver and scrobble-history page for Web Scrobbler.

## Deploy to Render

1. In Render, choose **New > Blueprint** and connect this GitHub repository.
2. Render reads `render.yaml` and provisions the web service and PostgreSQL database.
3. In the service's Environment settings, copy the generated `WEBHOOK_SECRET` value. Keep it private.
4. After deployment, your receiver URL is `https://YOUR-RENDER-SERVICE.onrender.com/webhook/YOUR_WEBHOOK_SECRET`.
5. In Web Scrobbler, add that URL in Settings > Connections > Webhooks (wording may vary).
6. Scrobble a track, then visit the service's homepage to see your archive.

## Notes

- Receives Web Scrobbler's JSON webhook; stores only `scrobble` events, not now-playing/pause/love events.
- Uses processed track and artist metadata, and stores album, timestamp, duration, source and artwork when provided.
- Database uniqueness prevents duplicate inserts for the same artist/title/time.
- `/health` is a simple health-check endpoint.
- Never commit your webhook secret or database credentials.
- This is a personal starter app; add dashboard authentication before sharing the URL publicly.
