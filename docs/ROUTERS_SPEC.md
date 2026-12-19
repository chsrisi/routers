# Routers: spec (draft 1, brainstorm)

> Status: draft 1 (2026-12-19), stack checked against order-checker `5097241` (v2.0.0).
> **The proof of concept (v0.1.0) was built from it on 2026-12-19 with the working defaults**:
> see "PoC round" below for what was built and what changed. The §9 questions stay open and are
> pinned in `TODO.md`. Precedence: PoC round > draft.

## PoC round (2026-12-19)

Maintainer: a proof of concept by tomorrow, iterate after; questions pinned, working defaults
used; new dependencies accepted, PostGIS included.

| Topic | Decision for the PoC |
| --- | --- |
| Auto start | The phone opens the shift itself at **08:00** (OPS_START), no route needed. Once a day; not again that day after a manual end; a phone that was off at 08:00 starts when it comes back inside the window. Ends at OPS_END (21:00), on the phone and on the server |
| Context | Depot is in the warehouse (~15 min from operations): suspected theft there. A second warehouse ~2 h away: suspected too. Both become **watched places** (every visit logged and alerted, a max dwell warns) |
| Telemetry | Points (GPS, network fallback), a heartbeat every minute, phone events (boot, shutdown, GPS on/off, mock location, service start/stop/restart) |
| Flags | Heartbeat gaps (app not running / phone off), GPS off, permission lost, mock location, tracking stopped, offline (info), no fix (info), low battery (info), unexplained stops, watched visits, missing photos, odometer vs GPS, checkpoints missed / out of order / confirmed away |
| Photos | Start/end odometer (with km) and fuel (E–F) photos from the app; missing ones are flagged |
| Route | Simple: a route is an ordered list of checkpoints, given to a shift in the console; the phone shows it with "Open in Maps" and "Arrived" |
| Detours | Not in the PoC (needs Q3's routing engine); unexplained stops and watched places cover the theft case first |
| Q4 map | Leaflet + OSM tiles |
| Q11 | PostGIS: `geom` columns with GiST indexes on points and places; the detectors still run in Python |
| Q5, Q7, Q8 | Not decided: no device management, alerts in the console (and desktop notifications), no order-checker link yet |


## 1. Goal and boundaries

- **General goal:** route efficiency. Compare the planned route with the actual one: km, time,
  stops, order of stops.
- **Target:** catch **detours** and **long or unexplained stops**, which are the warning signs
  of **package theft**.
- **Boundaries (agreed):** an internal tool. It tracks only the operations phone (a company
  phone) and only during a shift. The driver knows it's running, because the app shows a
  permanent notification while it tracks. A flag goes to a person for review; nothing is
  decided automatically.
- **Scale today:** 1 driver, 1 van, single-day routes, with the route assigned in advance. The
  model still allows N drivers, vehicles and phones at no extra cost.
- **Not in scope:** navigation (the driver keeps using Google Maps), reading which app is in
  the foreground, ignition, OBD or any extra hardware.

## 2. System map

```text
Routers Android app (Kotlin + Compose, company phone)
  foreground location service → local buffer (SQLite) → batched upload
  heartbeat + phone telemetry, checkpoint check-ins, stop reasons, photos
        |
        | HTTPS (batch ingest) + WS (live)
        v
Routers backend (FastAPI, same layering as order-checker: routers/ services/ queries/ managers/)
  PostgreSQL (+ PostGIS?) · Redis
  ingest → trip builder → detectors (stops, geofences, detour, gaps) → flags → WS fan-out
  optional: routing engine (OSRM, self-hosted) for expected legs
        |
        +--> Routers console (Vue 3 + Naive UI + Pinia): live map, replay, flags, reports
        +--> order-checker: "Route" tab / app in the Bakingholic Console (see Q8)
```

The repository and its tooling mirror order-checker: uv, Ruff, `ty`, pytest with PostgreSQL
integration tests, Alembic, compose files, the same release flow and versioning rules, and its
own CLAUDE.md.

## 3. Driver app (minimal by design)

1. **Log in** with the order-checker account model, or routers' own accounts (Q8).
2. **Start shift.** Pick the vehicle and take a photo of the **odometer** and the **fuel gauge**
   (optional, but asked every time). Type in the km, with the photo kept as evidence. The
   foreground service starts.
3. **Today's route.** The ordered checkpoints, each with an **Open in Google Maps** deep link.
   Arriving or leaving a checkpoint is detected by its geofence. The driver can also confirm a
   stop by hand, and can attach a proof-of-delivery photo (Q9).
4. **Stop reason prompt.** When the phone has been still for more than *T* minutes outside a
   checkpoint, the app shows a notification with quick reasons (traffic, fuel, meal or toilet,
   customer not available, vehicle problem, other plus text). An early explanation cuts false
   positives, and missing or repeated reasons become evidence.
5. **End shift.** Odometer and fuel photos again, and the service stops. If the driver forgets,
   the shift ends automatically at a set time (P-default 21:00), so tracking never runs
   outside work.

### 3.1 Location collection

- An Android foreground service of the `location` type, with a permanent notification. That
  notification doubles as the driver's notice.
- **Adaptive sampling:** while moving, one fix every 10 s or 25 m; while still, one every 60 s.
  This keeps the battery acceptable for a full day.
- Every point keeps `lat, lng, accuracy, speed, bearing, altitude, provider, device_time,
  elapsed_realtime, is_mock`.
- **Offline first.** Points go to a local SQLite buffer and upload in batches every 15–30 s.
  The buffer catches up after a dead zone, so a gap in network coverage is not a gap in the
  data.
- To verify in the plan: whether to use Google Play services' Fused Location Provider (a new
  runtime dependency, so it needs your OK) or the plain `LocationManager`. I'd also confirm the
  current Android foreground-service and background-location rules for the target Android
  version before planning.

