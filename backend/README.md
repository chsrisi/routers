# Routers backend

FastAPI + PostgreSQL/PostGIS, layered as order-checker (`../docs/CODE_RULES.md` §1). Behaviour:
`../docs/SYSTEM_REFERENCE.md`. Stack and secrets: the comments in `compose.yaml` and
`compose.prod.yaml`.

```bash
uv sync
# PostGIS for tests (any local *_test database):
podman run -d --name rt-test-pg -e POSTGRES_PASSWORD=pg -e POSTGRES_DB=routers_test -p 55432:5432 docker.io/postgis/postgis:17-3.5-alpine
uv run ruff check src tests alembic scripts && uv run ruff format --check src tests alembic scripts && uv run ty check
TEST_DATABASE_URL=postgresql+psycopg://postgres:pg@localhost:55432/routers_test uv run pytest
# the same in containers:
docker compose -f compose.yaml -f compose.test.yaml run --build --rm tests
```

After a deliberate API change: `PYTHONPATH=.:tests uv run python tests/test_openapi_exports.py --write`
(and `tests/test_device_contract.py --write` / `tests/test_route_roles.py --write` only when the
maintainer agreed to the change).
