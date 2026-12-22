# Routers: decision delta

> Planning flow step 2 (CLAUDE.md) for [ROUTERS_SPEC.md](ROUTERS_SPEC.md). One dated round per
> maintainer reply; earlier rounds are never rewritten and later rounds win. Precedence: this
> delta > the plan > the spec (whose own "PoC round" wins over its draft sections).

## Round 1 (2026-12-20)

Maintainer's reply to the spec's questions (§9), after the PoC and the move to order-checker's
structure.

### Focus

**The most important goal now is live tracking during a shift and a simple route
editor/planner.** The rest of the routing functionality comes in later iterations. QR enrollment
(`QR_ENROLLMENT_SPEC.md`) waits until order-checker's camera work (draft PR #99) is merged and
the phone is available; the maintainer says when.

### Decisions

| # | Decision |
| --- | --- |
| Q11 | **PostGIS: yes** (confirms the PoC round). |
| Q12 | **The same server as order-checker, as an entirely separate compose project**: its own database, its own nginx (the console image) and its own Cloudflare tunnel. The stack mirrors order-checker's; the maintainer sets the values (hostname, ports, subnet). |
| Q8 | **Order-checker owns orders and route building; routers owns tracking.** Order-checker's "routes" tab is the real route builder (possibly tied to its CRM later; out of scope here). **Routers fetches route details from an order-checker endpoint.** An order-checker "tracker" tab showing routers' tracking through the routers API (built in order-checker's fork) is **parked** and out of scope for this repository. |
| Q8 login | A unified login for the sister services, with order-checker as the master, is raised as an issue on order-checker (see Consequences). |
| Q1 | Recommendation accepted (plan round of 2026-12-20): **order-checker is the source of routes.** Routers pulls the day's route from order-checker and keeps a copy of its stops with order-checker's ids, so tracking and detection keep working when order-checker is down. Until order-checker has routes, **routers' console route editor is the fallback**, on the same stop model. Routers stores no order data: only stops (name, position, radius, order in the route, order-checker's stop reference). |
| Q3, Q4 | **Weigh the Google Maps Platform within its free usage**, with the recommended path as the fallback: see the note below. |
| Q7 | **Alerts in the console over the WebSocket first.** Push to WhatsApp is parked. |
| Q2, Q5, Q6, Q9, Q10 | **Pinned**: the working defaults in `TODO.md` §2 stay. |

### Q3 / Q4 note: Google Maps Platform

Checked on Google's pricing pages on 2026-12-20; re-check before enabling, prices change.