### 3.2 Telemetry (no extra hardware)

A **heartbeat** every 60 s, sent even when there's no new fix: battery %, charging state, GPS
on or off, location permission state, airplane mode, network type and signal, app version,
device clock vs server clock, and uptime (to detect reboots). It also reports events: the
service stopped or started, GPS switched off, mock location detected, the phone rebooted.

The heartbeat is what makes a **gap explainable**:

| What the server sees | Classified as |
| --- | --- |
| Heartbeats arrive, no points, GPS off | GPS switched off (tamper flag) |
| Nothing arrives, then a buffered batch arrives later | No network (normal) |
| Nothing, then a boot event | Phone off or rebooted (flag) |
| Nothing at all until the shift ends | App killed or phone off (flag) |
| Points with `is_mock` | Fake location (high-severity flag) |

## 4. Detection

Every detector writes **flags** with a type, a severity, the time window, the evidence (points,
map snapshot, the driver's reason) and a status: `open → explained | confirmed | dismissed`.
The thresholds are P-defaults that can be tuned from the console.

1. **Stops (dwell).** The van stays within a 50 m radius at under 3 km/h for at least 3 minutes.
   Each stop is classified as one of:
   - at a checkpoint (expected)
   - at a **known place** (the depot, a fuel station, the usual rest stop): a list kept in the
     console
   - **unexplained:** anything else. It's flagged once it passes 10 minutes, with a live alert at
     15 minutes. The driver's reason lowers the severity but doesn't clear the flag.
2. **Recurring unexplained places.** Unexplained stops are clustered across days. The same
   non-checkpoint spot visited again and again is the strongest signal of package theft
   available without extra hardware, so it gets its own report.
3. **Detours.** For each leg (checkpoint to checkpoint), compare:
   - the actual distance with the expected distance (flag when the ratio is over 1.3 and the
     extra distance is over 1 km)
   - the actual time with the expected time
   - the furthest the van went from the expected path (the corridor), with a flag past 500 m
     for more than 3 minutes

   The expected distance, time and path come from a **routing engine** (Q3). Before one
   exists, the fallback compares the leg with the same leg on earlier days.
4. **Sequence.** Flag checkpoints that were skipped, visited out of the planned order, or
   confirmed by hand while the van was outside the geofence.
5. **Tamper and gaps.** The heartbeat table in §3.2, plus distance driven outside a shift (the
   odometer at the start of a shift minus the odometer at the end of the last one).
6. **Odometer vs GPS km** per shift (flag when they differ by more than 10%), and fuel use per
   km once enough shifts exist.

## 5. Console (live)

- **Live map:** the van's position, its trail, the planned route and checkpoints (done, next,
  pending), ETA, a heartbeat dot (fresh, stale, gap) and the phone's battery.
