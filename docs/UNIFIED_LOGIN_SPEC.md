# Unified login: routers' side

Side discussion for `chsrisi/order-checker#100`. Checked against routers `5ba1a18` and the
order-checker review comments on the issue (verified there against `6984e15`, v2.0.0).
Status: **proposal, waits for the maintainer's go** before it is posted to the issue or sent to
the order-checker session. No code changes.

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

## 7. What routers would add (later, on a go)

- `PUBLIC`/`SISTER` settings: the order-checker internal URL and the service key path.
- `/sso` in the console; `POST /api/auth/sso` (redeem the code, issue the session).
- An introspection cache in `auth_service`, and the `viewer` role in route roles.
- `compose.sister.yaml` for the shared network, with tests like those in
  `test_compose_overrides.py`.
- httpx becomes a runtime dependency (also needed for T1.3 and T1.4).
