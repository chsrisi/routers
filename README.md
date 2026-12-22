# Routers

Internal tool: GPS tracking and telemetry of the company van during operations, to check route
efficiency and to catch detours and unexplained stops. Sister project of order-checker (same
stack, working agreement and code architecture). Tracking runs **only on the operations phone
and only during a shift**; the phone shows a permanent notification while it tracks.

## Repository

```text
backend/            FastAPI, SQLAlchemy, Alembic, PostgreSQL + PostGIS; compose files, Docker
frontend/console/   Vue 3 + Naive UI + Pinia + Leaflet (OSM tiles) console
frontend/web/       the console image: nginx serving the console and proxying /api
frontend/android/   Kotlin + Compose phone app, platform LocationManager
docs/               spec, system reference, code rules and the guides (docs/PROJECT.md)
```

## Run it

```bash
cd backend
cp .env.example .env        # set passwords, SECRET_KEY, OPS_TZ / OPS_START / OPS_END
mkdir -p .secrets && chmod 700 .secrets
openssl rand -base64 32 > .secrets/postgres_password
openssl rand -base64 32 > .secrets/app_password   # and put it in DATABASE_URL
docker compose up -d --build
# console: http://<server>:8090  (log in with ADMIN_USERNAME / ADMIN_PASSWORD)
```

Keep `APP_ENV=development` (set in `.env.example`) for local work. If `APP_ENV` is unset,
**production rules** apply and startup refuses placeholder passwords and keys. Production uses
`docker compose -f compose.yaml -f compose.prod.yaml` with the secrets as files in
`backend/.secrets/` (the comments in `compose.prod.yaml`).

1. **Devices → Add a phone**: copy the key (shown once).
2. **Places**: click the map for the depot warehouse, operations, the far warehouse, usual
   fuel/rest stops. Mark the suspected warehouses **watched** and give them a max dwell.
3. **Routes**: the daily checkpoints, in order. Give the route to the shift on its page.
4. **Phone**: install the APK (CI artifact `routers-debug-apk`), enter the server address
   (`http://<server>:8090`; debug builds prefill the emulator's address, replace it) and the key,
   then fix every red item on the setup card (location "Allow all the time", notifications, exact
   alarms, no battery optimisation). From then on the shift starts by itself at 08:00.

Demo data without a phone, against a local backend only (`cd backend` first):

- `uv run python -m scripts.seed_dev --base http://127.0.0.1:8000 --password <admin password>`:
  a past shift with flags, sent at once.
- `uv run python -m scripts.simulate_delivery --base http://127.0.0.1:8000 --password <admin password>`:
  a delivery run in real time for the live map (random drop-offs; `--help` for the options).

## Development checks

```bash
cd backend && uv run ruff check src tests alembic scripts && uv run ty check && uv run pytest   # TEST_DATABASE_URL for PostGIS
cd frontend/console && npm ci && npm run lint && npm run check:api && npm run typecheck && npm test && npm run build
cd frontend/android && ./gradlew lintDebug testDebugUnitTest assembleDebug
```

Start with the [documentation index](docs/PROJECT.md): [spec](docs/ROUTERS_SPEC.md),
[system reference](docs/SYSTEM_REFERENCE.md) (§7: every check), [code rules](docs/CODE_RULES.md),
[known limitations](KNOWN_LIMITATIONS.md), and what is still open: [TODO.md](TODO.md).
