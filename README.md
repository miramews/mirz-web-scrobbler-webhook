# Personal Scrobble Archive

A small private listening-history page that receives Web Scrobbler webhook events and stores completed scrobbles in Supabase PostgreSQL.

## Free hosting setup: Render + Supabase

This project does not need a Render Blueprint or a Render database. Create the database in Supabase, then create a regular free web service in Render.

### 1. Create the Supabase database

1. Sign up at https://supabase.com/ and create a new project on the Free plan.
2. Choose a project name and database password. Save the database password somewhere private.
3. Wait for the database to finish provisioning.
4. Open **Connect** (or **Project Settings → Database**) and find the connection string.
5. For a Render-hosted app, use the **Session pooler** connection string if available. It is generally the easiest option when the hosting service needs IPv4 connectivity. Choose the URI format.
6. Replace the password placeholder with your actual database password. If the password has special characters, use the URL-encoded version Supabase provides.
7. Keep the complete connection string private. It is a database credential.

### 2. Create the free Render web service

1. Open https://render.com/ and choose **New + → Web Service** (not Blueprint).
2. Connect GitHub and select `miramews/mirz-web-scrobbler-webhook`.
3. Set the service name to something like `mirz-scrobbler-archive`.
4. Runtime/language: **Python 3**.
5. Branch: **main**.
6. Build command: `pip install -r requirements.txt`
7. Start command: `gunicorn app:app`
8. Select the **Free** instance type.
9. Before deploying, add these environment variables in the Environment section:
   - `DATABASE_URL` — your Supabase PostgreSQL connection URI
   - `WEBHOOK_SECRET` — generate a long random secret, or use Render's Generate option
   - `ARCHIVE_PASSWORD` — create a separate strong password for viewing the archive
10. Click **Create Web Service** and wait for the first deploy to finish.

### 3. Connect Web Scrobbler

Your Render service gets an address like `https://your-service.onrender.com`.

The webhook address format is:

`https://your-service.onrender.com/webhook/YOUR_WEBHOOK_SECRET`

Replace the example service name and secret with your own values. In Web Scrobbler's extension settings, add this webhook URL. Keep your existing B-CD integration as it is; this archive is a separate receiver, provided Web Scrobbler supports configuring both destinations in your setup.

### 4. Open the archive

Visit the Render service's main address. The browser will ask you to sign in:
- Username: anything you like
- Password: the value you set for `ARCHIVE_PASSWORD`

Scrobble a song and refresh the archive page to see it.

## What it does

- Stores completed `scrobble` events only (not now-playing, pause, or love events).
- Handles one-song and multi-song Web Scrobbler payloads.
- Saves artist, track, album, album artist, timestamp, duration, source, track link, artwork, and the raw song payload.
- Avoids duplicate inserts for matching artist, track, and timestamp.
- Offers a dark history page with search by artist, track, or album.
- Protects the archive page with a password and the webhook with its own secret.

## Free-tier caveats

- Render Free web services sleep after 15 minutes without incoming traffic and can take about a minute to wake up.
- Supabase Free databases have 500 MB of database storage and may pause after about a week of low activity. If paused, resume the project from Supabase Dashboard; data is retained during the restore window.
- Supabase Free does not include automatic database backups. Export your listening history occasionally if it matters to you.
- This is a personal hobby archive, not a hardened public service.

## Troubleshooting

- `/health` should return JSON containing `status: ok`.
- If the page reports a database issue, check the Render `DATABASE_URL` value and confirm the Supabase project is active.
- Use the Supabase Session pooler connection string if a direct database connection cannot be reached from Render.
- Never commit webhook secrets, archive passwords, or database connection strings to GitHub.

Web Scrobbler webhook docs: https://github.com/web-scrobbler/web-scrobbler/wiki/Webhook-API
