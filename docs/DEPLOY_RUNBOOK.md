# Deploy runbook

> Scaffold (v0.2.0): headings from order-checker's `docs/DEPLOY_RUNBOOK.md`. Routers has not been
> deployed yet (TODO.md §1).

## 0. Go-live checklist (first deployment)

Everything that must be true before the first real shift. Decisions: `ROUTERS_DELTA.md` round 1
(Q12: the same server as order-checker, an entirely separate compose project). Tick it in a copy
for the deployment; items that are still open live in `TODO.md` §1.

**Server and stack**

- [ ] Code: the release tag (`docs/RELEASE.md`) checked out in its own folder on the server, not
      inside order-checker's.
- [ ] Project name: `docker compose ls` shows `routers` next to order-checker's project; the
      volumes are `routers_db-data` and `routers_photos` (`compose.yaml` pins `name: routers`).
- [ ] `backend/.env` from `.env.production.example` (`APP_ENV=production`, `OPS_TZ`,
      `OPS_START`, `OPS_END`, `WEB_PORT`). `WEB_PORT` free on the host (order-checker uses 8000
      and its own web port).
- [ ] Secret files in `backend/.secrets/` (chmod 700, files 600): `postgres_password`,
      `app_password`, `database_url` (with the app password), `admin_password`, `secret_key` (≥ 32
      random bytes). Never in `.env`.
- [ ] Start: `docker compose -f compose.yaml -f compose.prod.yaml up -d --build`. The startup
      guard passes (no "refusing to start" in `docker compose logs server`); migrations ran.
- [ ] No database port published (`docker compose ps`), the console answers on
      `http://<LAN address>:WEB_PORT`, login works.

**Domain (Cloudflare tunnel; the phone works through it, E7)**

- [ ] A tunnel of routers' own in the dashboard (not order-checker's), its token in
      `.secrets/cloudflared_token` owned by UID 65532 (`compose.tunnel.yaml` header).
- [ ] The three Access applications **before** the public hostname
      `<routers hostname> → http://console:80` (`compose.tunnel.yaml` header): the hostname
      (e-mail one-time PIN), `/api/device` (Service Auth, service token `routers-phone`),
      `/api/device/enroll` (Bypass).
- [ ] The service token's Client ID as `DEVICE_ACCESS_CLIENT_ID` in `.env`, its secret in
      `.secrets/device_access_client_secret`; `PUBLIC_ADDRESS=https://<routers hostname>`.
- [ ] `TUNNEL_SUBNET` free on the host and not order-checker's `10.254.254.0/29` (default
      `10.254.253.0/29`); start with `-f compose.tunnel.yaml` as a third file.
- [ ] The console through the hostname asks for the PIN; the server log shows the visitor's IP.
- [ ] Without the token, `curl https://<routers hostname>/api/device/today` is stopped by Access;
      with `-H "CF-Access-Client-Id: …" -H "CF-Access-Client-Secret: …"` it reaches the server
      (401 without a device key). `POST /api/device/enroll` reaches the server without either.
- [ ] The phone enrolls by scanning the console's QR through the hostname and its shift data
      arrives.
- [ ] Before the shared network: `docker network create --internal sister-internal` once
      (`compose.sister.yaml`, plan T2.3).
- [ ] Order-checker login (T2.4): routers' service key in `.secrets/oc_service_key` (UID 65532,
      OPERATIONS "Login through order-checker"); the startup log says `oc-internal` is reachable;
      "Open routers" in order-checker's console lands logged in, and an order-checker logout ends
      the routers session within about a minute. After replacing a wrong key, wait 5 minutes if
      the log showed a 429: order-checker's lockout outlasts the fix.

**Backups**

- [ ] The nightly database dump and the photos copy (`docs/OPERATIONS.md` "Backups") scheduled,
      stored off the server.
- [ ] One restore tested into a scratch database before go-live.

**Phone**

- [ ] The release signing key made and kept safe (`docs/RELEASE.md` "Signing key"); CI secrets
      `RT_*` set; a signed release APK (`rt.versionCode` above every APK ever installed).
- [ ] With the maintainer's OK: installed on the operations phone; **Devices → Add a phone**;
      server = the LAN address, the key typed; every item on the setup card green (location
      "Allow all the time", notifications, exact alarms, no battery optimisation).
- [ ] Field checks (`TODO.md` §1): the shift starts at 08:00 by itself, the 15-minute watchdog,
      tracking survives a reboot, a full day on one charge.

**Console**

- [ ] Places at their real positions: the depot warehouse and the far warehouse **watched** with
      a max dwell, operations, the usual fuel and rest stops.
- [ ] The daily route (Routes, or from order-checker once it builds routes: delta round 1, Q1).
- [ ] Live map: the van appears within a minute of the shift starting; desktop alerts allowed in
      the browser.

**People and sign-off**

- [ ] The driver told what is tracked, when and why, before the first day (spec §7).
- [ ] One supervised day: the trail is complete, the flags make sense, nothing is flagged that
      shouldn't be. Thresholds unchanged until 1–2 weeks of data (Q6 pinned).

## 1. When to deploy

## 2. The window

## 3. Rollback

## 4. Release-specific steps
