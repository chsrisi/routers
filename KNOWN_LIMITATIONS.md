# Known limitations

1. **Proof of concept (v0.1.0).** Built in a day; expect rough edges. See `TODO.md`.
2. **Never read, grep or print active `.env` files**; only `*.env.example`.
3. **Detection is recomputed per shift** on every ingest and once a minute for open shifts
   (`services/processing.process_shift`). Fine for one van (a few thousand points a day); a
   bigger fleet needs incremental processing.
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
7. **The simulator's data arrives all at once**, so its shift also shows a long "offline" info
   flag. Real phones upload every 20 s.
8. **One admin account** from the environment (ADMIN_USERNAME / ADMIN_PASSWORD).
9. **HTTP allowed** from the app to any host (PoC network security config); restrict once the
   server address is fixed.
