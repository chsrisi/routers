#!/usr/bin/env bash
# Migration gate (docs/TESTING.md release gate, as in order-checker).
#   1. empty database -> head with the current code, then head -> base -> head (downgrades work)
#   2. previous release tag (v*) schema -> head with the current code
# Uses TEST_DATABASE_URL (a disposable *_test PostGIS database). Never point it at real data.
set -euo pipefail

: "${TEST_DATABASE_URL:?TEST_DATABASE_URL must be set}"
case "$TEST_DATABASE_URL" in
  *_test) ;;
  *) echo "TEST_DATABASE_URL must name a *_test database" >&2; exit 2 ;;
esac

ROOT="$(git rev-parse --show-toplevel)"
export APP_ENV=development RUN_SCHEDULER=0

reset_db() {
  (cd "$ROOT/backend" && uv run --quiet python - <<'PY'
import os
from sqlalchemy import create_engine, text
engine = create_engine(os.environ["TEST_DATABASE_URL"])
with engine.begin() as conn:
    # Our tables live in public next to PostGIS's spatial_ref_sys: drop ours only.
    conn.execute(text("DROP TABLE IF EXISTS alembic_version"))
    rows = conn.execute(text(
        "SELECT tablename FROM pg_tables WHERE schemaname = 'public' AND tablename <> 'spatial_ref_sys'"
    )).scalars().all()
    for name in rows:
        conn.execute(text(f'DROP TABLE IF EXISTS "{name}" CASCADE'))
PY
  )
}

alembic_in() {  # $1 = backend directory, then alembic arguments
  local dir="$1"; shift
  (cd "$dir" && DATABASE_URL="$TEST_DATABASE_URL" SECRETS_DIR=/nonexistent uv run --quiet alembic "$@")
}

echo "== empty -> head -> base -> head"
reset_db
alembic_in "$ROOT/backend" upgrade head
alembic_in "$ROOT/backend" downgrade base
alembic_in "$ROOT/backend" upgrade head
alembic_in "$ROOT/backend" check

PREV_TAG="${PREV_TAG:-$(git -C "$ROOT" describe --tags --abbrev=0 --match 'v*' HEAD^ 2>/dev/null || true)}"
if [[ -z "$PREV_TAG" ]]; then
  echo "== no previous v* tag; skipping release -> head"
  exit 0
fi

echo "== $PREV_TAG -> head"
WORKTREE="$(mktemp -d)"
trap 'git -C "$ROOT" worktree remove --force "$WORKTREE" >/dev/null 2>&1 || true' EXIT
git -C "$ROOT" worktree add --detach "$WORKTREE" "$PREV_TAG" >/dev/null
reset_db
alembic_in "$WORKTREE/backend" upgrade head
alembic_in "$ROOT/backend" upgrade head
echo "== migration gate passed"
