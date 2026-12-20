# Code rules

> Rules for new and changed code in the backend, the console and the phone app, taken from
> order-checker's `docs/CODE_RULES.md` (checked against order-checker `ca9c78c`) and applied to
> routers in v0.2.0. [ARCHITECTURE.md](ARCHITECTURE.md) will describe the system; this file says
> how code is placed and written in it. When they disagree, fix the one that is wrong in the same
> change.

## 1. Backend: routers, services, queries, managers

```text
routers/            HTTP and WebSocket: validation, auth dependencies, status codes
  → services/       workflows: rules, error translation, live updates, payloads
    → services/queries/   SQL: one short transaction per function, plain dicts out
    → services/managers/  process state: the consoles' sockets (keys, caches later)
      → models/, domain/ (§1.1), config, timezone
```

| Layer | Does | Does not |
| --- | --- | --- |
| `routers/` | Declare the route, check the guard (`AdminUser`, `CurrentDevice` from `dependencies.py`), call **one** service function. A plain read may call `services.queries.*` directly. | Open a session, import `sqlalchemy`, hold rules, loop over business data. |
| `services/` | Business rules and workflows, `DomainException` with a code, WebSocket messages after the commit (`conn_mgr.send`), response payloads (`payloads.py`). | Import from `routers/`, open sessions (ask a query), raise FastAPI's `HTTPException`. |
| `services/queries/` | One transaction per function (`with get_db(db)`), optional `db` argument to join a caller's transaction, rows turned into dicts (`models.row`) before the session closes, `LookupError` for the service to translate. | Import a service, a manager or a router; broadcast. |
| `services/managers/` | Long-lived per-process state (`conn_mgr`). | Hold business rules; run SQL. |

Rules that go with it:

- **Errors:** services raise `DomainException(status, detail, code)` with a stable `snake_case`
  code listed in [API.md](API.md) ("Error codes"); `exceptions.not_found("<what>")` is the 404.
  Routers and dependencies raise `CodedHTTPException` only for transport-level checks (auth, a
  malformed request). `detail` keeps its old text: old APKs read only the status and `detail`.
- **Sync and async** (`tests/test_event_loop.py`): a route that only does blocking work is a
  plain `def` (FastAPI's threadpool). Use `async def` only when it awaits something (a
  broadcast), and then every blocking call goes through `asyncio.to_thread`.
- **One implementation per answer:** a payload built in two places (WebSocket and REST) comes
  from one builder in `services/payloads.py` (example: `today_payload` answers `/today`, shift
  start and shift end).
- **Reuse a query before writing one:** extend the existing function (`list_flags(status,
  shift_id, limit)`) rather than adding a second query for the same rows.
- **The phone's API only grows** (`tests/test_device_contract.py`,
  `tests/contracts/device_v1.json`): a new field or route is fine; renaming, removing or
  tightening needs the maintainer's OK and an app release first.
- **Every route's guard is recorded** (`tests/test_route_roles.py`,
  `tests/contracts/route_roles.json`), and the OpenAPI exports in `backend/openapi/` match the
  app (`tests/test_openapi_exports.py`). Regenerate them only for a deliberate change.
- **Tests patch a name where it is looked up.** If `tracking_service` calls
  `shift_queries.open_shift`, patch it on the `shift_queries` module object it uses.

Enforced by `tests/test_layering.py`: queries import no service, manager or router; routers
import no `sqlalchemy` and no session; services open no session; managers run no SQL; `domain/`
stays pure; `models/` imports nothing above it. Its `ALLOWED` set lists the known exceptions,
each with its reason. It is empty; keep it so.

### 1.1 Models and pure modules

- **`models/`** is one package, imported as `src.models` (every name is re-exported):
  - `common.py`: value sets and limits (`FLAG_STATUSES`, `PHOTO_KINDS`, `MAX_PHOTO_BYTES`),
    shared by the tables and the schemas.
  - `orm.py`: the tables and `row()`. A change here comes with an Alembic migration.
  - `api.py`: the request schemas. A change here regenerates `openapi/*.json`; anything the
    phone sends is the device contract (additive only).

  The import order is `common` ← `orm`, `api`: a table never imports a schema, and the other way
  round.
- **`domain/`** holds rules with no I/O (no session, HTTP or manager): `detect.py` (the
  detectors), `geo.py`, `shifts.py` (which shift an item belongs to, readings from photos). Any
  layer may import them; they import nothing above `config` and `timezone`. Detector changes get
  a test in `tests/test_detect.py`.

## 2. Frontends: shared implementations

### 2.1 Console (`frontend/console`)

