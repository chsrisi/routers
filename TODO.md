# TODO

Everything that is **pending**: not done, not accepted, or not decided (as order-checker's
TODO.md).

Rules for this file:

- **Nothing here is done until the maintainer says so.** An item that looks finished is listed
  with a ✔? and the evidence, so it can be closed explicitly.
- **Only pending work stays.** An item that is done, ticked and decided is removed, not kept
  with a tick, and closed out where it was decided (spec question, delta round, plan row).
- New multi-step work goes through the planning flow (CLAUDE.md); once planned, its item here
  points at the plan step.

Contents: [1. Before the PoC is used for real](#1-before-the-poc-is-used-for-real) ·
[2. Pinned questions](#2-pinned-questions-spec-9-working-defaults-in-use) ·
[3. Acceptance waits](#3-acceptance-waits) · [4. Backlog](#4-backlog)

---

## 1. Before the PoC is used for real

- [ ] Build the APK (CI artifact `routers-debug-apk`, or locally) and check it on the operations phone: auto start at 08:00, the 15-minute watchdog, survival after a reboot, a full day of battery
- [ ] Deploy: `backend/.env` from `.env.production.example`, the secret files in `backend/.secrets/` (compose.prod.yaml lists them), `docker compose -f compose.yaml -f compose.prod.yaml up -d --build`, reachable from the phone (LAN address or the tunnel)
- [ ] In the console: add the phone (Devices), the places with their real positions: depot warehouse (watched, max dwell), operations, the far warehouse (watched), fuel stations / usual rest stops; the daily route
- [ ] Tell the driver what is tracked, when and why (spec §7) before the first day

## 2. Pinned questions (spec §9, working defaults in use)

Decided questions are in `docs/ROUTERS_DELTA.md` round 1 (2026-12-20): Q1, Q4, Q7, Q8, Q11, Q12.

| # | Question | Working default |
| --- | --- | --- |
| Q2 | Address → coordinates | Pins placed by hand |
| Q3 | Routing engine (⚠️ revisit) | Straight-line legs; Google Routes API within its free cap once a key is set (delta round 1) |
| Q5 | Company phone as a managed device (kiosk, no mock apps, location locked on) | Not managed; tampering is detected, not prevented |
| Q6 | Thresholds | Spec §4 values (`backend/src/domain/detect.py` `Thresholds`) |
| Q7 push | Alerts to the maintainer's phone | Parked (WhatsApp); console over WS + desktop notifications |
| Q8 login | One login with order-checker | Decided (delta round 2): code handoff + order-checker-style sessions; built in plan step 2 (T2.1–T2.4), waits for review and the combined acceptance with order-checker on the server |
| Q8 tracker tab | Order-checker shows routers' tracking | Parked, out of scope here |
| Q9 | Proof-of-delivery photo per checkpoint | Backend accepts `proof` photos and the console shows them in a shift's Photos tab, but the app has no button, a photo isn't tied to a checkpoint, and there's no reviewed/rejected state. Parked: a verifier on the proof photo |
| Q10 | Retention | Nothing is deleted yet |

## 3. Acceptance waits

- ✔? **Order-checker's project structure in routers (v0.2.0)**, branch `feat/project-structure`
  (local, not pushed): agent rules and Claude settings, compose and secrets layout, backend
  layers, console structure and styles, Android packages and build setup, CI, docs scaffolds.
  Evidence: SYSTEM_REFERENCE §7 checks pass; the OpenAPI document is identical to the PoC's; the
  full compose stack ran locally. For the maintainer: review the console (mock running, see the
  hand-over), then merge into `dev`.

## 4. Backlog

- Detour detector (Q3), recurring unexplained places report (spec §4.2), daily/weekly reports
- Thresholds editable in the console
- Retention job (spec §7) and a viewed-by audit log
- OTA updates (plan step 4, built; waits for review): the release key (the maintainer generates
  it, RELEASE.md §5) and its fingerprint; then CI signing (RT_* secrets); R8 with keep rules
  (the APK is 36 MB without it)
- A 426 gate for apps below the published minimum (OTA_UPDATES_SPEC O4)
- QR enrollment of a phone: dependencies accepted 2026-12-20; spec `docs/QR_ENROLLMENT_SPEC.md`
  waits for answers to E1–E8, then becomes plan step 1
- Cloudflare tunnel: `backend/compose.tunnel.yaml` is a scaffold (cloudflared with a token file
  only). Order-checker's fixed-address `tunnel` network with `FORWARDED_ALLOW_IPS` (real client
  IPs), the Access service token for the phone (`CF-Access-*` headers in the app) and the
  OPERATIONS "Domain access" guide are not in routers yet; decide with Q12
- Repository settings (maintainer, in progress): `dev` as the default branch, branch protection with `ci-ok`
  as the only required check, push `dev` and the feature branch when ready
- Response models for the API so the contracts cover responses (CODE_RULES §3 R1)
- Console: every text through `i18n/` (en, id); the app's strings likewise (CODE_RULES §3 R2)
- Fill the scaffold guides as routers grows: ARCHITECTURE, API, OPERATIONS, TESTING, RELEASE,
  DEPLOY_RUNBOOK, UX (docs/PROJECT.md)
- Redis (order-checker keeps tokens and tickets there): only if routers needs it; a new service,
  so ask first (commented in `backend/compose.yaml`)
- Console: per-shift export, phone layout review (UX checklist)