- **Alert feed** over WS: new flags, gaps, mock location. Also sent to your own phone (Q7).
- **Trip replay:** a timeline scrubber that shows stops as blocks and flags as markers, with the
  driver's reasons and photos inline.
- **Flag review:** explain, confirm or dismiss, with a note. Every decision is kept.
- **Reports** per day, week or month: planned vs actual km and time, stop time by class, flags
  by type, and recurring places.
- **Known places and checkpoints** editor: drag a pin and set its radius.
- Follows the order-checker UX rules: both widths, cards below 768 px, frozen headers.

## 6. Data model (sketch)

`drivers`, `vehicles`, `devices`, `routes` (template) → `route_stops`; `shifts` (driver,
vehicle, device, start/end, odo/fuel readings + photos) → `trips`/`legs`; `location_points`
(partitioned by day, PostGIS `geography(Point)`); `heartbeats`, `device_events`; `stops`
(detected dwell, class, reason); `checkpoint_visits` (arrive/depart/manual); `known_places`;
`flags` + `flag_reviews`; `photos`. One day of one van at the sampling above is about 3–5k
points, so the volume is small.

## 7. Privacy and retention (P-defaults)

- The backend refuses points outside an open shift.
- Raw points are kept 90 days. Stops, flags with their evidence, and reports are kept 1 year.
  A confirmed flag's evidence is kept until you delete it.
- Only admins can see the data, and the console logs who viewed which shift and when.
- A one-page notice for the driver: what is tracked, when, why, how long it's kept, and who
  sees it. If you're in Indonesia, this covers UU PDP's purpose and notice requirements.

## 8. Phases (proposal)

| Phase | Content | You can |
| --- | --- | --- |
| 1 | App: shift, foreground service, buffer, upload, heartbeat. Backend ingest. Console live map and replay | Watch the van live, replay a day |
| 2 | Routes and checkpoints, geofence visits, stop detection, reason prompt, flags, live alerts | Get alerted on unexplained stops |
| 3 | Routing engine, detour and sequence detectors, daily report, recurring places, odometer and fuel photos | Catch detours, see patterns |
| 4 | order-checker link: route tab, packages per stop, delivered vs location | Tie a missing package to a stop |

## 9. Questions (each with a recommendation)

| # | Question | Recommendation |
| --- | --- | --- |
| Q1 | How is the route assigned today (a paper list, WhatsApp, a Google Maps list, orders in order-checker)? | Build the stops from that day's orders in order-checker, editable in the console |
| Q2 | Addresses → coordinates: Indonesian addresses geocode badly | Geocode once and let an admin correct the pin. Learn the real spot from the first confirmed delivery |
| Q3 | Routing engine for the expected legs | Self-host OSRM with an OSM extract of the area: free, no per-call cost. The alternative is the Google Directions API, which needs a key and is paid. Either one is a new service, so it needs your OK |
| Q4 | Console map library and tiles | Leaflet or MapLibre with OSM tiles (a new dependency, so it needs your OK). Google Maps JS needs a key and is paid |
| Q5 | Can the company phone be set up as a managed (device-owner / kiosk) device? | Yes, if you can. It blocks mock-location apps, uninstalling, force-stop, and turning location off. It's the strongest anti-tamper step without hardware |
| Q6 | Are the thresholds in §4 right for your area's traffic? | Start with them and tune after 1–2 weeks of data, with flags only (no live alerts) in week 1 |
| Q7 | Where do live alerts go to you? | The console over WS first. Then push to your phone: Telegram or WhatsApp (needs an outside host), or a small notification in the routers app on your own phone |
| Q8 | How do routers and order-checker connect? (a) the order-checker console calls the routers API, (b) Routers becomes another *app* in the Bakingholic Console, (c) the route tab embeds the routers console | (b) or (a): routers owns tracking, order-checker owns orders. Routers reads the day's dispatch through a service account. One login? |
| Q9 | A proof-of-delivery photo at each checkpoint? | Yes. A photo with a GPS position and timestamp at the door is the best direct anti-theft evidence |
| Q10 | Are the retention periods in §7 OK? | As proposed |
| Q11 | PostGIS? | Yes. Distance, radius and corridor queries become simple SQL. It's an extension of the existing Postgres image, so it needs your OK |
| Q12 | Hosting | The same server as order-checker, as a separate compose project with its own database, behind the same nginx or tunnel |
