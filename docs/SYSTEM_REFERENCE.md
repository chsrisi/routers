# System reference (v0.1.0, PoC)

Current behaviour. The code wins when this and the code disagree.

## 1. Map

```text
frontend/android  Kotlin + Compose, the operations phone   ─┐  /api/device/*  (device key)
frontend/console  Vue 3 + Naive UI + Leaflet, behind nginx ─┤  /api/admin/*, /api/auth/login, WS /api/admin/ws (admin token)
backend           FastAPI + SQLAlchemy + Alembic           ─┴─ PostgreSQL 17 + PostGIS
```

`compose.yaml`: `db` (postgis/postgis), `server` (backend), `console` (nginx, port 8090, proxies
`/api` incl. WebSocket). The phone's server address is the console's address.

## 2. Data model (`backend/src/models.py`)

devices (key hash, last heartbeat/point) · places (kind, radius, watched, max dwell, geom) ·
routes → route_stops (ordered checkpoints, position copied) · shifts (day, started/ended by,
route, odometer and fuel readings, gps_km, summary) · points (geom, accuracy, speed, mock) ·
heartbeats · device_events · photos (files under PHOTO_DIR) · flags (unique per shift + key,
review status and note).

Every phone item carries a `client_id` UUID: a resent batch is ignored.

## 3. Shifts

- **Phone** (`ShiftControl`): auto start at OPS_START once a day (not after a manual end that
  day, not if one is open); manual start any time; auto end at OPS_END; manual end asks for the
  end photos. The phone is the source of truth for tracking and tells the server when it can
  (`startPending`, `endPending`).
- **Server**: `POST /api/device/shift/start` is idempotent (returns the open shift). The
  scheduler closes open shifts at OPS_END of their day (`ended_by=server`). The console can end
  one. The phone follows a server-side close on its next `/today`.
- Items are put in the shift whose time span holds their timestamp (±5 min). **Points outside
  every shift are dropped**; heartbeats and events are kept without a shift.

## 4. Phone

- `TrackerService`: GPS fixes every 5 s (network every 30 s as fallback), kept by `Sampler`
  (10 s while moving, else 20 m or 60 s); heartbeat every 60 s; GPS on/off receiver; mock
  detection; uploads every 20 s (`/ingest` batches of 300, then photos, then a pending end);
  `/today` every 2 min. Partial wake lock while the shift runs.
- `Alarms`: exact alarms at OPS_START and OPS_END, watchdog every 15 min (restarts a dead
  service, auto-starts a missed day). `BootReceiver`: boot/shutdown events, then the same check.
- `StopWatcher`: still for 8 min within 60 m, away from places and checkpoints → notification
  asking for a reason → `stop_reason` event (`since` = when the stop began).
- Photos: camera → shrunk to ~1600 px → queued with kind, value (km or fuel level), time and
  last known position.

## 5. Detection (`backend/src/services/detect.py`, pure)

Recomputed for the whole shift on each ingest, photo, console view and every minute for open
shifts. Flags are upserted by key; their review is never overwritten.

| Kind | Rule (defaults in `Thresholds`) | Severity |
| --- | --- | --- |
| unexplained_stop | within 60 m for ≥ 10 min, not at a place or checkpoint; ongoing stops last until the last heartbeat | warn, high ≥ 30 min |
| watched_visit | any visit to a watched place | info; warn over max dwell |
| app_not_running / phone_off | heartbeat gap > 5 min (phone_off if a boot event falls in it) | high |
| gps_off, permission_lost | heartbeats say GPS off / location not "always" | high |
| mock_location | a mock fix or event | high |
| tracking_stopped | service_stop while the shift was open | high |
| offline | heartbeats received > 10 min after they were written | info |
| no_fix | no fix > 10 min while heartbeats came in | info |
| low_battery | < 15 % and not charging | info |
| missing_photo | start photos missing 30 min into the shift; end photos at the end | warn |
| odo_mismatch | odometer km vs GPS km differ > 3 km and > 10 % | warn |
| checkpoint_missed / _outside / _order | not visited by the end / "Arrived" pressed away from it / out of order | warn / warn / info |

GPS km: fixes with accuracy ≤ 60 m, not mock, without jumps over 160 km/h.

## 6. Console

Live (map, van, trail, route, places, phone health, open flags, feed, desktop notifications for
high flags), Shifts (list) → shift page (replay slider, stops, route, place visits, photos, phone
events, flag review, give a route, end), Flags (by status), Places (click the map), Routes
(places or map clicks, reorder), Devices (key shown once, rotate, disable). Times are shown in
OPS_TZ (`/api/meta`).

## 7. Checks (definition of done)

- Backend: `uv run ruff check . && uv run ruff format --check . && uv run ty check`,
  `uv run alembic check`, `TEST_DATABASE_URL=… uv run pytest` (PostGIS, a `*_test` database)
- Console: `npm test && npm run build` (vue-tsc included)
- Android: `./gradlew lintDebug testDebugUnitTest assembleDebug` (lint errors fail the build)
- Demo data: `uv run python -m scripts.simulate --password <admin password>`
