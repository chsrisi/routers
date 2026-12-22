# Unified login: routers' side

Side discussion for `chsrisi/order-checker#100`. Checked against routers `5ba1a18` and the
order-checker review comments on the issue (verified there against `6984e15`, v2.0.0).
Status: **accepted** (`ROUTERS_DELTA.md` round 2, 2026-12-21), including routers' session model
(§8). Built in plan step 2.

## 1. Where routers is today (verified in the code)

- One admin account from the environment (`ADMIN_PASSWORD`); no users table.
- Console tokens: HS256 with routers' own `SECRET_KEY` (`services/auth_service.py`,
  `algorithms=["HS256"]`).
- Route roles: `admin`, `device`, `public` (`tests/contracts/route_roles.json`). Devices use
  `rt_<id>.<secret>` keys, untouched by this design.

## 2. Corrections taken from the review

- The issue said order-checker builds a JWKS that no route serves. That is true today, but
  `GET /.well-known/jwks.json` existed until 2.0.0 and was removed with contract v1. It isn't a
  new endpoint, and bringing it back changes order-checker's v1-removal tests and docs.
- All four security points and the four gaps are accepted. The design below answers each of
  them.

## 3. Proposal: sign in at order-checker, keep a routers session (authorization-code style)

Routers **never accepts order-checker tokens from a browser**. The console signs in through a
one-time code, and routers then issues its own HS256 session as it does today.

1. In order-checker's console, "Open routers" calls `POST /auth/handoff` (a new endpoint). It
   returns a one-time code: random, single use, 60 s, tied to `aud=routers.bakingholic:<env>`
   and to the user's session (`sid`).
2. The browser goes to `https://<routers console>/sso#code=<code>`. The code is in the fragment,
   so it isn't sent in requests or `Referer`. It is single use and short-lived, like an OAuth
   authorization code.
3. Routers' backend redeems the code on the shared internal network with
   `POST /auth/handoff/redeem`, authenticated with routers' service key. Order-checker answers
   `{sub, sid, name, lang, routers_role}`. `routers_role` comes from a new order-checker
   permission (`routers.admin` or `routers.view`) and is given only in this answer, never in
   order-checker's own tokens.
4. Routers issues its own session token with `sub`, `sid`, `role`, `iss=routers`, and a 15 min
   TTL.
5. **Revocation:** routers calls `POST /auth/introspect` with the `sid`, at most every 60 s per
   session (cached), on the internal network. A revoked session or a removed user ends the
   routers session within a minute.
6. **Fallback:** routers' own environment admin login stays, for when order-checker is down.

This answers the review as follows:

- **#1 (refresh tokens look like access tokens) and #3 (algorithm confusion):** they don't
  arise, because routers has one decode path (HS256, its own secret) and never verifies
  order-checker's JWTs.
- **#2 (no shared audience):** no order-checker token ever reaches routers or its logs. A leaked
  routers token is worthless at order-checker.
- **#4 (slower revocation):** handled by introspection, within about 60 s.
- **JWKS:** not needed for this flow, so order-checker can leave its v1 removal as it is. If
  JWT verification is ever wanted later, the review's rules apply: a separate RS256-only
  verifier, exact `iss`/`aud`, the JWKS URL from config, and a rate-limited refetch on an
  unknown `kid`.
- **Login handoff:** no token appears in a URL; the code sits in the fragment and is single use.

## 4. Service keys (both directions)

Service keys are hashed API keys with fixed scopes. They are not refresh tokens, so several
workers don't race on single-use refreshes.

| Key | Held by | Scopes |
|---|---|---|
| routers → order-checker | routers (`.secrets/`) | `auth.handoff.redeem`, `auth.introspect`, `routes.read` (T1.4) |
| order-checker → routers | order-checker's fork (the tracker tab, parked) | to be decided when the tab is planned; read-only by default |

The routers → order-checker key gets a new fixed role on order-checker without the `CONSOLE`
permission.

## 5. Transport

As in the follow-up comment: a shared external Docker network (`sister-internal`) with only the
two backend containers attached, added in a small extra compose file on each side (like
`compose.tunnel.yaml`). There are no new published ports, and the databases and Redis stay off
it. Routers never touches order-checker's Redis or database.

## 6. Questions (each with a recommendation)

| # | Question | Recommendation |
|---|---|---|
| L1 | Code handoff (above) or JWT verification with a token exchange? | Code handoff: one decode path in routers, no JWKS, nothing from order-checker in the browser |
| L2 | Routers roles from order-checker | `routers.admin` → `admin`, `routers.view` → a new read-only `viewer` role (routers adds it) |
| L3 | Introspection cache | 60 s; on an order-checker outage, keep live sessions until their 15 min TTL, then fall back to the local login |
| L4 | Keep routers' environment admin login? | Yes, as the break-glass login; document it in OPERATIONS |
| L5 | Service-key rotation | Manual, by the maintainer, with two valid keys during the switch |
| L6 | Who builds first? | Order-checker: the handoff, redeem and introspect endpoints plus the service-key role. Routers follows with `/sso`, the redeem client and the `viewer` role. |

