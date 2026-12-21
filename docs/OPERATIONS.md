# Operations

> Scaffold (v0.2.0): headings from order-checker's `docs/OPERATIONS.md`. Until written: the
> comments in `backend/compose*.yaml`, `backend/.env.example` and `backend/.env.production.example`.

## Configuration

## Environment profiles

## Secret management: file-backed vs. environment-backed

## Production deployment

## Domain access (Cloudflare Tunnel)

Routers has its **own** tunnel, token and network, separate from order-checker's (Q12). The
override is `backend/compose.tunnel.yaml`; its header is the reference:

- One public hostname, `<routers hostname> → http://console:80`, with three Cloudflare Access
  applications by path (the most specific wins): the hostname (e-mail one-time PIN, the
  console), `/api/device` (Service Auth with the service token `routers-phone`, the phone) and
  `/api/device/enroll` (Bypass: the one-time code is the gate, rate-limited). Create them first.
- The phone's service token: Client ID as `DEVICE_ACCESS_CLIENT_ID` in `.env`, the secret only in
  `.secrets/device_access_client_secret` (mounted by the override). The server gives it to a phone
  when it enrolls and in every `/today` answer, never in the QR. `PUBLIC_ADDRESS` is
  `https://<routers hostname>`.
- **Rotating the service token:** create the new token and add it to the `/api/device`
  application next to the old one; put the new id and secret on the server and restart; wait
  until every phone has synced (`/today` hands the new token over: a phone's "last seen" after the
  restart); then remove the old token from the application and delete it.
- The `tunnel` network has fixed addresses (server .2, console .3, cloudflared .6 of
  `TUNNEL_SUBNET`, default `10.254.253.0/29`, which does not overlap order-checker's
  `10.254.254.0/29`). The server trusts `X-Forwarded-For` only from cloudflared's address.
- Checked by `backend/tests/test_compose_overrides.py`.

## Shared network with order-checker

`backend/compose.sister.yaml` puts routers' `server` on the `sister-internal` network, where it
reaches order-checker's internal container (`http://oc-internal:8001`: the login handoff and
introspection; UNIFIED_LOGIN_SPEC §10). Create the network **once**, by hand, before either
stack uses it (`--internal`: no route out; neither stack creates it):

    docker network create --internal sister-internal

Then add `-f compose.sister.yaml` as the last file. Only the server joins; no port is published.
Every call over the network still carries a service key.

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
