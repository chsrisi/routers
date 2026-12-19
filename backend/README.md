# Routers backend

FastAPI + PostgreSQL/PostGIS. See `../docs/SYSTEM_REFERENCE.md` for behaviour.

```bash
uv sync
# PostGIS for tests (any *_test database):
docker run -d --name rt-pg -e POSTGRES_PASSWORD=pg -e POSTGRES_DB=routers_test -p 55432:5432 postgis/postgis:17-3.5-alpine
TEST_DATABASE_URL=postgresql+psycopg://postgres:pg@localhost:55432/routers_test uv run pytest
uv run ruff check . && uv run ruff format --check . && uv run ty check
```