- **Directions API is now the Routes API.** *Compute Routes Essentials* has **10,000 free calls a
  month** (each SKU has its own free cap; the caps don't pool), then **$5.00 per 1,000** up to
  100,000. Rate limit 3,000 queries a minute.
- **Maps JavaScript (dynamic maps)** is a separate SKU with its own free cap. Waypoint-order
  optimisation is a *Pro* SKU with a smaller free cap.
- Flat subscription plans exist (Starter, Essentials) with combined caps; not needed for one van.

**Decision (working):** the map stays **Leaflet + OSM tiles** (no key, no per-view cost; a Google
basemap would bill every console view). Routing goes behind **one routing interface** on the
server:

1. **Google Routes API** when a key is set (`GOOGLE_MAPS_API_KEY`, a file secret), within a
   **monthly call counter that stops below the free cap** (default 9,000).
2. **Fallback**: on no key, an error, a timeout or the cap reached, **straight-line legs** at an
   assumed speed (today); **self-hosted OSRM** later if straight lines prove too rough (a new
   service: ask first).

The answer always says which provider produced it, so the console can show "estimate
(straight line)". Order-checker's route builder can use the same pattern
(`MAP_DISPLAY_SPEC.md`).

### Consequences

- **Route model:** routes gain `source` (`local` or `oc`) and `external_id`; stops gain
  `external_id`. Routes from order-checker are read-only in routers' editor. Migration is
  additive.
- **Route editor (plan step 1):** drag to move a stop, leg distances and ETAs from the routing
  interface, assign to today's shift, both widths.
- **Map display spec for order-checker:** `docs/MAP_DISPLAY_SPEC.md`, a starter for its route
  builder, with the route contract routers will fetch.
- **Login:** an issue on order-checker proposes order-checker as the identity master: routers
  accepts tokens order-checker signs; service accounts both ways.
- **Go-live:** `docs/DEPLOY_RUNBOOK.md` "Go-live checklist"; the tunnel override brought up to
  order-checker's level for a separate stack (Q12).

### Open questions

| # | Question | State |
| --- | --- | --- |
| Q1 | Where routes come from | ✅ order-checker; routers' editor as the fallback |
| Q2 | Address → coordinates | 📌 pins by hand (order-checker's route builder corrects pins later) |
| Q3 | Routing engine | ⚠️ revisit: Google Routes API within the free cap, straight lines as the fallback; OSRM if needed |
| Q4 | Map | ✅ Leaflet + OSM tiles |
| Q5 | Managed phone | 📌 pinned |
| Q6 | Thresholds | 📌 pinned |
| Q7 | Alerts | ✅ console over WS; ⚠️ WhatsApp parked |
| Q8 | Link to order-checker | ✅ routers fetches routes from order-checker; ⚠️ the tracker tab parked |
| Q8 login | One login | ❓ issue on order-checker; working default: routers' own admin login |
| Q9 | Proof photo per checkpoint | 📌 pinned |
| Q10 | Retention | 📌 pinned |
| Q11 | PostGIS | ✅ yes |
| Q12 | Hosting | ✅ same server, separate compose project incl. tunnel |
| E1–E8 | QR enrollment | ❓ waits for order-checker #99 and the phone |

## Round 2 (2026-12-21)

Maintainer's reply to `UNIFIED_LOGIN_SPEC.md` (routers' answer to the review on
`chsrisi/order-checker#100`) and to the weighing of order-checker's session style and RS256 for
routers. Built in this integration iteration (plan step 2).

### Decisions

| # | Decision |
| --- | --- |
| Q8 login | **Order-checker is the login master through a one-time code handoff** (`UNIFIED_LOGIN_SPEC.md` §3). Routers never accepts order-checker tokens from a browser: its backend redeems the code with order-checker over the shared internal network and issues its own session. L1–L6 accepted as recommended. |
| Sessions | **Routers takes order-checker's session style**: a server-side session row per login, the token a signed pointer to it, checked on every request (instant revocation), short access tokens and single-use rotating refresh tokens. Device keys are untouched. |
| RS256 | **No RS256 on routers.** Its tokens stay HS256 with its own secret: nobody else verifies them, and with a session check on every request the algorithm adds nothing but key handling. If routers ever verifies order-checker JWTs, that is a separate RS256-only verifier. |

### Consequences

- Migration (additive): `sessions` and `refresh_tokens` tables.
- The console's HTTP client refreshes instead of logging out on a 401; WebSockets close when
  their session is revoked.
- Sessions from order-checker carry order-checker's `sid` and are rechecked with
  `POST /auth/introspect` at most every 60 s.
- A read-only `viewer` role in routers (L2).
- `compose.sister.yaml`: the shared `sister-internal` network, only the backend containers.
- `httpx` becomes a runtime dependency with the order-checker client (T2.4); ask confirmed at that task.

### Open questions

| # | Question | State |
| --- | --- | --- |
| Q8 login | One login | ✅ code handoff, order-checker as the master; waits for order-checker's endpoints |
| Sessions | Routers' session model | ✅ order-checker's style, HS256 |
| L1–L6 | Unified login details | ✅ as recommended in `UNIFIED_LOGIN_SPEC.md` §6 |

## Round 3 (2026-12-21)

Maintainer: order-checker's camera work (#99) is built and waits only for testing; "you can start
implementing on routers' side, with the final fixed changes waiting for #99 merge".

### Decisions

| # | Decision |
| --- | --- |
| E1–E8 | **QR enrollment is implemented as recommended in `QR_ENROLLMENT_SPEC.md` §7**, taken as working decisions by the go to implement: codes tied to a device (E1), a table, no Redis (E2), the key rotated when the code is used (E3), `PUBLIC_ADDRESS` (E4), typing the key stays (E5), 10 minutes and 8 characters (E6), LAN enrollment only, nothing for the tunnel in the QR (E7), English and Indonesian (E8). The maintainer can still veto any of them before the merge. |
| Camera | The phone's camera code is copied from order-checker's `feat/camera-scan` as it stands; **re-checked against order-checker's `dev` once #99 merges** (plan step 3, T3.5). |

### Open questions

| # | Question | State |
| --- | --- | --- |
| E1–E8 | QR enrollment | ✅ as recommended (veto possible until the #99 merge) |
| Camera | Copied camera code | ⚠️ revisit at the #99 merge |

## Round 4 (2026-12-21)

Maintainer: "E7: the service must work on public, so do add Cloudflare Access and the tunnel
setting." T2.2 and T2.3 go ahead.

### Decisions

| # | Decision |
| --- | --- |
| E7 | **The phone works through the public tunnel.** One hostname with three Access applications by path: the console (e-mail one-time PIN), `/api/device` (Service Auth, a service token for the phones), `/api/device/enroll` (Bypass: the one-time code, rate-limited, is the gate). The server gives the token to a phone with its key on enroll and in every `/today` answer, so a rotated token reaches every phone; it is never in the QR. `PUBLIC_ADDRESS` is the public hostname. Replaces round 3's "LAN enrollment only". |

### Consequences

- Settings `DEVICE_ACCESS_CLIENT_ID` (env) and `DEVICE_ACCESS_CLIENT_SECRET` (file secret, mounted
  by `compose.tunnel.yaml`). The enroll and `/today` answers gain `access` (additive).
- The app sends `CF-Access-Client-Id` / `-Secret` on every call when it has both halves.
- Typing a key (the last fallback) works on the LAN only; through the hostname, scan or type the
  code, which brings the token.

### Open questions

| # | Question | State |
| --- | --- | --- |
| E7 | Tunnel for the phone | ✅ public through Access (round 4) |

## Round 5 (2026-12-21)

Maintainer: "the rest of step 2 you have the go ahead / the new deps accepted."

### Decisions

| # | Decision |
| --- | --- |
| D1 | **httpx is a runtime dependency** of the backend (moved from the dev group): the order-checker client (T2.4), later the routing provider (T1.3) and order-checker's routes (T1.4). |
| D2 | T2.4 goes ahead against order-checker's final shapes (UNIFIED_LOGIN_SPEC §10). |

### Consequences

- `OC_INTERNAL_URL` (env, set by `compose.sister.yaml`) and `OC_SERVICE_KEY` (file secret
  `.secrets/oc_service_key`); both or neither (startup rule).
- New public route `POST /api/auth/sso`; error codes `sso_code_invalid`, `sso_unavailable`,
  `sso_not_configured`. The phone API is unchanged.

### Open questions

| # | Question | State |
| --- | --- | --- |
| D1 | httpx at runtime | ✅ accepted (round 5) |
| T2.4 | Combined acceptance with order-checker's step 24 | 📌 on the server after both releases |

## Round 6 (2026-12-21)

Maintainer, on `OTA_UPDATES_SPEC.md`: "O1 yes, O2 accepted, O3 accepted, side note: installs and
updates will only work on LAN, so the service token and access is purely for its own operations
and console. O4 accepted, backlog. O5–O7 accepted." The release waits for OTA updates.

### Decisions

| # | Decision |
| --- | --- |
| O1 | A permanent release signing key, generated and backed up by the maintainer before the 0.2.0 app goes on the phone. |
| O2 | A debug build on the itel is uninstalled once; the release-signed 0.2.0 goes on by cable. |
| O3 | The update routes need no device key. **Installs and updates work on the LAN only**; Access and the service token are for routers' own operations and the console. |
| O4 | No 426 gate now (backlog). |
| O5 | Optional updates only with no shift open; a required one may interrupt and tracking restarts. |
| O6 | Hourly check, at app start and on "Check for updates"; "Later" hides that release. |
| O7 | OTA ships in v0.2.0 (plan step 4, before the release). |

### Consequences

- P-9 (plan step 4) answers the O3 side note: the update routes are refused through the tunnel
  (an Access Block application and nginx), and the app updates from a LAN address
  (`APP_UPDATE_ADDRESS`, handed out in `/today`).
- `device_v1.json` grows by the two update routes and `updates_address` in `/today`.

### Open questions

| # | Question | State |
| --- | --- | --- |
| O1–O7 | OTA updates | ✅ round 6 |
| P-9 | LAN-only updates (Access Block + nginx deny, `APP_UPDATE_ADDRESS`) | ❓ working default, the maintainer can veto |
| O4 | 426 gate for old APKs | 📌 backlog |
