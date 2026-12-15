# RideSync

RideSync is a real-time group ride tracking application. This repository is organised as a small monorepo so the web client and API can evolve independently while sharing one development workflow.

## Structure

- `frontend/` — React, Vite, and TypeScript web application.
- `backend/` — FastAPI service.
- `docker-compose.yml` — local multi-service development environment.

## Prerequisites

- Node.js 20+
- Python 3.12+
- Docker Desktop (optional, for containerised development)

## Run locally

Start the frontend:

```bash
cd frontend
npm install
npm run dev
```

The frontend is served at `http://localhost:5176` by default.

Before starting it, copy `.env.example` to `.env` and set the Google Maps values. Create a browser key in Google Cloud, enable the **Maps JavaScript API**, and restrict the key to your development and production HTTP referrers. Create and provide a Google Maps Map ID; it is required for the modern Advanced Marker used for the current-location pin.

In a second terminal, start the backend:

```bash
docker compose up -d database
cd backend
python -m venv .venv
.venv\\Scripts\\activate
pip install -e .[dev]
alembic upgrade head
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

The API liveness endpoint is available at `http://localhost:8000/health`. Backend settings are read from environment variables. For local browser access, set `BACKEND_CORS_ORIGINS` to a comma-separated list of permitted frontend origins; production deployments should use only their explicit HTTPS origins.

The database readiness endpoint is available at `http://localhost:8000/health/database`. For local containerised development, Docker Compose starts PostgreSQL 16 with a persistent named volume on host port `5436` by default, avoiding occupied local PostgreSQL ports. The default development credentials are listed in `.env.example`; use unique secrets in every non-local environment.

Apply `alembic upgrade head` as an explicit deployment step before starting a production API release. This keeps schema changes observable and separate from application startup.

Prometheus-compatible HTTP metrics are available at `http://localhost:8000/metrics`. Responses include an `X-Request-ID` header which is also included in structured logs, enabling correlation between browser/API errors and collected logs.

Alternatively, copy `.env.example` to `.env` and run:

```bash
docker compose up --build
```

## Android app

The Android app wraps the web client with [Capacitor](https://capacitorjs.com/) and adds a native foreground service, so riders keep sharing their location while Google Maps (or any other app) is open or the phone is locked. A small floating bubble is drawn over other apps showing the group's state at a glance — colour for status (green together, orange spread out, red lost signal or offline) and one number for the furthest rider — with vibration and a tone when the state changes.

Requirements: Android Studio (bundles the JDK and Android SDK) and an emulator or a phone with USB debugging enabled.

```bash
cp .env.android.example .env.android   # set VITE_API_BASE_URL for the emulator or your phone
docker compose up -d                   # API on the host port from BACKEND_PORT
cd frontend
npm install
npm run android:sync                   # build the web app and copy it into android/
npm run android:open                   # open in Android Studio, then Run
```

The emulator reaches the host machine at `10.0.2.2`; a physical phone must be on the same Wi-Fi and use the PC's LAN address (allow the API port through the Windows firewall). Debug builds allow plain HTTP to the development API; release builds require HTTPS. The Google Maps browser key must also allow the `http://localhost/*` referrer, which is the app's WebView origin.

After joining a ride, the app asks for location and notification permission, and offers a button to allow the status bubble ("Display over other apps"). Tracking runs as a location foreground service started while the app is visible, so the separate background-location permission is not needed.

## Milestone status

Milestone 8 adds a native Android app whose background service keeps sharing location while riders navigate in another app, with a glanceable group-status bubble drawn over it. Since Milestone 7, leaving a ride and sharing a location require the participant access token issued on joining. Ride and participant data persists in PostgreSQL; live WebSocket connections and latest locations remain intentionally process-local. User accounts and horizontally scalable WebSocket infrastructure have not yet been implemented.

## Progress

### Milestone 3 — Google Maps location view

The frontend displays a full-screen Google Map, requests browser geolocation, and marks the rider's current location.

![RideSync Google Maps location view](docs/images/milestone-3-map.png.png)

### Milestone 4 — Ride session workflow

Riders can create a session, join it with a display name, leave it, and share a join link through the map overlay. The browser share sheet supports WhatsApp and other installed sharing apps; a clipboard fallback is used where native sharing is unavailable. The React client communicates with the versioned FastAPI ride-session API; state remains in memory while persistence and real-time updates are deferred to later milestones.

![RideSync ride session controls](docs/images/milestone-4-ride-session.png)

### Milestone 5 — Real-time location sharing

Joined riders share their current browser location with active participants in the same ride. New participants receive a snapshot of current locations, and the client reconnects after transient connection loss.

### Milestone 6 — Persistent ride sessions

Ride sessions and participants are stored in PostgreSQL through transactional SQLAlchemy services. Alembic tracks the database schema, with migrations run explicitly before application deployment.

### Milestone 7 — Participant access tokens

Joining a ride returns a one-time `access_token`; only its SHA-256 hash is stored. Clients send it as an `Authorization: Bearer` header when leaving a ride, and as the first WebSocket message (`{"type": "auth", "token": "..."}`) before location sharing begins — browsers cannot set WebSocket headers, and query-string tokens would leak into access logs. Unauthenticated sockets are closed with code `1008` after an invalid first message or a 10-second timeout. Participants created before this migration cannot authenticate and must rejoin.

### Milestone 8 — Native Android tracking and navigation overlay

A Capacitor Android app adds a location foreground service that reports through `POST /api/v1/rides/{ride_id}/participants/{participant_id}/locations`; each report returns the other riders' latest locations, so a single request both sends and receives. The service summarises the group into a glanceable status shown in a draggable overlay bubble over navigation apps, in the ongoing notification, and through vibration and sound on changes. The joined ride is kept on the device so reopening the app from the bubble resumes it.
