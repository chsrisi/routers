# Implementation plan

> Scaffold (v0.2.0), as order-checker's `docs/IMPLEMENTATION_PLAN.md`: only open tasks live here.
> Next step 2, next default P-4 (CLAUDE.md "Planning flow").

## 1. How this plan works

### 1.1 Working agreement

### 1.2 Planning new work

### 1.3 The tracker

### 1.4 When a task is done

### 1.5 Finding an archived task

## 2. Active tracker

| Task | What | State |
| --- | --- | --- |
| T1.1 | Route model ready for order-checker; routing interface (straight line); leg plan in route answers and a preview route | built, waits for the maintainer's review |
| T1.2 | Console route editor: drag stops, legs and ETAs, assign to today's shift, both widths, i18n | built, waits for the maintainer's review (mock) |
| T1.3 | Google Routes API provider within the free cap | open (needs a key and the maintainer's go) |
| T1.4 | Fetch today's route from order-checker | blocked: order-checker's route endpoint (MAP_DISPLAY_SPEC §5) and chsrisi/order-checker#100 |

## 3. Open tasks

### Step 1: simple route editor and planner (fallback until order-checker builds routes)

Refs: `ROUTERS_DELTA.md` round 1 (focus; Q1, Q3, Q8), `MAP_DISPLAY_SPEC.md` §4–§6.

Planning defaults (the maintainer can veto):

- **P-1** Straight-line legs at **25 km/h** in town, plus **2 minutes** at each stop, as the
  estimate until a routing provider answers.
- **P-2** Routes from order-checker (`source: oc`) are read-only in routers' editor (409
  `route_read_only`); routers never edits a route it doesn't own.
- **P-3** "Use today" on a route gives it to every open shift (one van today); a phone with no open
  shift is skipped and the page says so.

#### T1.1 Route model and routing interface (backend)

- **Goal:** routes ready to be fed by order-checker; every route answer says how long it is.
- **Change:** migration `0002` (additive): `routes.source` (`local` default, `oc`),
  `routes.external_id`, `route_stops.external_id`. `domain/routing.py`: `Leg`, `RoutePlan`,
  the straight-line planner (P-1). `services/routing_service.py`: picks the provider (straight
  line today), the single place a provider is chosen. Route answers gain `plan`
  (`provider`, `legs[{distance_m, duration_s}]`, `distance_m`, `duration_s`).
  `POST /api/admin/routes/plan` (preview while editing, nothing stored). P-2 on PUT and DELETE.
- **Tests:** planner unit tests; integration: migration, plan in answers, preview, read-only
  route; route guards and OpenAPI exports regenerated (admin only; the device contract
  unchanged).
- **Docs:** SYSTEM_REFERENCE §2 and the console section, API error code `route_read_only`.
- **Accept:** the checks of SYSTEM_REFERENCE §7 incl. the migration gate.

#### T1.2 Console route editor

- **Goal:** a route in a few clicks, with its length and drive time, given to today's shift.
- **Change:** Routes page: drag a stop's pin to move it, the list with ↑/↓, name and radius,
  "Add a known place", per-leg distance and time and the total (from the preview, marked
  "estimate"), "Use today" (P-3), a badge for routes from order-checker (read-only). Texts in
  `i18n/` (en, id). Below 768 px: the map on top, the editor and the list as cards under it.
- **Tests:** vitest for the formatting of distances and durations and for the editor's stop list
  operations (`lib/routeEdit.ts`).
- **Docs:** SYSTEM_REFERENCE console section, UX §3.5.
- **Accept:** checked at both widths on the mock; the maintainer's review.

#### T1.3 Google Routes API provider (open)

- Behind `routing_service`: Compute Routes Essentials when `GOOGLE_MAPS_API_KEY` (a file secret) is
  set, a monthly call counter stopping at 9,000, a 5 s timeout, the straight line on any failure.
  Needs a key, `httpx` as a runtime dependency, and the maintainer's go.

#### T1.4 Routes from order-checker (blocked)

- Fetch today's route (MAP_DISPLAY_SPEC §5) in the morning and on demand; store it with
  `source: oc`; keep the last copy when order-checker is down. Waits for order-checker's endpoint
  and the login decision (chsrisi/order-checker#100).

## 4. Archives
