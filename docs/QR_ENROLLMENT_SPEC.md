# QR enrollment of a phone: spec

> Planning flow step 1 (CLAUDE.md). Checked against routers `0ae9470` (branch
> `feat/project-structure`), order-checker `ca9c78c` (`ref/`, its device enrollment) and
> order-checker `c2cf128` (branch `feat/camera-scan`, its camera scanning; draft PR #99 to `dev`,
> not merged and still changing in T23.4–T23.6: re-check the copied files against it, or against
> `dev` once merged, before T1.3). No code changes yet.
> Maintainer, 2026-12-20: "continue with the spec, new deps are accepted" (CameraX, zxing-cpp,
> a QR encoder in the console).

## 1. Goal

Connecting a phone today means typing a 40-character key (`rt_<id>.<secret>`) and the server
address from the console's screen into the app. With QR enrollment the console shows a QR, the
phone scans it and is connected: the right server, a fresh key, no typing. Typing stays as the
fallback.

## 2. Current behaviour (verified in the code)

| Piece | Today | Where |
| --- | --- | --- |
| Device key | `rt_<id>.<secret>`, `secrets.token_urlsafe(24)`; only the secret's hash is stored (`devices.key_hash`) | `services/auth_service.py` `new_device_key` |
| Showing it | **Add a phone** and **New key** answer the full key once; the console shows it as text with "enter this key and this console's address" | `routers/admin_devices.py`, `services/device_service.py`, `views/DevicesView.vue` |
| Rotating | Replaces the hash at once: the old key stops working on the next request | `services/queries/devices.py` `rotate_key` |
| Phone setup | Two text fields (server, key) and **Connect**, which saves both and calls `/api/device/today` | `ui/Screens.kt` `Setup`, `settings/Prefs.kt` |
| Phone auth | `Authorization: Bearer <key>` on every call | `net/Api.kt` |
| Camera | Only through the system camera app (`TakePicture`) for photos; no CAMERA permission; `uses-feature camera required=false` | `ui/Screens.kt`, manifest |
| Server's public address | Not known to the server (no setting) | `src/config.py` |
| Redis | None (order-checker keeps its codes in Redis) | `compose.yaml` |

## 3. Order-checker's design, and what transfers

Order-checker (`device_enroll_service.py`, `managers/device_enroll_manager.py`, console
`EnrollDeviceDialog.vue` + `lib/qr.ts`, app `EnrollSection.kt`):

- An admin asks for a **one-time code**: 8 characters of Crockford base32 (no I, L, O, U), valid
  10 minutes, one live code per admin. The console shows it as a QR
  (`oc-enroll:1:<address>:<code>`) and as text `ABCD-1234`, with a countdown.
- The QR carries **no secret but the code**. The address comes from a server setting
  (`DEVICE_ENROLL_ADDRESS`; 409 `enrollment_not_configured` when unset).
- The phone sends the code (`POST /api/device/enroll`, no auth) and gets its credentials back.
  The code is consumed atomically (GETDEL), attempts are rate-limited per IP (10 a minute; 429).
- Order-checker's phone also proves a key pair (signature over the code) and gets an
  update token and a config. Routers has neither key pairs nor OTA: **not transferred**.
- Order-checker scans the QR with its hardware scanner (a keyboard wedge typing into a field).
  Routers' phone has no scanner, so it needs the camera: order-checker's `feat/camera-scan`
  (CameraX 1.7.0 + zxing-cpp 3.2.2, `ZxingDecoder`, `CameraEngine`, `CameraSheet`: a full-screen
  dialog that closes after one accepted read, with an optional `check` to refuse a code).

## 4. Proposed design

### 4.1 Flow

```text
Console  Devices → Add a phone / Connect again  ──POST /api/admin/devices/{id}/enrollment-code──▶ server
         ◀── {code, qr_text, address, expires_at}   (no key yet: the old key keeps working)
         shows the QR + "ABCD-1234" + countdown

Phone    Setup → Scan QR  (camera, CameraSheet; or type the code)
         ──POST <address>/api/device/enroll {code}──▶ server
         ◀── {key, device: {id, name, driver_name}}   (code consumed, key rotated now)
         saves server + key, calls /api/device/today as Connect does today

Console  live update "device_enrolled" → the dialog closes: "Connected: <name>"
```

### 4.2 Server

