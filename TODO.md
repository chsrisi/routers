# TODO

Everything not fully done. Remove an item once it is done and accepted.

## 1. Before the PoC is used for real

- [ ] Build the APK (CI artifact `routers-debug-apk`, or locally) and check it on the operations phone: auto start at 08:00, the 15-minute watchdog, survival after a reboot, a full day of battery
- [ ] Deploy: `cp .env.example .env` (real passwords, a long SECRET_KEY), `docker compose up -d --build`, reachable from the phone (LAN address or the tunnel)
- [ ] In the console: add the phone (Devices), the places with their real positions: depot warehouse (watched, max dwell), operations, the far warehouse (watched), fuel stations / usual rest stops; the daily route
- [ ] Tell the driver what is tracked, when and why (spec §7) before the first day

## 2. Pinned questions (spec §9, working defaults in use)

| # | Question | Working default |
| --- | --- | --- |
| Q1 | Where does the route come from? | Made by hand in the console |
| Q2 | Address → coordinates | Pins placed by hand |
| Q3 | Routing engine for detours | None yet (no detour detector) |
| Q5 | Company phone as a managed device (kiosk, no mock apps, location locked on) | Not managed; tampering is detected, not prevented |
| Q6 | Thresholds | Spec §4 values (`backend/src/services/detect.py` `Thresholds`) |
| Q7 | Alerts to the maintainer's phone | Console + desktop notifications only |
| Q8 | Link to order-checker (route tab) | None yet |
| Q9 | Proof-of-delivery photo per checkpoint | Backend accepts `proof` photos; no button in the app yet |
| Q10 | Retention | Nothing is deleted yet |
| Q12 | Hosting | compose project of its own, port 8090 |

## 3. Backlog

- Detour detector (Q3), recurring unexplained places report (spec §4.2), daily/weekly reports
- Thresholds editable in the console
- Retention job (spec §7) and a viewed-by audit log
- Release signing key for the APK; OTA updates like order-checker
- Console: per-shift export, phone layout review (UX checklist)
