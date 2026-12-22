# Operations

> Scaffold (v0.2.0): headings from order-checker's `docs/OPERATIONS.md`. Until written: the
> comments in `backend/compose*.yaml`, `backend/.env.example` and `backend/.env.production.example`.

## Configuration

## Environment profiles

## Secret management: file-backed vs. environment-backed

## Production deployment

From `backend/` on the server, with `.env` from `.env.production.example` and the secret files in
`.secrets/` (DEPLOY_RUNBOOK §0 lists them):

```bash
git fetch && git checkout vX.Y.Z
docker compose -f compose.yaml -f compose.prod.yaml [-f compose.tunnel.yaml] [-f compose.sister.yaml] up -d --build
docker compose logs -f server      # "startup config accepted", then Uvicorn's ready line
```

The server runs `alembic upgrade head` before it starts, so migrations apply with the deploy.
It refuses to start on placeholder secrets (`settings_guard.py`); the log lists every problem
at once. The console is `http://<host>:${WEB_PORT:-8090}` (or the tunnel hostname).

## Domain access (Cloudflare Tunnel)

Routers has its **own** tunnel, token and network, separate from order-checker's (Q12). The
override is `backend/compose.tunnel.yaml`; its header is the reference:

- One public hostname, `<routers hostname> → http://console:80`, with four Cloudflare Access
  applications by path (the most specific wins): the hostname (e-mail one-time PIN, the
  console), `/api/device` (Service Auth with the service token `routers-phone`, the phone),
  `/api/device/enroll` (Bypass: the one-time code is the gate, rate-limited) and
  `/api/device/app` (Block: app updates are LAN-only). Create them first.
- The phone's service token: Client ID as `DEVICE_ACCESS_CLIENT_ID` in `.env`, the secret only in
  `.secrets/device_access_client_secret` (mounted by the override). The server gives it to a phone
  when it enrolls and in every `/today` answer, never in the QR. `PUBLIC_ADDRESS` is
  `https://<routers hostname>`.
- **Rotating the service token:** create the new token and add it to the `/api/device`
  application next to the old one; put the new id and secret on the server and restart; wait
  until every phone has synced (`/today` hands the new token over: a phone's "last seen" after the
  restart); then remove the old token from the application and delete it.
- The only public hostname is the console; the server has none and stays off the `tunnel`
  network, so cloudflared can't reach it directly. The `tunnel` network has fixed addresses
  (console .3, cloudflared .6 of `TUNNEL_SUBNET`, default `10.254.253.0/29`, which does not
  overlap order-checker's `10.254.254.0/29`). The server sees nginx's address
  (KNOWN_LIMITATIONS #17).
- Checked by `backend/tests/test_compose_overrides.py`.

## Shared network with order-checker

`backend/compose.sister.yaml` puts routers' `server` on the `sister-internal` network, where it
reaches order-checker's internal container (`http://oc-internal:8001`: the login handoff and
introspection; UNIFIED_LOGIN_SPEC §10). Create the network **once**, by hand, before either
stack uses it (`--internal`: no route out; neither stack creates it):

    docker network create --internal sister-internal

Then add `-f compose.sister.yaml` as the last file. Only the server joins; no port is published.
Every call over the network still carries a service key.

### Login through order-checker

1. On order-checker, issue routers' service key with its CLI (scopes `auth.handoff.redeem` and
   `auth.introspect`); it is shown once as `ocs_<id>.<secret>`.
2. Put it in `backend/.secrets/oc_service_key` (one line), readable by UID 65532:
   `sudo chown 65532:65532 .secrets/oc_service_key && sudo chmod 400 .secrets/oc_service_key`.
   `compose.sister.yaml` mounts it and sets `OC_INTERNAL_URL` (default
   `http://oc-internal:8001`). Both or neither: the server refuses to start with only one.
3. **Check the key before restarting.** Ten refused keys a minute lock routers out of
   order-checker for 5 minutes. The server log names a refused key
   (`order-checker refused routers' service key`) and the startup line says whether
   `oc-internal` is reachable. After a refusal routers makes no call to order-checker for a
   minute (and after a 429, until its `Retry-After`), so it sends at most one refusal a minute.
   **If routers was locked out anyway** (a 429 in the log), fixing the key doesn't lift the lock:
   wait the 5 minutes out before testing "Open routers" again.
4. Rotate (L5): issue a second key on order-checker, replace the file, restart routers, then
   revoke the old key there.

When order-checker is down, open sessions run until their access token ends (15 min); then the
console shows routers' own login, which always works (break-glass, L4).

## Publishing an app release

The phone updates itself from routers' server, **on the LAN only** (plan step 4, P-9): the update
routes are refused through the tunnel (nginx, and a fourth Access application `/api/device/app`
with a Block policy). Set `APP_UPDATE_ADDRESS` to the server's LAN address (for example
`http://<server LAN IP>:8090`) when the phones are set up through the public hostname; they get
it in `/today`. Without it a phone updates from its own server address.

1. Build the release APK signed with the release key (RELEASE.md §5) and check the signature:
   `apksigner verify --print-certs app-release.apk`.
2. From `backend/` on the server, a dry run, then publish:

        docker compose cp app-release.apk server:/tmp/app.apk
        docker compose exec server python -m scripts.publish_client_release /tmp/app.apk \
            --version-code <N> --version-name <x.y.z> [--min-supported <N>] [--notes "..."]
        # the same with --confirm

   The versionCode must rise; `--min-supported` makes older apps show "Update required".
   Published APKs stay in the `routers_releases` volume.
3. The phone finds it within an hour (or at once with "Check for updates"); the driver confirms
   Android's install prompt. Optional updates wait until no shift is open.

## Console sessions

Console logins are server-side sessions (15 min access tokens, 24 h refresh tokens; see
SYSTEM_REFERENCE §2). **After changing `ADMIN_PASSWORD`**, open the console and choose
**Log out everywhere** in the account menu: changing the password does not end sessions that are
already open. Changing `SECRET_KEY` also ends every session (all tokens stop verifying).

## Phone enrollment address

`PUBLIC_ADDRESS` is the address the phone uses to reach the server, put in the enrollment QR
(for example the server's LAN address with routers' port). Without it, **Connect a phone** on the
console answers "enrollment not configured" in staging and production (development falls back to
the console's own address). Typing the key still works without it.

## Logging

## Backups

Two durable assets, backed up together: the database (`routers_db-data`) and the photos
(`routers_photos`). From `backend/` on the server:

```bash
# nightly, e.g. from cron; keep 14 days, copy off the server
docker compose exec -T db pg_dump -U postgres -Fc routers > /srv/backups/routers-$(date +%F).dump
docker run --rm -v routers_photos:/photos:ro -v /srv/backups:/out alpine \
  tar czf /out/routers-photos-$(date +%F).tgz -C /photos .
```

Restore test (into a scratch database, never over the live one):

```bash
docker compose exec -T db createdb -U postgres routers_restore_test
docker compose exec -T db pg_restore -U postgres -d routers_restore_test < /srv/backups/routers-<date>.dump
docker compose exec -T db psql -U postgres -d routers_restore_test -c 'select count(*) from points'
docker compose exec -T db dropdb -U postgres routers_restore_test
```

## Retention

## Troubleshooting
