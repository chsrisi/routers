# Routers

Internal tool: GPS tracking and telemetry of the company van during operations, to check route
efficiency and to catch detours and unexplained stops. Sister project of order-checker (same
stack and working agreement). Tracking runs **only on the operations phone and only during a
shift**; the phone shows a permanent notification while it tracks.

| Part | Path | Stack |
| --- | --- | --- |
| Backend | `backend/` | FastAPI, SQLAlchemy, Alembic, PostgreSQL + PostGIS |
| Console | `frontend/console/` | Vue 3, Naive UI, Pinia, Leaflet (OSM tiles), nginx |
| Phone app | `frontend/android/` | Kotlin, Compose, OkHttp, platform LocationManager |

## Run it

```bash
cd backend
cp .env.example .env        # set passwords, SECRET_KEY, OPS_TZ / OPS_START / OPS_END
mkdir -p .secrets && openssl rand -base64 32 > .secrets/postgres_password
openssl rand -base64 32 > .secrets/app_password   # and put it in DATABASE_URL
docker compose up -d --build
# console: http://<server>:8090  (log in with ADMIN_USERNAME / ADMIN_PASSWORD)
```

1. **Devices → Add a phone**: copy the key (shown once).
2. **Places**: click the map for the depot warehouse, operations, the far warehouse, usual
   fuel/rest stops. Mark the suspected warehouses **watched** and give them a max dwell.
3. **Routes**: the daily checkpoints, in order. Give the route to the shift on its page.
4. **Phone**: install the APK (CI artifact `routers-debug-apk`), enter the server address
   (`http://<server>:8090`) and the key, then fix every red item on the setup card
   (location "Allow all the time", notifications, exact alarms, no battery optimisation).
   From then on the shift starts by itself at 08:00.

Demo data without a phone: `cd backend && uv run python -m scripts.simulate --base http://<server>:8090 --password <admin password>`.

Docs: `docs/ROUTERS_SPEC.md` (spec + PoC decisions), `docs/SYSTEM_REFERENCE.md` (current
behaviour), `KNOWN_LIMITATIONS.md`, `TODO.md` (open work and pinned questions).