- **Code:** 8 characters Crockford base32, 10 minutes, **tied to one device** (routers creates
  the device first, then enrolls the phone into it; order-checker creates the device on
  enroll). A new code for the same device replaces the old one. Typed codes are normalised as in
  order-checker (case, spaces and dashes ignored; I/L→1, O→0).
- **Storage: a table, not Redis** (no new service): `enrollment_codes(code_hash, device_id,
  created_by, expires_at, used_at)`, the code hashed like the keys. Consumed with one
  `UPDATE … SET used_at = now() WHERE code_hash = … AND used_at IS NULL AND expires_at > now()
  RETURNING device_id`, so two racing requests cannot both win. A new table needs a migration
  (additive; no drop).
- **Consuming rotates the key** and answers it once: the phone that scanned holds the only valid
  key. A device that is disabled cannot be enrolled (403 `device_disabled`).
- **Rate limit** without Redis: per client IP, 10 attempts a minute, in a manager in process
  memory (`services/managers/enroll_limiter.py`). Enough for one server process; noted as a
  limitation. 8 base32 characters are 40 bits, and a code lives 10 minutes: guessing is not
  practical at 10 tries a minute.
- **Address in the QR:** a setting `PUBLIC_ADDRESS` (the address the phone uses, e.g. the LAN
  address `http://192.168.1.x:8090` or the tunnel hostname). 409 `enrollment_not_configured`
  when unset, as order-checker.
- **Routes** (all additive; the device contract grows by one route):
  - `POST /api/admin/devices/{id}/enrollment-code` (admin) → `{code, qr_text, address,
    expires_at}`.
  - `POST /api/device/enroll` (no auth; codes `enrollment_code_invalid` 404,
    `too_many_enrollments` 429, `device_disabled` 403) → `{key, device}`.
- **QR text:** `rt-enroll:1:<address>:<code>`. The phone refuses anything else (an
  order-checker QR, a URL) with "Not a Routers code", before any request.
- **Audit:** a `device_events` row on the device (`kind: enrolled`, the admin who made the code),
  and the live message `device_enrolled` to the consoles.

### 4.3 Console

- **Add a phone** asks for the name and driver as today, then shows the enrollment dialog
  instead of the key. Each device card gets **Connect a phone** (a new code for that device).
- The dialog: the QR (SVG), the code as `ABCD-1234`, the address, a countdown, **New code**, and
  "Type the key instead" which falls back to today's **New key** (the key shown once).
- QR encoder: **bwip-js** as order-checker (`lib/qr.ts`: only the QR encoder imported; the SVG
  holds paths only, so it is safe in `v-html`).
- Both widths (UX §1.3): on a phone the dialog is full width and the QR at least 200 px.

### 4.4 Phone app

