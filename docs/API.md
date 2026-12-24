# API guide

> Scaffold (v0.2.0): headings from order-checker's `docs/API.md`. The committed OpenAPI exports
> are the reference until this is written: `backend/openapi/device.json` (the phone) and
> `backend/openapi/admin.json` (the console).

## Authentication

- **Console:** `POST /api/auth/login` `{username, password}` → `{access_token, refresh_token,
  token_type, username}`. Send `Authorization: Bearer <access_token>` (15 min); photo links
  and the WebSocket take `?token=`. `POST /api/auth/refresh` `{refresh_token}` → a new pair (the
  old refresh token is spent). `POST /api/auth/logout` ends this session;
  `POST /api/auth/logout-all` ends every session of the user (`{ended: n}`). The WebSocket closes
  with code 4401 when its session ends.
- **Console, from order-checker:** `POST /api/auth/sso` `{code}` (the one-time code from
  `/sso#code=<code>`) → the same pair plus `lang` (`id` or `en`). The session is rechecked with
  order-checker about once a minute and at each refresh.
- **Phone:** `Authorization: Bearer rt_<id>.<secret>` (device key).

## HTTP endpoints

## Phone API (`/api/device/*`, additive only)

- `POST /api/device/enroll` `{code}` (**no key**; rate-limited per IP, 10 a minute): trades a
  one-time enrollment code (from the console's QR, `rt-enroll:1:<address>:<code>`, or typed as
  `ABCD-1234`) for `{key, device: {id, name, driver_name}}`. Using it rotates the device's key.
- `GET /api/device/app/latest` (**no key**, LAN only: refused through the tunnel) → the newest
  published app `{version_code, version_name, apk_url, sha256, size_bytes,
  min_supported_version_code, notes, published_at}`, 404 `release_not_found` while none;
  `GET /api/device/app/apk/{version_code}` → the APK (404 `apk_not_found`). `/today` carries
  `updates_address`: the LAN address to update from, or null (then the phone's own server).
- Console side: `POST /api/admin/devices/{id}/enrollment-code` → `{code, qr_text, address,
  expires_at, device}` (10 minutes; a new code replaces the device's unused one).

## Datetimes

## Request size limits

## Errors

### Error codes

An error answer is `{"detail": "<English text>", "code": "<snake_case>"}` (plus `params` when the
text names values). `detail` keeps the text it always had; the code is additive. Codes are never
reused for another meaning (`backend/src/exceptions.py`).

| Code | Status | When |
| --- | --- | --- |
| `missing_token` | 401 | No admin token |
| `invalid_token` | 401 | Access token invalid or expired, or its session ended (logout, revoked, expired) |
| `invalid_refresh_token` | 401 | Refresh token invalid, expired, already used, or its session ended (for an order-checker session also: order-checker ended it or can't be asked) |
| `not_admin` | 403 | A write by a read-only viewer session, or a token that isn't a console session |
| `sso_code_invalid` | 400 | Order-checker login code malformed, unknown, used or expired (one answer for all) |
| `sso_unavailable` | 503 | Order-checker can't be asked now (down, busy, or it refused routers' key) |
| `sso_not_configured` | 409 | `OC_INTERNAL_URL` / `OC_SERVICE_KEY` not set |
| `wrong_credentials` | 401 | Console login with a wrong username or password |
| `invalid_device_key` | 401 | Missing, malformed, unknown, rotated or disabled device key |
| `device_not_found`, `place_not_found`, `route_not_found`, `shift_not_found`, `flag_not_found`, `photo_not_found` | 404 | The id does not exist (`detail`: "not found") |
| `enrollment_code_invalid` | 404 | Unknown, used or expired enrollment code (one answer for all three) |
| `too_many_enrollments` | 429 | More than 10 enrollment tries a minute from one IP |
| `device_disabled` | 403 | Enrolling, or making a code for, a disabled device |
| `enrollment_not_configured` | 409 | `PUBLIC_ADDRESS` unset outside development |
| `release_not_found` | 404 | No app release published yet (`/api/device/app/latest`) |
| `apk_not_found` | 404 | No published APK with that versionCode |
| `route_read_only` | 409 | Editing or deleting a route that comes from order-checker |
| `no_shift_at_time` | 409 | A photo whose time falls in none of the phone's recent shifts |
| `photo_too_large` | 413 | A photo over 15 MB |

## WebSocket protocol

`/api/admin/ws?token=<access token>`; one JSON object per event, by `type`: `position`, `flag`,
`shift`, `photo`, `stale`, `device_enrolled` (`{device: {id, name, driver_name}}`, a phone
used its enrollment code). Closed with 4401 when the session ends.

`position` is sent once per phone batch: `{device_id, point, points, heartbeat}`. `point` is the
device's last point and `heartbeat` its last heartbeat; `points` (from backend 0.2.2) lists every
point of the batch in time order as `{t, lat, lng, accuracy, shift_id}`, so the live trail follows
the road between batches. A console that was disconnected misses these: it fetches the open
shift's `/api/admin/shifts/{id}/track` again on reconnect.
