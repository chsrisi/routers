# Map display spec: order-checker's route builder (starter)

> A starter for order-checker, written in routers. Checked against routers `ec154d0` and
> order-checker `ca9c78c` (`ref/`). Decisions: `ROUTERS_DELTA.md` round 1 (2026-12-20): Q1, Q3,
> Q4, Q8. **Order-checker owns this design.** It copies what it wants into its own planning flow
> (review → delta → plan), and its answers win there. Routers' own work is only §6 (consuming
> the route).

## 1. Purpose and boundary

Order-checker's **"routes" tab** is the real route builder: it turns a day's deliveries into an
ordered route on a map. Routers **fetches** that route and tracks the van against it.

| Owner | Does |
| --- | --- |
| Order-checker | Orders, which orders go out today, the stops and their order, the pins, the route per day and van. Later possibly tied to its CRM (customers' saved locations). |
| Routers | Tracking during a shift, detection, flags, and a **fallback** route editor for while order-checker has none. |
| Not here | An order-checker "tracker" tab showing routers' live tracking: **parked** (delta round 1, Q8). |

## 2. What order-checker has today (verified)

- Console: Vue 3 + Naive UI (`frontend/admin-web`); **no map library**.
- Recipients: `marketplace.recipients` holds **`name` and `city` only**: no street address, no
  coordinates. A route therefore needs its positions from somewhere else: placed by hand on the
  map, then remembered per customer (Q2; geocoding Indonesian addresses is poor anyway).
- No route model and no route endpoint.

## 3. The map

**Library and tiles (Q4, decided):** Leaflet with OpenStreetMap tiles, as routers'
`frontend/console/src/components/MapView.vue`. No key, no per-view cost; a Google basemap would
bill every console view. Attribution "© OpenStreetMap contributors" stays visible. The public
`tile.openstreetmap.org` server is fine for a few internal users under its usage policy
(identify the app, no bulk downloading); switch to a hosted tile provider if use grows.

**What the route builder shows**

| Element | Look (routers' look, so both consoles read the same) |
| --- | --- |
| Start and end (depot, operations) | Fixed places, the same colour as routers' places; not draggable here |
| Stops | Numbered pins in route order (`1`, `2`, …), a circle for the arrival radius (default 80 m) |
| A stop without a position | Listed beside the map with "No pin yet"; the route can't be sent until every stop has one |
| Planned legs | A line from stop to stop: the road geometry when the routing provider gives one, a dashed straight line when it's an estimate |
| Per leg and in total | Distance and drive time, marked "estimate (straight line)" when it is one |
| The selected stop | Highlighted on the map and in the list, both ways |

**Editing**

- Add the day's deliveries from the order list (one stop per address; several orders to one
  customer make one stop).
- Click the map to place a stop's pin; drag to correct it. A corrected pin is remembered for that
  customer, so the next route starts from it (Q2).
- Reorder by dragging in the list, or "Suggest order" (§4; optional, may be a paid SKU).
- Radius per stop (20–500 m).
- Both widths, as every order-checker console page: below 768 px the map on top (at least 50 % of
  the height) and the stop list as cards under it; no squeezed table.

## 4. Routing: leg distances, times, suggested order (Q3 note)

Checked on Google's pricing pages on 2026-12-20; re-check before enabling.

- **The Directions API is now the Routes API.** *Compute Routes Essentials*: **10,000 free calls
  a month** (per SKU; the free caps don't pool), then **$5.00 per 1,000** up to 100,000; 3,000
  queries a minute.
- Waypoint-order optimisation is a **Pro** SKU with a smaller free cap. The separate Route
  Optimization API is priced higher still; not needed for one van.
- The Maps JavaScript map would be another SKU; not used (§3).

**Pattern (the same in both projects):** one routing interface on the **server**, never a key in
the browser.

1. **Google Routes API** when a key is set (a file secret), behind a **monthly call counter** that
   stops below the free cap (default 9,000), and a cache keyed by the leg's two positions.
2. **Fallback** on no key, an error, a timeout (5 s) or the cap reached: **straight-line legs**
   at an assumed average speed (25 km/h in town); **self-hosted OSRM** later if straight lines
   prove too rough (a new service).
3. Every answer names its provider (`google`, `straight`), so the map can say "estimate".

One route of 10–20 stops is one Compute Routes call with intermediate waypoints, or one call per
leg. A few edits a day stay far below the free cap either way.

## 5. The route contract routers fetches (proposed; order-checker owns it)

```http
GET /internal/routes?date=2026-12-21     (service key, read-only; path as proposed in UNIFIED_LOGIN_SPEC §9)
```

```json
[
  {
    "id": "r_2026-12-21_1",
    "date": "2026-12-21",
    "name": "Van 1, 21 Dec",
    "vehicle": "van-1",
    "updated_at": "2026-12-21T06:40:00+07:00",
    "stops": [
      {
        "id": "s_4411",
        "seq": 1,
        "name": "Toko Sari, Kebayoran",
        "lat": -6.24,
        "lng": 106.79,
        "radius_m": 80,
        "order_refs": ["240612ABCDEF"],
        "note": "back door"
      }
    ]
  }
]
```

- Ids are stable strings; `seq` is the order to drive; positions are WGS84 decimal degrees.
- `updated_at` lets routers fetch again only when something changed. A webhook to routers is a
  later option.
- **Only what tracking needs:** no customer phone numbers, no order contents. `order_refs` are
  references, and routers shows them, never resolves them.
- Auth: a service account of routers' in order-checker (the unified-login issue on
  order-checker covers how).

## 6. Routers' side (routers' plan, for reference)

- Routes gain `source` (`local` | `oc`) and `external_id`; stops gain `external_id` (routers plan
  step 1).
- A later routers task fetches today's route from §5 in the morning and on demand, stores it with
  `source: oc` (read-only in routers' editor), and gives it to the shift. If order-checker is
  unreachable, the last copy stays in use.
- Routers' fallback editor (Routes page) uses the same stop fields, so a route made there and one
  from order-checker look and behave the same in tracking.

## 7. Questions for order-checker (each with a recommendation)

| # | Question | Recommendation |
| --- | --- | --- |
| M1 | Where does a stop's position come from? | Placed or corrected on the map once, remembered per customer (a small table in order-checker). Geocoding later, as a suggestion only. |
| M2 | One route per van per day, or several per day? | One per van per day to start; `id` allows more. |
| M3 | Suggested stop order: build it, or order by hand? | By hand first; "Suggest order" only if the Pro SKU's free cap covers it. |
| M4 | Push or pull to routers? | Pull (§5) with `updated_at`; a webhook later. |
| M5 | Which map library? | Leaflet + OSM tiles, as routers (one look, no key, Q4). |
