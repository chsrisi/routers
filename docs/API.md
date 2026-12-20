# API guide

> Scaffold (v0.2.0): headings from order-checker's `docs/API.md`. The committed OpenAPI exports
> are the reference until this is written: `backend/openapi/device.json` (the phone) and
> `backend/openapi/admin.json` (the console).

## Authentication

## HTTP endpoints

## Phone API (`/api/device/*`, additive only)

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
| `invalid_token` | 401 | Admin token invalid or expired |
| `not_admin` | 403 | The token is not an admin token |
| `wrong_credentials` | 401 | Console login with a wrong username or password |
| `invalid_device_key` | 401 | Missing, malformed, unknown, rotated or disabled device key |
| `device_not_found`, `place_not_found`, `route_not_found`, `shift_not_found`, `flag_not_found`, `photo_not_found` | 404 | The id does not exist (`detail`: "not found") |
| `route_read_only` | 409 | Editing or deleting a route that comes from order-checker |
| `no_shift_at_time` | 409 | A photo whose time falls in none of the phone's recent shifts |
| `photo_too_large` | 413 | A photo over 15 MB |

## WebSocket protocol