## 7. What routers adds (plan step 2)

- `PUBLIC`/`SISTER` settings: the order-checker internal URL and the service key path.
- `/sso` in the console; `POST /api/auth/sso` (redeem the code, issue the session).
- An introspection cache in `auth_service`, and the `viewer` role in route roles.
- `compose.sister.yaml` for the shared network, with tests like those in
  `test_compose_overrides.py`.
- httpx becomes a runtime dependency (also needed for T1.3 and T1.4).

## 8. Routers' sessions (decided: order-checker's style, HS256)

Order-checker's model (read on its `origin/dev`, d70ae7b): RS256 access tokens (15 min) and
refresh tokens (24 h), both carrying `sid` and `type`; an `auth.sessions` row per login; every
request verifies the signature and then loads the user together with a live session in one
query, so logout, an admin logout or a removed user answers 401 on the next request; refresh
tokens are single use (deleted and read in one statement) and rotate within the same session.

Routers copies the session part and keeps HS256:

- `sessions(id, username, source local|oc, oc_sid, created_at, expires_at, last_seen_at,
  checked_at, revoked_at, ip_address, agent)` and `refresh_tokens(jti, session_id, expires_at)`.
- Access token: HS256, `sub`, `sid`, `role`, `type=access`, `iss=routers`, 15 min. Refresh
  token: `type=refresh`, 24 h, single use, rotated.
- Every console request and the WebSocket check the session row; revoking closes the session's
  sockets.
- `oc` sessions are rechecked with order-checker's introspection at most every 60 s
  (`checked_at`); a negative answer revokes the routers session.
- No RS256: nobody else verifies routers' tokens, and the session check makes the signature
  only a tamper seal.

## 9. Order-checker's proposed shapes (2026-12-21, pending order-checker's own delta round)

The order-checker session answered with five changes, checked against its `origin/dev`. They
refine §3–§5 without changing routers' decisions. They are **proposed, not final** until
order-checker's maintainer round (its plan step 24); routers builds T2.4 against the final ones.

