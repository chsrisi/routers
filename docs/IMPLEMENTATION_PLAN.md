# Implementation plan

> Scaffold (v0.2.0), as order-checker's `docs/IMPLEMENTATION_PLAN.md`: only open tasks live here.
> Next step 3, next default P-7 (CLAUDE.md "Planning flow").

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
| T2.2 | Read-only `viewer` role | open |
| T2.3 | Shared internal network `compose.sister.yaml` | open |
| T2.4 | Login handoff from order-checker (`/sso`, redeem, introspection) | blocked: order-checker plan step 24 (its delta round, then `oc-internal` with the `/internal/` endpoints and service keys) |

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

#### T2.4 Login handoff from order-checker (blocked)

- `/sso` page (code from the fragment), `POST /api/auth/sso` redeeming the code at
  order-checker's `POST /internal/auth/handoff/redeem` with routers' service key
  (`UNIFIED_LOGIN_SPEC.md` §9, final after order-checker's delta round), `oc` sessions, the introspection recheck (60 s). Needs `httpx` as
  a runtime dependency (asked at this task) and order-checker's endpoints.

## 4. Archives
