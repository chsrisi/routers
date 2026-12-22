# Known limitations

## Agent guidelines for known limitations

1. **Consult before debugging**: when debugging or completing tasks, read this file first to see
   whether the issue or pattern is already known and has a countermeasure.
2. **Update it**: when you find a new issue or fix one the maintainer raised, record the
   problem, the countermeasure and a short reference to the code here.
3. **Don't fix a blocker unless asked**: if a known limitation blocks a task, report it with a
   reference to the affected code instead of fixing the limitation itself.

## Active limitations and countermeasures

1. **Proof of concept (v0.1.0, restructured in v0.2.0).** Built in a day; expect rough edges.
   See `TODO.md`.
2. **Never read, grep or print active `.env` files**; only `*.env.example`. The same goes for
   `backend/.secrets/`. Tests and the migration gate set `SECRETS_DIR` to an empty place so local
   secret files never steer them (`backend/src/config.py`, `tests/conftest.py`).
3. **Detection is recomputed per shift** on every ingest and once a minute for open shifts
   (`services/processing.process_shift`). Fine for one van (a few thousand points a day); a
   bigger fleet needs incremental processing (CODE_RULES §3 R3).
4. **Android background limits.** The tracker is a `location` foreground service started by
   exact alarms (08:00, 21:00, a 15-minute watchdog) and at boot. It relies on "Allow all the
   time" location and on battery optimisation being off for the app (the setup card checks
   both). Some OEM skins kill services anyway: check a full day on the real phone. Not yet
   verified on a device.
5. **Tampering is detected, not prevented.** Without device management (Q5) the driver can
   switch GPS off, force-stop the app or install a mock-location app; each shows up as a flag
   (gps_off, app_not_running, mock_location), not as a block.
6. **The live "no contact" state is not a flag.** When the phone goes silent the console shows
   it as stale and adds a feed entry; the flag comes once data arrives (offline if it was
   buffered, app_not_running / phone_off if the heartbeats have a gap).
7. **The seed script's data arrives all at once** (`scripts.seed_dev`), so its shift also shows a
   long "offline" info flag. Real phones upload every 20 s.
8. **One local admin account** from the environment (ADMIN_USERNAME / ADMIN_PASSWORD), next to
   order-checker users through the login handoff (plan T2.4). Changing ADMIN_PASSWORD doesn't
   end live sessions: use "Log out everywhere" afterwards (docs/OPERATIONS.md). Records that
   keep a username (`created_by` of an enrollment code) don't say whether it was the local
   admin or an order-checker user of the same name. The order-checker recheck runs in the
   scheduler, so with `RUN_SCHEDULER=false` an order-checker logout ends the routers session
   only at its next refresh (within 15 min).
9. **HTTP allowed** from the app to any host (PoC network security config); restrict once the
   server address is fixed (Q12).
10. **The phone API (`/api/device/*`) only grows.** Old APKs stay in the field:
    `backend/tests/contracts/device_v1.json` may change only additively unless the maintainer
    agrees and an app release goes first. Error bodies gained a `code` in v0.2.0 (additive).
11. **API responses are untyped** (routes return `dict`), so the device contract and the
    console's generated types cover requests and paths, not response fields (CODE_RULES §3 R1).
12. **The Android components moved packages in v0.2.0** (`.tracker.TrackerService`,
    `.shift.AlarmReceiver`, `.shift.BootReceiver`). An installed 0.1.0 app's pending exact alarms
    name the old classes; after an update they reschedule when the app next starts (opening it
    once is enough). No phone had 0.1.0 in use.
13. **Rootless Podman on Fedora (development only)**: compose file secrets under `/tmp` or other
    unlabeled places are unreadable in containers (SELinux). Relabel throwaway secrets with
    `chcon -t container_file_t`, or use Docker. The server uses Docker. The Docker socket may
    also be missing locally; `podman system service` on a socket of your own works for
    `docker compose`.
14. **Most console texts are still inline English** (only the shell and navigation go through
    `i18n/`); the app's screens likewise. They move page by page (TODO.md backlog).
15. **The enrollment limiter lives in process memory** (10 tries a minute per IP): right for one
    server process; several workers would each count on their own (QR_ENROLLMENT_SPEC §4.2).
16. **App updates need the company Wi-Fi and the driver's tap** (plan step 4): the update routes
    are refused through the tunnel, and Android asks the driver to confirm every install (the
    phone isn't a managed device). An optional update waits for the end of a shift; a required
    one restarts the app and its tracking (the gap shows as `app_not_running`). An old APK is
    not refused by the server (no 426 gate, backlog O4).
17. **The server sees nginx's address, not the client's**, for every request through the console
    (LAN or tunnel). The tunnel reaches only the console, and the server trusts no
    `X-Forwarded-For`. So login records and the enrollment limiter (#15) count every
    console-borne client as one address; a phone on `SERVER_PORT` is seen as itself. Trusting
    nginx's forwarded header would need a fixed console address on the default network.
18. **Every port faces the LAN** (`0.0.0.0`, production too): console `WEB_PORT` 8090, server
    `SERVER_PORT` 8091, PostgreSQL `DB_PORT` 5433. PostgreSQL is protected only by its long
    random passwords in `backend/.secrets/`; the server's direct port skips nginx (its
    app-update refusal only concerns the tunnel, which can't reach the server).