1. **Service-key endpoints under `/internal/`**, which order-checker's nginx never proxies (it
   proxies `^/(auth|admin|outbound|items|shopee|meta|v2)`, and that is what its tunnel exposes):
   `POST /internal/auth/handoff/redeem`, `POST /internal/auth/introspect`,
   `GET /internal/routes?date=` (replaces `MAP_DISPLAY_SPEC.md`'s `/api/routes`; order-checker
   has no `/api` prefix). `POST /auth/handoff` stays a console route (the user's bearer token).
   The service key is still the real gate: order-checker's port 8000 is published on the LAN.
2. **Service keys are not users:** a separate `auth.service_keys` table (name, SHA-256 of a
   high-entropy key, audience, scopes, revoked_at), scopes checked per endpoint, no
   `auth.users` row. This replaces "a new fixed role without `CONSOLE`" (§4). Scope names as in
   §4.
3. **Answer fields:** redeem answers `{sub, sid, lang, routers_role}` (no display name exists;
   routers shows `sub`). Introspect takes `{sid, sub}` and answers
   `{active, routers_role: "admin" | "view" | null}`; a missing session, a removed user or a
   lost permission are all `active: false`.
4. **Redeem rules:** the code is kept in order-checker's Redis and taken with GETDEL (single use,
   60 s); redeem rechecks the live session and the permission; the code's audience must match the
   key's; failures are rate-limited. `POST /auth/handoff` answers 403 without a routers
   permission, and 503 when Redis is down (routers' own login applies then).
5. **Permissions:** `routers.admin` and `routers.view` are new order-checker permissions; which
   order-checker roles get them is order-checker's maintainer decision. No order-checker role is
   read-only today, so routers' `viewer` may have no order-checker user at first.

**Network:** `sister-internal` is created once by hand with
`docker network create --internal sister-internal` (no outbound route), listed in both deploy
runbooks, and declared `external: true` in each stack's `compose.sister.yaml`, so neither stack
creates it. Only the `server` container joins it on each side.

**Version:** additive on order-checker (2.1.0 or 2.2.0, the maintainer's call); its operator
contract v2 is untouched.

**Update (2026-12-21, still proposed; order-checker's spec U2, its plan step 24):** the
`/internal/*` routes move to a separate `oc-internal` container (same image, only those routes,
no background tasks), on order-checker's default network and `sister-internal`, never on the
tunnel, with no published port. Order-checker's main `server` does not join `sister-internal`,
so routers cannot reach order-checker's main API. Reason: order-checker's `api.<domain>` tunnel
hostname sends every path straight to `server:8000`, so a path prefix alone isn't a gate.
For routers: the order-checker base URL setting is `http://oc-internal:8001`; routers'
`compose.sister.yaml` is unchanged. Also proposed: service keys `ocs_<id>.<secret>` as
`Authorization: Bearer`; redeem failures 400 `invalid_code`, a bad key 401
`invalid_service_key`, rate limits 429; `POST /auth/handoff` also returns `url` (the configured
routers `/sso` URL).

## 10. Final shapes (order-checker's UNIFIED_LOGIN_DELTA round 1, 2026-12-21)

Decided on order-checker's side; routers' T2.4 is built against these. Base URL
`http://oc-internal:8001` (on order-checker's default network and `sister-internal` only). Service
keys `ocs_<id>.<secret>` as `Authorization: Bearer`, issued by a CLI on order-checker and audited.

| Call | Who | Answers |
| --- | --- | --- |
| `POST /auth/handoff` | order-checker console (bearer, `routers.view` or `routers.admin`) | 200 `{code (urlsafe, 43), expires_in: 60, url: "<ROUTERS_CONSOLE_URL>/sso"}`; 403 `routers_not_allowed`; 503 `handoff_unavailable`. The console opens `url#code=<code>` in a new tab. |
| `POST /internal/auth/handoff/redeem` `{code}` | routers (scope `auth.handoff.redeem`) | 200 `{sub, sid, lang, routers_role: "admin" \| "view"}`; 400 `invalid_code` for any failure (unknown, used, expired, wrong audience, session or permission gone); 401 `invalid_service_key`; 429 |
| `POST /internal/auth/introspect` `{sid, sub}` | routers (scope `auth.introspect`) | 200 `{active: true, routers_role}` or `{active: false, routers_role: null}`; 401 `invalid_service_key`; 429. Never 404 or 403 for a missing session. |

- Rate limits: bad keys 10 a minute per source address, then 429 for 5 minutes (fails closed if
  order-checker's Redis is down); redeem failures 30 a minute per key. Codes last 60 s, single
  use.
- **U1:** order-checker's `admin` and `dev` both get `routers.admin` (its admins edit routes in
  routers). No order-checker user gets `view` for now; routers' `viewer` role (T2.2) still works
  once a role carries it.
- **U9:** order-checker builds this in its step 24, in the same order-checker release as step 23
  (camera scanning, #99). Its delta round 2 (2026-12-21) builds step 24 in parallel with step 23
  (plan T24.1–T24.6 in order-checker PR #103); no shape changed.
- Reserved, not built: `GET /internal/routes?date=` and the `routes.read` scope (with
  order-checker's routes tab; routers' T1.4).
- Network: `docker network create --internal sister-internal`, once, by the maintainer; both
  projects declare it `external: true`.

**Built on order-checker's side (2026-12-21, branch `feat/unified-login`, not merged or released;
it ships with its step 23).** It matches the shapes above. Details for routers' T2.4:

- `lang` is always `id` or `en` (never null).
- Introspect also answers `active: false` once order-checker's session has expired, not only
  when it was revoked.
- `503 service_auth_unavailable` when order-checker can't check keys. Routers treats it like
  order-checker being down: live sessions run to their TTL, then the local login.
- `429` carries `Retry-After`. Ten bad-key attempts in a minute lock the source address out for
  5 minutes, so a wrong key in routers' `.secrets/` locks routers out until it clears; check the
  key before restarting into a loop.
- `GET /healthz` on `oc-internal:8001` answers `{"status": "ok"}` (for routers' readiness log).
- Acceptance on the server, after the combined release, together with routers' T2.4 (order-checker
  T24.6).

**Built on routers' side (2026-12-21, plan T2.4, branch `feat/project-structure`, local).**

- `services/oc_client.py` (httpx, 2 s connect / 5 s timeout, no redirects). Only a clear answer
  counts: 400 on redeem is an invalid code; 401, 429, 5xx, a timeout or an odd body is
  "unavailable". A refused key is logged as an error and pauses every call for 60 s (a 429: its
  `Retry-After`, at most 300 s), so at most one refusal a minute reaches order-checker's lockout
  (10 a minute per source address, 5 minutes, even for a good key; confirmed by order-checker,
  its PR #104).
- `POST /api/auth/sso {code}`: the code must be url-safe (16–128 characters) before order-checker
  is asked; 400 `sso_code_invalid`, 503 `sso_unavailable`, 409 `sso_not_configured`. The session
  is `source: oc`, `username` = `sub`, `oc_sid` = `sid`, `checked_at` = now; the answer adds
  `lang`.
- Recheck: the scheduler asks about every `oc` session not confirmed in the last 55 s (so about
  once a minute), stopping at the first unusable answer; every refresh of an `oc` session asks
  first. `active: false` revokes the session and closes its sockets (4401); a changed
  `routers_role` is taken over. Unavailable: no refresh (401), the access token runs out (L3).
- Console: `main.ts` reads `/sso#code=`, replaces the address with the console's root, signs in
  and takes over `lang`; a failure shows on the login page. A session already open in that
  browser is logged out first.
- "Log out everywhere" is scoped to the user **and** source, so the local `admin` and an
  order-checker user named `admin` stay apart.
- Deploy: `compose.sister.yaml` sets `OC_INTERNAL_URL` and mounts `.secrets/oc_service_key`.
