# Implementation plan

> Scaffold (v0.2.0), as order-checker's `docs/IMPLEMENTATION_PLAN.md`: only open tasks live here.
> Next step 5, next default P-11 (CLAUDE.md "Planning flow").

## 1. How this plan works

### 1.1 Working agreement

### 1.2 Planning new work

### 1.3 The tracker

### 1.4 When a task is done

### 1.5 Finding an archived task

## 2. Active tracker

| Task | What | State |
| --- | --- | --- |
| T1.1 | Route model ready for order-checker; routing interface (straight line); leg plan in route answers and a preview route | built, waits for the maintainer's review |
| T1.2 | Console route editor: drag stops, legs and ETAs, assign to today's shift, both widths, i18n | built, waits for the maintainer's review (mock) |
| T1.3 | Google Routes API provider within the free cap | open (needs a key and the maintainer's go) |
| T1.4 | Fetch today's route from order-checker | blocked: order-checker's route endpoint (MAP_DISPLAY_SPEC §5) and chsrisi/order-checker#100 |
| T2.1 | Routers sessions (order-checker's style, HS256): tables, refresh, logout, instant revocation, console refresh | built, waits for the maintainer's review |
| T2.2 | Read-only `viewer` role | built, waits for the maintainer's review |
| T2.3 | Shared internal network `compose.sister.yaml` | built, waits for the maintainer's review |
| T2.4 | Login handoff from order-checker (`/sso`, redeem, introspection) | built (httpx accepted, delta round 5); waits for the maintainer's review and the combined acceptance with order-checker's step 24 on the server |
| T3.1 | Enrollment server: codes table, `PUBLIC_ADDRESS`, code and enroll routes, limiter, audit, live message | built, waits for the maintainer's review |
| T3.2 | Console enrollment dialog (QR, code, countdown) on Devices | built; check at both widths on the mock still to do (mock off at the maintainer's word) |
| T3.3 | Phone camera: CameraX + zxing-cpp, decoder, engine, `CameraSheet` (QR only) | built (copied from #99 at 387d44e; re-checked against the merge 38da8b7, no Android change since), waits for the maintainer's review |
| T3.4 | Phone setup: Scan QR / code / key, enroll call, "Connect again" | built, checked on the AVD at the phone's size; waits for the maintainer's review |
| T3.6 | The phone through the public tunnel: Access service token from enroll and `/today`, `CF-Access-*` headers, Access applications by path (E7) | built, waits for the maintainer's review and the tunnel values |
| T4.1 | Update server: releases service, `/api/device/app/latest` and `/apk/{code}`, publish script, volume, LAN-only (P-9) | built, waits for the maintainer's review |
| T4.2 | App updater (order-checker's `updater/`), shift rule, card and blocking screen, worker | built and checked on the AVD (oc_phone): update from a test server, shift rule, wrong signer refused; waits for the maintainer's review |
| T4.3 | Release signing key (maintainer), docs, the one cable install | docs written (RELEASE §5, DEPLOY_RUNBOOK v0.2.0); waits for the maintainer to generate the key and record its fingerprint |
| T3.5 | Re-check against order-checker `dev` after #99 merges; acceptance on the real phone | re-check done (2026-12-21: #99 merged as 38da8b7, none of its Android files changed after 387d44e); acceptance on the real phone waits for the maintainer's OK to install |

## 3. Open tasks

### Step 1: simple route editor and planner (fallback until order-checker builds routes)

Refs: `ROUTERS_DELTA.md` round 1 (focus; Q1, Q3, Q8), `MAP_DISPLAY_SPEC.md` §4–§6.

Planning defaults (the maintainer can veto):

- **P-1** Straight-line legs at **25 km/h** in town, plus **2 minutes** at each stop, as the
  estimate until a routing provider answers.
- **P-2** Routes from order-checker (`source: oc`) are read-only in routers' editor (409
  `route_read_only`); routers never edits a route it doesn't own.
- **P-3** "Use today" on a route gives it to every open shift (one van today); a phone with no open
  shift is skipped and the page says so.

#### T1.1 Route model and routing interface (backend)

- **Goal:** routes ready to be fed by order-checker; every route answer says how long it is.
- **Change:** migration `0002` (additive): `routes.source` (`local` default, `oc`),
  `routes.external_id`, `route_stops.external_id`. `domain/routing.py`: `Leg`, `RoutePlan`,
  the straight-line planner (P-1). `services/routing_service.py`: picks the provider (straight
  line today), the single place a provider is chosen. Route answers gain `plan`
  (`provider`, `legs[{distance_m, duration_s}]`, `distance_m`, `duration_s`).
  `POST /api/admin/routes/plan` (preview while editing, nothing stored). P-2 on PUT and DELETE.
- **Tests:** planner unit tests; integration: migration, plan in answers, preview, read-only
  route; route guards and OpenAPI exports regenerated (admin only; the device contract
  unchanged).
- **Docs:** SYSTEM_REFERENCE §2 and the console section, API error code `route_read_only`.
- **Accept:** the checks of SYSTEM_REFERENCE §7 incl. the migration gate.

#### T1.2 Console route editor

- **Goal:** a route in a few clicks, with its length and drive time, given to today's shift.
- **Change:** Routes page: drag a stop's pin to move it, the list with ↑/↓, name and radius,
  "Add a known place", per-leg distance and time and the total (from the preview, marked
  "estimate"), "Use today" (P-3), a badge for routes from order-checker (read-only). Texts in
  `i18n/` (en, id). Below 768 px: the map on top, the editor and the list as cards under it.
- **Tests:** vitest for the formatting of distances and durations and for the editor's stop list
  operations (`lib/routeEdit.ts`).
- **Docs:** SYSTEM_REFERENCE console section, UX §3.5.
- **Accept:** checked at both widths on the mock; the maintainer's review.

#### T1.3 Google Routes API provider (open)

- Behind `routing_service`: Compute Routes Essentials when `GOOGLE_MAPS_API_KEY` (a file secret) is
  set, a monthly call counter stopping at 9,000, a 5 s timeout, the straight line on any failure.
  Needs a key, `httpx` as a runtime dependency, and the maintainer's go.

#### T1.4 Routes from order-checker (blocked)

- Fetch today's route (MAP_DISPLAY_SPEC §5) in the morning and on demand; store it with
  `source: oc`; keep the last copy when order-checker is down. Waits for order-checker's endpoint
  and the login decision (chsrisi/order-checker#100).

### Step 2: unified login and sessions (integration iteration)

Refs: `ROUTERS_DELTA.md` round 2, `UNIFIED_LOGIN_SPEC.md` §3–§8, `chsrisi/order-checker#100`.

Planning defaults (the maintainer can veto):

- **P-4** Access tokens 15 min, refresh tokens 24 h (order-checker's values); the console
  refreshes silently, so a day's work needs one login.
- **P-5** Sessions keep `username` as text (routers has no users table; the env admin and
  order-checker users share the column, told apart by `source`).
- **P-6** The console's account menu gets "Log out everywhere" (revokes all sessions of that
  user); changing `ADMIN_PASSWORD` is followed by it in OPERATIONS.

#### T2.1 Routers sessions

- **Goal:** logout and revocation take effect on the next request; no 12 h tokens in browsers.
- **Change:** migration `0003` (additive): `sessions`, `refresh_tokens`
  (`UNIFIED_LOGIN_SPEC.md` §8). `auth_service`: login creates a session and a token pair;
  `POST /api/auth/refresh` (single use, rotation), `POST /api/auth/logout`,
  `POST /api/auth/logout-all` (P-6); every admin request and the WebSocket load the live
  session; revocation closes the session's sockets; hourly cleanup of expired rows. Console:
  the session store keeps both tokens and uses the HTTP client's refresh hook.
- **Tests:** a revoked session answers 401 at once; a refresh token works once; concurrent
  refreshes give one winner; an access token is refused as a refresh token and back; the
  WebSocket closes on logout; vitest for the refresh hook.
- **Docs:** SYSTEM_REFERENCE auth section, API.md, OPERATIONS (log out everywhere).
- **Accept:** SYSTEM_REFERENCE §7 checks incl. the migration gate; login, refresh and logout on
  the mock at both widths.

#### T2.2 Viewer role

- Read-only console role (L2): GET routes and the WebSocket; no writes. Route roles snapshot
  regenerated; the console hides editing controls for it.

#### T2.3 Shared internal network

- `compose.sister.yaml`: the `sister-internal` network declared `external: true` (created once by
  hand with `docker network create --internal sister-internal`, a step in DEPLOY_RUNBOOK) on the
  server container only; tests like `test_compose_overrides.py` (external, only `server`
  attached, no published port).

#### T2.4 Login handoff from order-checker

- `/sso` page (code from the fragment), `POST /api/auth/sso` redeeming the code at
  order-checker's `POST /internal/auth/handoff/redeem` with routers' service key
  (`UNIFIED_LOGIN_SPEC.md` §10, final), `oc` sessions, the introspection recheck (60 s). `httpx`
  as a runtime dependency (accepted, delta round 5).
- **Accept:** SYSTEM_REFERENCE §7 checks; on the server after both releases, together with
  order-checker's T24.6: "Open routers" lands logged in with the right role and language, an
  order-checker logout ends the routers session within about a minute, and routers' own login
  still works with order-checker stopped.

### Step 3: QR enrollment of a phone

Refs: `QR_ENROLLMENT_SPEC.md` §4–§6, `ROUTERS_DELTA.md` round 3 (E1–E8 as recommended).

Planning defaults (the maintainer can veto):

- **P-7** Without `PUBLIC_ADDRESS`, a development server offers the console's own origin as the
  address (`APP_ENV=development` only); staging and production answer 409
  `enrollment_not_configured`.
- **P-8** The enroll limiter is per client IP in process memory (one server process), 10 tries a
  minute; noted in KNOWN_LIMITATIONS.

#### T3.1 Enrollment server

- **Change:** migration `0004` (additive): `enrollment_codes(code_hash, device_id, created_by,
  expires_at, used_at)`. `PUBLIC_ADDRESS` setting. `POST /api/admin/devices/{id}/enrollment-code`
  → `{code, qr_text, address, expires_at}` (replaces the device's live code);
  `POST /api/device/enroll {code}` (no auth) → `{key, device}`: consumed in one statement, key
  rotated, a `device_events` row `enrolled`, live message `device_enrolled`. Codes
  `enrollment_code_invalid` 404, `too_many_enrollments` 429, `device_disabled` 403,
  `enrollment_not_configured` 409.
- **Tests:** create/replace, normalisation, consume once under a race, expiry, disabled device,
  limiter, new key works and the old doesn't, audit and live message; `device_v1.json` grows by
  the enroll route only.
- **Docs:** SYSTEM_REFERENCE, API.md codes, OPERATIONS (`PUBLIC_ADDRESS`).

#### T3.2 Console enrollment dialog

- bwip-js (QR encoder only), `lib/qr.ts`, the dialog on Devices (QR, `ABCD-1234`, address,
  countdown, New code, "Type the key instead"), closes on `device_enrolled`; i18n; both widths.

#### T3.3 Phone camera

- CameraX 1.7.0 + zxing-cpp 3.2.2 (accepted 2026-12-20); decoder (QR only), engine, `CameraHost`
  and `CameraSheet` copied from order-checker's `feat/camera-scan` and trimmed; CAMERA asked on
  tap; Robolectric tests with a fake camera; an instrumented decoder test on generated QR images.

#### T3.4 Phone setup

- Setup card: Scan QR (primary), Enter the code, Enter a key; the QR text parser and code
  normalisation (JVM tests); the enroll call; "Connect again" behind a confirmation; strings in
  English and Indonesian; AVD check at the phone's size.

#### T3.6 The phone through the tunnel (E7, ROUTERS_DELTA round 4)

- `DEVICE_ACCESS_CLIENT_ID` / `_SECRET` (file secret in `compose.tunnel.yaml`); `access` in the
  enroll and `/today` answers; the app keeps it and sends `CF-Access-*` on every call; three
  Access applications by path (OPERATIONS "Domain access"). Tests: the token on enroll and
  today, never in the QR; the app's update rules (keep, clear, set) and headers.

#### T3.5 Re-check and acceptance

- Diff the copied camera files (taken from `feat/camera-scan` at `387d44e`) against order-checker
  `dev` after #99 merges and take its fixes;
  scan on the real phone (maintainer's OK to install); close out the docs.
- **Re-check (2026-12-21):** #99 merged as `38da8b7`; its 17 commits after `387d44e` touch no
  Android file (step 24, label QR size, docs), so routers' copy is current. Order-checker's
  1920×1080 analysis and 2× zoom are for small printed labels; routers scans a QR on a screen,
  so it keeps 1280×720 and no zoom unless the itel struggles.
- **Still to do:** on the itel (adb serial `178353767D057915`, only with the maintainer's OK):
  scan the console's QR at arm's length, type a code, Connect again; then close out the docs.

### Step 4: over-the-air app updates (before v0.2.0)

Refs: `OTA_UPDATES_SPEC.md`, `ROUTERS_DELTA.md` round 6 (O1–O7).

Planning defaults (the maintainer can veto):

- **P-9** Updates are LAN-only: `/api/device/app/*` is refused through the tunnel by a fourth
  Access application (Block) and by nginx (denied from cloudflared's fixed address). The app
  checks `updates_address` from `/today` (`APP_UPDATE_ADDRESS`, the server's LAN address), or
  its own server address when none is given; off the LAN the check fails quietly.
- **P-10** The releases live in a `routers_releases` volume at `/app/data/releases/app`
  (`APP_RELEASES_DIR`); the publish script runs in the server container on an APK copied in.

#### T4.1 Update server

- **Change:** `services/app_releases.py` (`latest.json`, mtime cache), routes
  `GET /api/device/app/latest` (404 when none) and `GET /api/device/app/apk/{version_code}` (no
  key), `updates_address` in `/today`, `scripts/publish_client_release.py` (dry run, rising
  versionCode, atomic `latest.json`), the volume, nginx deny, settings.
- **Tests:** publish validation and atomicity, cache, 404, download, nginx deny, contract grows
  additively, route roles (`public`).
- **Docs:** API.md, OPERATIONS "Publishing an app release", compose header (fourth Access app).

#### T4.2 App updater

- **Change:** `updater/` from order-checker (checker, policy, verifier, manager, installer,
  worker), the shift rule (O5), a card on the main screen, a blocking screen, "Check for
  updates" in the menu, `REQUEST_INSTALL_PACKAGES`, en/id strings.
- **Tests:** policy, verifier, manager (fake checker/installer), shift rule; Robolectric views;
  on the AVD at the itel's size: an update from a mock server signed with a test key.

#### T4.3 Release key and the first install

- The maintainer generates the key (commands in RELEASE.md §5), `keystore.properties` locally;
  fingerprint in RELEASE.md; DEPLOY_RUNBOOK v0.2.0: uninstall the debug build once, install the
  signed 0.2.0 by cable, then publish it so later builds update over the air.

## 4. Archives