- Setup card: **Scan QR** (primary), "Enter the code" (a field for `ABCD-1234` plus a server
  field), and "Enter a key" (today's fields, kept as the last fallback).
- **Camera:** copy from order-checker's `feat/camera-scan`, adapted to routers' packages:
  `scan/camera/BarcodeDecoder.kt` (`ZxingDecoder`, formats **QR only**), the engine
  (`CameraXSurface.kt`: Preview + ImageAnalysis 1280×720, KEEP_ONLY_LATEST, ViewPort crop, torch),
  `CameraHost` (real and fake surface for tests) and `CameraSheet` (one read, `check` refusing
  non-`rt-enroll` texts). Not copied: `CameraStrip`, `ScanField`, `CameraCovers`,
  `CameraRepeatRule` and `chooseAimed` (order-checker's continuous scanning; a QR on a screen is
  one code).
- **Permission:** `CAMERA` in the manifest, asked when **Scan QR** is tapped (not at start). If
  refused: "Camera not allowed" with an app-settings button, and the typed fallbacks.
  `uses-feature camera required=false` stays.
- **Already connected:** a phone with a working key shows "Connect again" behind a confirmation,
  since enrolling rotates the key the phone is using.
- Feedback on a read: haptic confirm; on success the setup card turns into the checklist as
  today.
- Dependencies (accepted 2026-12-20): `androidx.camera:camera-core`, `-camera2`, `-lifecycle`,
  `-compose` 1.7.0 and `io.github.zxing-cpp:android` 3.2.2; order-checker measured +0.85 MB on
  the release APK. Added to `gradle/libs.versions.toml` with the approved-deps note.

## 5. Privacy and security

- The camera is used only while the scan sheet is open, for the QR; nothing is stored or sent
  but the decoded text's code. Within the spec's boundary (§1, §7): no new tracking or
  collection.
- The QR shows no key. Someone who photographs it has at most 10 minutes and one use, and using
  it disconnects the real phone (visible on the console at once). The dialog says so: "Anyone
  who scans this connects as <device>".
- `/api/device/enroll` is the only unauthenticated device route; it is rate-limited and answers
  the same 404 for unknown, used and expired codes.

## 6. Tests

- Backend: code creation and replacement, normalisation, consume once (a racing second consume
  gets 404), expiry, disabled device, rate limit, the key works and the old one does not, audit
  event and live message (PostGIS integration); `device_v1.json` grows by `/api/device/enroll`
  only; `route_roles.json` gains the two routes; error codes registered in `API.md`.
- Console: `lib/qr.test.ts` (SVG paths only, `groupCode`), the dialog's countdown and
  `device_enrolled` close (vitest).
- Phone: JVM tests for the QR text parser and code normalisation; Robolectric Compose tests of
  the setup card with a fake camera (order-checker's `CameraViewsTest` pattern); an instrumented
  decoder test on generated QR PNGs (`androidTest`, order-checker's `make_labels.py` approach),
  since the emulator's camera can't feed frame analysis (`docs/TESTING.md`).
- Acceptance on the real phone (itel A6611L): scan the console's QR from a laptop screen, in
  daylight and indoors. **Needs the maintainer's OK to install on it.**

## 7. Questions (each with a recommendation)

| # | Question | Recommendation |
| --- | --- | --- |
| E1 | Codes tied to a device created first (routers today), or a device created on enroll (order-checker)? | **Tied to a device.** The console already names the device and driver first; no unnamed devices appear. |
| E2 | Store codes in a table or add Redis? | **Table** (`enrollment_codes`). No new service; one row per code; atomic consume in SQL. |
| E3 | Rotate the key at code creation or at consume? | **At consume.** The phone in use keeps working until the new one is connected. |
| E4 | Address in the QR: a setting, or the console's own origin? | **Setting `PUBLIC_ADDRESS`**, with the console offering its origin when unset in development. The console may be opened through another address than the phone uses (localhost, the tunnel). |
| E5 | Keep typing the full key as a fallback? | **Yes**, behind "Enter a key": works without a camera and for old APKs (they only know the key). |
| E6 | Code lifetime and length | **10 minutes, 8 characters**, as order-checker. |
| E7 | **Decided otherwise (ROUTERS_DELTA round 4): the phone works through the tunnel; the token comes with the key, never in the QR.** Through the tunnel: the phone must pass Cloudflare Access (service-token headers) before it can enroll. Put the Access client id and secret in the QR? | **Not in this step.** Enroll over the LAN address (Q12 places the server on the LAN). If the phone must use the tunnel, a later step adds the service token to the enroll answer (order-checker's T8.5) and the LAN-only first enroll stays. Depends on Q12. |
| E8 | Indonesian texts for the new screens? | **Yes, both**: the new console dialog through `i18n/` (en, id), the app's new strings in `values/strings.xml` and `values-en/` (the start of CODE_RULES §3 R2). |

## 8. Proposed plan shape (after the answers)

Step 1 in `docs/IMPLEMENTATION_PLAN.md`, one task each:

1. **T1.1 Server:** table and migration, settings, the two routes, limiter, audit, live message,
   tests, contracts (additive), API.md error codes.
2. **T1.2 Console:** bwip-js, `lib/qr.ts`, the enrollment dialog on Devices, i18n, both widths.
3. **T1.3 Phone camera:** CameraX + zxing-cpp, the decoder, engine and `CameraSheet` copied and
   trimmed, permission handling, tests (Robolectric, instrumented decoder).
4. **T1.4 Phone setup:** Scan QR / code / key on the setup card, enroll call, "Connect again",
   strings; AVD check at the phone's size.
5. **T1.5 Acceptance:** scan on the real phone (maintainer's OK to install); docs closed out
   (SYSTEM_REFERENCE, UX, OPERATIONS for `PUBLIC_ADDRESS`).

Versions: backend 0.3.0, console 0.3.0, app 0.3.0 (versionCode 3): a new feature in each.
