# Deploy runbook

> Sections 1–3 are still headings from order-checker's `docs/DEPLOY_RUNBOOK.md`. Routers has not
> been deployed yet; v0.2.0 is the first deployment (§0 and §4).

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
      `OPS_START`, `OPS_END`, `WEB_PORT`, `SERVER_PORT`, `DB_PORT`). The three ports (default
      8090, 8091, 5433) free on the host (order-checker uses 8000, 5432 and its own web port).
- [ ] Secret files in `backend/.secrets/` (chmod 700, files 600): `postgres_password`,
      `app_password`, `database_url` (with the app password, always `@db:5432`: `DB_PORT` is only
      the host port), `admin_password`, `secret_key` (≥ 32
      random bytes). Never in `.env`.
- [ ] Start: `docker compose -f compose.yaml -f compose.prod.yaml up -d --build`. The startup
      guard passes (no "refusing to start" in `docker compose logs server`); migrations ran.
- [ ] `docker compose ps` shows `0.0.0.0:8090`, `0.0.0.0:8091` and `0.0.0.0:5433`; the console
      answers on `http://<LAN address>:WEB_PORT`, login works;
      `curl http://<LAN address>:SERVER_PORT/healthz` answers.

**Domain (Cloudflare tunnel; the phone works through it, E7)**

- [ ] A tunnel of routers' own in the dashboard (not order-checker's), its token in
      `.secrets/cloudflared_token` owned by UID 65532 (`compose.tunnel.yaml` header).
- [ ] The four Access applications **before** the public hostname
      `<routers hostname> → http://console:80` (`compose.tunnel.yaml` header): the hostname
      (e-mail one-time PIN), `/api/device` (Service Auth, service token `routers-phone`),
      `/api/device/enroll` (Bypass), `/api/device/app` (Block: app updates are LAN-only).
- [ ] `APP_UPDATE_ADDRESS` = the server's LAN address, so phones set up through the hostname
      update on the company Wi-Fi (OPERATIONS "Publishing an app release").
- [ ] The service token's Client ID as `DEVICE_ACCESS_CLIENT_ID` in `.env`, its secret in
      `.secrets/device_access_client_secret`; `PUBLIC_ADDRESS=https://<routers hostname>`.
- [ ] `TUNNEL_SUBNET` free on the host and not order-checker's `10.254.254.0/29` (default
      `10.254.253.0/29`); start with `-f compose.tunnel.yaml` as a third file.
- [ ] The console through the hostname asks for the PIN; the server log shows nginx's
      address (KNOWN_LIMITATIONS #17).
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

Outside operating hours (before OPS_START or after OPS_END), with no shift open. During
operations only for an urgent fix: a deploy restarts the server, and the phone buffers and resends
meanwhile, but the live map drops.

## 2. The window

1. Backup: the database dump and the photos archive (OPERATIONS "Backups").
2. Deploy the tag (OPERATIONS "Production deployment"); watch the server log until it is ready.
3. This release's steps in §4.
4. Smoke test: the console loads and logs in; `GET /api/meta` answers; the live map connects;
   the phone's next `/today` succeeds (its status in the app).

## 3. Rollback

Check out the previous tag and deploy it again. If the release added migrations, first downgrade
to the rollback revision named in its §4 section, with the new release's image still running:
`docker compose exec server alembic downgrade <revision>`. When the downgrade would lose data,
restore the backup taken in §2 instead.

## 4. Release-specific steps

### v0.2.1 (ports and the tunnel)

A deployment fix on top of v0.2.0 (PR #5). The console, server and PostgreSQL publish on
`0.0.0.0` in production too, each port set in `.env`. The server leaves the `tunnel` network:
the tunnel's only hostname is the console, which forwards `/api/` (the phone included). A
`DATABASE_URL` pointing at `db:<host port>` is refused with the reason.

- **Migrations:** none (head stays `0004`). Rollback revision: `0004`; roll back by deploying
  `v0.2.0` again.
- **Secrets and `.env`:** `.secrets/database_url` must say `@db:5432` (the port inside the
  network), whatever `DB_PORT` is. `.env`: `WEB_PORT` (8090), `SERVER_PORT` (8091, new),
  `DB_PORT` (5433), all free on the host; drop `TUNNEL_SERVER_IP` if it was set. Undo any
  local edit to the compose files (`git status` in the checkout is clean).
- **Scripts:** none.
- **Extra smoke tests:** `docker compose ps` shows `0.0.0.0:<WEB_PORT>`, `0.0.0.0:<SERVER_PORT>`
  and `0.0.0.0:<DB_PORT>`; `curl http://<LAN address>:<SERVER_PORT>/healthz` answers;
  `docker network inspect routers_tunnel` lists only the console and cloudflared. Through the
  hostname the console asks for the PIN, and `/api/device/today` without the Access headers is
  stopped by Access.
- **Relogin:** none.
- **Phone:** nothing to install.

### v0.2.0 (first deployment)

Routers' first release: order-checker's project structure, the route editor (step 1), console
sessions, the read-only viewer and the login through order-checker (step 2), and QR enrollment of
the phone, also through the public tunnel (step 3). Run §0 in full.

- **Migrations:** `0001` (initial) → `0002` (route source) → `0003` (sessions) → `0004`
  (enrollment codes), from an empty database. Rollback revision: none (first deployment; roll
  back by stopping the stack, the database holds nothing yet).
- **Secrets and `.env`:** `SECRET_KEY` and `ADMIN_PASSWORD` (the startup rules refuse
  placeholders); `PUBLIC_ADDRESS`. With the tunnel: `.secrets/cloudflared_token`,
  `.secrets/device_access_client_secret`, `DEVICE_ACCESS_CLIENT_ID`. With order-checker's login:
  the `sister-internal` network and `.secrets/oc_service_key` (OPERATIONS "Login through
  order-checker"). Without them, routers runs on its own login.
- **Scripts:** none.
- **Extra smoke tests:** log in, log out, "Log out everywhere"; Devices → Connect a phone shows a
  QR; the phone scans it (or the code) and its first shift reaches the live map. Through the
  hostname, `/api/device/today` without the Access headers is stopped by Access.
- **Order-checker login:** only once order-checker's release with its step 24 is deployed; then
  the combined acceptance (plan T2.4 with order-checker's T24.6).
- **Relogin:** n/a (first deployment).
- **Phone, once by cable** (ROUTERS_DELTA round 6, O2): outside a shift and with nothing waiting
  to upload ("Waiting to upload: 0"), uninstall the debug build if the itel has one (its setup is
  lost), then install the release-signed 0.2.0 (versionCode 2) and connect it (Scan QR). Publish
  the same APK with `scripts.publish_client_release` (versionCode 2), so the server knows its
  current release. From then on, versions arrive over the air on the company Wi-Fi.
  Settings → Install unknown apps: Routers is asked for once, at the first update.
