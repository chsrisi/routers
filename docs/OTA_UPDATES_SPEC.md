# Over-the-air app updates: spec

Checked against routers `501856f` (branch `release/v0.2.0`) and order-checker `afbe94b` (its
`dev` after #104). Status: **decided** (`ROUTERS_DELTA.md` round 6, O1–O7); built in plan step 4, with P-9 for the
LAN-only updates.

## 1. Goal

The company phone's app is updated from routers' own server, as order-checker's operator app is:
the server publishes an APK, the app finds it, downloads it, checks it and asks Android to install
it. No Play Store, no cable. Old APKs keep working: the phone API only grows.

## 2. Order-checker's design (verified in its code)

- **Server:** `scripts/publish_client_release.py` copies a signed APK to
  `<CLIENT_RELEASES_DIR>/orderchecker-<versionCode>.apk` and then rewrites `latest.json`
  atomically (`version_code`, `version_name`, `sha256`, `size_bytes`,
  `min_supported_version_code`, `notes`, `published_at`). The versionCode must rise; a dry run
  without `--confirm`. `services/client_releases.py` re-reads `latest.json` only when its mtime
  changes. `GET /v2/client/latest` (404 while nothing is published) and
  `GET /v2/client/apk/{version_code}` (FileResponse), **without a user login** so a release with
  broken login can still be replaced; an optional device token.
- **App (`updater/`, about 580 lines):** `UpdateChecker` (OkHttp; every server address, the
  Access headers), `UpdatePolicy` (up to date / optional / required below
  `min_supported_version_code`), `ApkVerifier` (SHA-256, package name, **same signing
  certificate**, newer versionCode, before Android is asked), `UpdateManager` (state machine:
  checking → available → downloading → installing / failed; "Later" hides an optional release
  until a newer one), `AndroidUpdater` (PackageInstaller session; the user confirms), a
  check every 15 minutes in `UpdateWorker` (WorkManager), `UpdateViews` (banner; blocking screen
  for a required update). Permission `REQUEST_INSTALL_PACKAGES`.
- **Gate:** order-checker also answers 426 to an app below the minimum on every call
  (`X-Client-Version`).

## 3. What routers has today

- App: OkHttp 5.5.1, WorkManager 2.12.0, kotlinx.serialization (no new dependency needed);
  `BootReceiver` already handles `MY_PACKAGE_REPLACED`; `build.gradle.kts` has a release
  signing config read from `keystore.properties` or `RT_*` variables, but **no release key
  exists** (TODO backlog). `updater/Updater.kt` and `scripts/publish_client_release.py` are
  scaffolds.
- Server: no release routes, no releases directory or volume.
- The phone tracks inside a shift through a foreground service. Installing an update kills the
  app's process, so the service stops until the app starts again.

## 4. Proposal

Copy order-checker's design, with routers' names and two routers rules (shifts, the key):

- `GET /api/device/app/latest` → `{version_code, version_name, apk_url, sha256, size_bytes,
  min_supported_version_code, notes, published_at}`, 404 while nothing is published.
  `GET /api/device/app/apk/{version_code}` → the APK. Both additive to `device_v1.json`.
- `scripts/publish_client_release.py` as order-checker's (`routers-<versionCode>.apk`),
  `APP_RELEASES_DIR` (default `data/releases/app`), a `routers_releases` volume on the server.
- App: `updater/` copied, its UI as a card on the main screen and a blocking screen for a
  required update, an hourly check (WorkManager), strings in English and Indonesian.
- **Shift rule:** an optional update is offered only while no shift is open. A required update
  is offered during a shift too; after the install, `MY_PACKAGE_REPLACED` restarts tracking when
  a shift was open (the gap shows as an `app_not_running` flag, as for any restart).

## 5. Questions (each with a recommendation)

| # | Question | Recommendation |
|---|---|---|
| O1 | **Release signing key.** Android installs an update only when it is signed with the same key as the installed app. Debug builds are signed with each machine's own debug key. | Generate routers' release key **now**, before the v0.2.0 app goes on the phone, as order-checker did (its V2_SPEC §12.2–12.3: one permanent key, backed up off the machine; the fingerprint in RELEASE.md §5). The maintainer generates and keeps it; I give the commands. CI signing (`RT_*` secrets) can follow. |
| O2 | The app on the itel today | If it is a debug build, it must be uninstalled once (its setup and any unsent points are lost) and the release-signed 0.2.0 installed by cable; every later version arrives over the air. Do it outside a shift, with nothing waiting to upload. |
| O3 | Auth on the update routes | No device key required (as order-checker: a broken key or a disabled device must still be able to update). Through the tunnel they sit under `/api/device`, so Cloudflare Access's service token gates them; on the LAN they are open, which is acceptable (the APK isn't secret, `latest.json` holds nothing private). The app sends its device key when it has one, for the download log only. |
| O4 | A 426 gate for apps below the minimum (order-checker's `X-Client-Version`) | Not now: today's 0.2.0 APK sends no version header, and the minimum is enforced in the app (blocking screen) for every APK that has the updater. Revisit if an old APK must ever be locked out. |
| O5 | Updates during a shift | The shift rule in §4: optional updates wait for the end of the shift; required ones may interrupt it and tracking restarts by itself. |
| O6 | Check interval and "Later" | Hourly check (WorkManager), plus one at app start and a "Check for updates" button in the app's menu; "Later" hides that release until a newer one, as order-checker. |
| O7 | Which version carries it | v0.2.0 itself (nothing is released yet): the release waits for this step, as you asked, and the first phone install is already release-signed with the updater in it. |

## 6. Plan sketch (after the answers)

- **T4.1 Server:** releases service, the two routes, the publish script, the volume and
  setting; tests (publish validation, mtime cache, 404, download, contract grows by two routes).
- **T4.2 App:** `updater/` from order-checker, the shift rule, the card and blocking screen,
  the worker, `REQUEST_INSTALL_PACKAGES`; unit tests (policy, verifier, manager), Robolectric for
  the views; checked on the AVD at the itel's size, including an install from a mock server.
- **T4.3 Release key and docs:** RELEASE.md §5 with the fingerprint, OPERATIONS "Publishing an
  app release", DEPLOY_RUNBOOK v0.2.0 (the one cable install), KNOWN_LIMITATIONS.
