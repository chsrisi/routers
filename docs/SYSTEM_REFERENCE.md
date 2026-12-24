# System reference (v0.2.0, PoC in order-checker's structure)

Current behaviour. The code wins when this and the code disagree.

## 1. Map

```text
frontend/android  Kotlin + Compose, the operations phone   ─┐  /api/device/*  (device key)
frontend/console  Vue 3 + Naive UI + Leaflet               ─┤  /api/admin/*, /api/auth/*, WS /api/admin/ws (session token)
frontend/web      nginx image: serves the console, proxies /api
backend           FastAPI + SQLAlchemy + Alembic           ─┴─ PostgreSQL 17 + PostGIS
```

`backend/compose.yaml`: `db` (postgis/postgis, `init-scripts/20_routers.sql` creates the app role
`routers_app`), `server` (backend; settings from `.env`, sensitive ones as file secrets),
`console` (the `frontend/web` image, port `WEB_PORT` 8090, proxies `/api` incl. WebSocket).
All three publish on `0.0.0.0`, production too: console 8090, server `SERVER_PORT` 8091,
PostgreSQL `DB_PORT` 5433 (KNOWN_LIMITATIONS #18).
Overrides: `compose.prod.yaml` (APP_ENV=production, secrets from `.secrets/` files),
`compose.test.yaml` (the test suite), `compose.tunnel.yaml` (Cloudflare tunnel, not in use). The
phone's server address is the console's address.

**Startup rules** (`src/settings_guard.py`): under production rules (APP_ENV `production` or
`staging`, or unset) the server refuses placeholder ADMIN_PASSWORD or SECRET_KEY, a SECRET_KEY
under 32 characters and a non-PostgreSQL DATABASE_URL; always, OPS_START must be before OPS_END.
A setting is read from `/run/secrets/<name>`, then `SECRETS_DIR` or `backend/.secrets/<name>`,
then the environment (`src/config.py`).

**Route plans** (`domain/routing.py`, `services/routing_service.py`): every route answer has a
`plan` (`provider`, `legs[{distance_m, duration_s}]`, totals); `POST /api/admin/routes/plan`
previews stops being edited. Today the provider is `straight`: crow-flies legs at 25 km/h plus
2 minutes a stop (an estimate); the Google Routes API is the next provider (plan T1.3).

**Code layout** (`docs/CODE_RULES.md`): `routers/` → `services/` → `services/queries/` (all SQL)
and `services/managers/` (`conn_mgr`, the consoles' sockets); `models/` (`common`, `orm`, `api`);
`domain/` (pure: `detect`, `geo`, `shifts`). Errors carry a code (`docs/API.md`).

## 2. Data model (`backend/src/models/orm.py`)

devices (key hash, last heartbeat/point) · places (kind, radius, watched, max dwell, geom) ·
routes (`source` `local` | `oc`, `external_id`; routes from order-checker are read-only, 409
`route_read_only`) → route_stops (ordered checkpoints, position copied, `external_id`) · shifts (day, started/ended by,
route, odometer and fuel readings, gps_km, summary) · points (geom, accuracy, speed, mock) ·
heartbeats · device_events · photos (files under PHOTO_DIR) · flags (unique per shift + key,
review status and note) · sessions (console logins: user, role, `source` `local` | `oc`, expiry,
revoked) → refresh_tokens (one unused refresh token per session) · enrollment_codes (SHA-256 of a
one-time code, device, expiry, used).

**Console sessions** (`services/auth_service.py`, UNIFIED_LOGIN_SPEC §8, as order-checker's):
login creates a session row and a token pair (HS256, `iss` routers): a 15 min access token
(`sub`, `sid`, `role`, `type` access) and a 24 h refresh token (`type` refresh, `jti`). Every
console request, photo link and WebSocket loads the live session in one statement, so logout
answers 401 on the next request and closes the session's sockets (close code 4401). A refresh
token works once (deleted and read in one statement) and rotates; the session's expiry moves
with it. The scheduler removes expired sessions every minute. Device keys are separate.
**Login through order-checker** (plan T2.4, UNIFIED_LOGIN_SPEC §10): order-checker's console
opens `/sso#code=<code>`; the console takes the code out of the address bar and posts it to
`POST /api/auth/sso`, which redeems it at `OC_INTERNAL_URL` (`services/oc_client.py`, httpx,
service key `OC_SERVICE_KEY`) and starts a session with `source` `oc` (`username` is
order-checker's `sub`, `oc_sid` its session; `admin` → `admin`, `view` → `viewer`) and answers
the user's language. Order-checker confirms each `oc` session about once a minute (the
scheduler) and at every refresh: a session that is over there is revoked here and its sockets
closed; a changed role is taken over. When order-checker can't answer, the access token keeps
working until it runs out and the refresh is refused, so routers' own login applies (L3). The
recheck stops at the first unusable answer (a refused key counts toward order-checker's
lockout). "Log out everywhere" ends the sessions of the same user and `source`.
**Roles** (`permissions.py`, `tests/contracts/route_roles.json`): `admin` may do everything;
`viewer` (read only; order-checker's `routers_role: view`, T2.4) may call every GET, the
WebSocket, photo links, the route preview and logout; every other console route answers 403
`not_admin`. The console hides editing controls for a viewer and shows "Read only".

**App updates** (plan step 4): `scripts.publish_client_release` puts an APK and `latest.json`
in `APP_RELEASES_DIR` (`services/app_releases.py` rereads it only when it changes);
`/api/device/app/latest` and `/apk/{version_code}` serve them without a device key, LAN only
(nginx refuses them from cloudflared). `/today` names the LAN update address.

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

**Enrollment** (QR_ENROLLMENT_SPEC, `services/enrollment_service.py`): the console asks for a
one-time code for a device (8 Crockford base32 characters, 10 minutes, one live code per
device) and shows it as a QR `rt-enroll:1:<PUBLIC_ADDRESS>:<code>`; the phone posts it to
`/api/device/enroll` (no key) and gets the device's new key. The code is taken in one UPDATE
(works once), the key rotates then (the old phone keeps working until then), a `device_events`
row `enrolled` is written and consoles get `device_enrolled`. Tries are limited per IP in
process memory. Typing the key stays as the fallback.
On the phone the setup card offers **Scan QR** (the camera sheet, `ui/camera/`; CAMERA is asked on
tap; only `rt-enroll:1:` QRs are taken, others get "Not a Routers code"), **Enter the code** (with
the server) and **Enter a key**. "Connect again…" on the connection card asks first, since the
phone stops sending until it is connected again. The decoder (`enroll/QrDecoder.kt`) reads QR only.
Through the public hostname the phone passes Cloudflare Access with a service token
(`DEVICE_ACCESS_CLIENT_ID` / `_SECRET`): the enroll and `/today` answers carry it as `access`
(`null` without one), and the app sends `CF-Access-Client-Id` / `-Secret` on every call.

Packages (`frontend/android/.../routers/`): `core`, `settings`, `net`, `shift`, `tracker`,
`photos`, `ui`, `updater` (`docs/CODE_RULES.md` §2.2). Debug builds install as
`com.bakingholic.routers.debug` and prefill `http://10.0.2.2:8090`; release builds need the
signing key (`keystore.properties` or `RT_*`) unless `-Prt.unsignedRelease=true`.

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

## 5. Detection (`backend/src/domain/detect.py`, pure)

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

`AppShell` (red brand; top bar on a desktop, menu drawer on a phone; account menu: theme light/dark/system,
size, language English/Indonesian, log out, log out everywhere). A 401 refreshes the token once
(one refresh for parallel requests); a refused refresh logs out. Pages from `nav.ts`:
Live (map, van, trail, route, places, phone health, open flags, feed, desktop notifications for
high flags; the van 🚐 (grey when silent) in the circle of its fix's accuracy; the trail is the open shift's saved
track plus the pushed points, fixes worse than 60 m left off, and is fetched again when the
WebSocket reconnects, the page comes back into view or a shift opens, so a phone browser in the
background or a frozen tab draws no straight jump; the open shift's unexplained stops are orange
pins, faded once reviewed, so a stop missed at the time can still be found; a time filter above
the map limits the drawn trail and stops, its end following now), Shifts (list) → shift page (replay slider moving the van and its accuracy circle, a time
filter for the drawn track, stops and photos, stops, route, place visits, photos, phone events,
flag review, give a route, end), Flags (by status), Places (click the map), Routes
(the fallback editor until order-checker builds routes: map clicks or known places, drag a pin,
reorder, radius; each leg's distance and time; "Use today" gives the route to every open shift),
Devices (Connect a phone: the enrollment dialog with a QR, the code `ABCD-1234`, a countdown and
"Connected" on `device_enrolled`; Add opens it for the new phone; New key shown once as the
fallback; disable: a disabled phone is hidden behind *Show disabled (n)*, as order-checker's
revoked devices; there is no delete, its shifts stay). Times are shown in
OPS_TZ (`/api/meta`). On every map, saved places are pins (red when watched) in their radius
circle, unexplained stops orange pins; the pins and the van grow with the zoom (18–42 px, the CSS
variable `--rt-icon` set by `MapView`), so they stay visible zoomed out.

## 7. Checks (definition of done)

- Backend (from `backend/`): `uv run ruff check src tests alembic scripts && uv run ruff format
  --check src tests alembic scripts && uv run ty check`, then
  `TEST_DATABASE_URL=postgresql+psycopg://postgres:pg@localhost:55432/routers_test uv run pytest`
  (PostGIS, a local `*_test` database; coverage must stay ≥ 55 %). Includes the device contract,
  route guards, OpenAPI exports, layering, event loop, nginx and compose tests.
- Migrations changed: `TEST_DATABASE_URL=… scripts/ci_migration_gate.sh`.
- Console (from `frontend/console/`): `npm run lint && npm run check:api && npm run typecheck &&
  npm test && npm run build`. After a deliberate API change: backend `PYTHONPATH=.:tests uv run
  python tests/test_openapi_exports.py --write`, then `npm run gen:api`.
- Android (from `frontend/android/`): `./gradlew lintDebug testDebugUnitTest assembleDebug`
  (lint errors fail the build); `assembleRelease -Prt.unsignedRelease=true` as in CI.
- Images: `podman build --build-context console=../console frontend/web`, then `nginx -t` in
  it after the template's envsubst step; `docker compose -f backend/compose.yaml config --quiet`.
- Demo data against a local backend (never production): `cd backend && uv run python -m
  scripts.seed_dev --base http://127.0.0.1:8000 --password <admin password>` (a past shift, all at
  once), or `uv run python -m scripts.simulate_delivery --base http://127.0.0.1:8000 --password
  <admin password>` (a live delivery run in real time: random drop-offs near the map centre, a fix
  every 5 s, batches every 10 s, a heartbeat a minute, on the device "Simulated phone";
  `--speedup`, `--stops`, `--dwell`, `--seed`, `--end-shift`).