```text
views/          one per page: layout, which components, route query
components/     shared building blocks; components/<area>/ for one area's parts
lib/            logic without Vue (pure functions, tested in *.test.ts) and composables (use*)
stores/         Pinia: server state and its live updates (session, live)
api/            the typed client: http.ts, ws.ts, index.ts (api()); schema.d.ts is generated
i18n/           every visible text, en.ts and id.ts with the same keys
router/, nav.ts one navigation definition for the bar, the phone menu and the routes
```

- **One component per UI concept, used everywhere it appears.** Before adding markup, look for
  an existing component:

  | Concept | Component |
  | --- | --- |
  | The frame: top bar, phone menu, account menu (theme, size, language) | `AppShell.vue` |
  | A list page with a frozen head and foot | `FrozenPage.vue` |
  | A tray (one shift, flag or place opened from a list) | `TrayPanel.vue` |
  | A Leaflet map with OSM tiles | `MapView.vue` (layers from `lib/mapLayers.ts`) |
  | A flag with its review buttons | `FlagList.vue` |

- **Server calls** go through `api().get/post/put/patch/delete` (`api/index.ts`); errors are
  shown with `lib/errors.ts` `errorText`. Every call goes to `/api/...`
  (`backend/tests/test_nginx_proxy.py`).
- **Both widths:** every screen works at desktop width and below 768 px (cards and stacked
  controls, not a squeezed table), checked at both before it is done (`docs/UX.md` §1.3).

### 2.2 Phone app (`frontend/android`)

- Packages as in order-checker: `core/` (store, schedule), `settings/` (prefs), `net/` (API),
  `shift/` (shift control, alarms, boot), `tracker/` (foreground service, telemetry, sampler,
  stop watcher), `photos/`, `ui/` (screens, `AppStyle.kt`), `updater/` (OTA, not built yet).
  `MainActivity` and `RoutersApp` stay at the root; the manifest names components by package
  (`ManifestTest`).
- Logic without Android (`Schedule`, `Sampler`, `StopWatcher`, `Geo`) is plain Kotlin with JVM
  unit tests beside its package.
- **Approved dependencies only** (`gradle/libs.versions.toml`): no Firebase or Play services.

### 2.3 Across the two frontends

Kotlin and Vue can't share code, so they share three things instead:

1. **The server's answer.** Compute it once on the server and send the field (flags, the shift
   summary, stops) rather than re-deriving it in both apps.
2. **The UX rules in `docs/UX.md`.**
3. **The names.** The same thing has the same name in both apps, the API and the docs (shift,
   flag, place, watched place, checkpoint, route).

### 2.4 Visual style: sizes, type, colour and text

The same role looks the same on every page. A screen picks a **role**; the size or colour
comes from the role's token.

**Console** (sizes: `lib/tokens.ts`; colours and shared classes: `App.vue`):

| Role | Token or class |
| --- | --- |
| Body text | Naive's default (`--rt-font`) |
| Secondary line | `font-size: var(--rt-font-note)` |
| Caption | `var(--rt-font-small)` |
| Heading inside a page / a card or tray | `class="rt-h3"` / `class="rt-h4"` |
| Any other length | `calc(Npx * var(--rt-scale, 1))` or a token; hairlines and breakpoints stay px |
| Borders and fills | `var(--rt-line)`, `--rt-line-soft`, `--rt-line-strong`, `--rt-fill` |
| Brand colour | Red (maintainer, 2026-12-20): `BRAND` in `lib/tokens.ts`, per theme; Naive's primary colours and `var(--rt-primary)` follow it |
| Status colours | `--rt-success`, `--rt-warning`, `--rt-error` (Naive's, follow the theme) |
| Loading and empty list | `class="rt-loading"` on `NSpin`, `class="rt-empty"` on `NEmpty` |
| Monospace (keys, ids) | `class="rt-mono"` |

The map's own markers (`style.css`: `.rt-num`, `.rt-van`) keep their literal colours: they sit
on the map tiles, not on the theme.

**Phone app** (`ui/AppStyle.kt`): colours and the `Section` card live there; screens take
them instead of their own values.

**Text** (both apps): every string belongs in the language files (console `i18n/en.ts` and
`id.ts`; app `values/strings.xml`). No web font: the system font stack (maintainer, 2026-12-20: no Lora). Today most views and screens still carry English inline;
they move page by page (TODO.md backlog). Sentence case for buttons and titles; `…` for an
ellipsis; `·` between parts of a line; `✕` for a close button; "Close" stays English.

## 3. Recommended architecture changes (not done)

| # | Change | Why |
| --- | --- | --- |
| R1 | Response models for the API (today routes return `dict`). | The device contract then guards responses too, and the console's generated types become exact. |
| R2 | Move the console's inline texts and the app's strings into the language files. | Indonesian for the drivers and staff (§2.4). |
| R3 | Incremental shift processing instead of recomputing the whole shift. | Needed beyond one van (KNOWN_LIMITATIONS #3). |
