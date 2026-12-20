<!-- code-review-graph MCP tools -->
## MCP Tools: code-review-graph

**This project has a knowledge graph. Start with the code-review-graph
MCP tools to narrow scope, then read the source.** The graph is cheaper than scanning files and
gives you structural context (callers, dependents, test coverage) that file search cannot.

### When to use graph tools FIRST

- **Exploring code**: `semantic_search_nodes_tool(include_source=True, expand_neighbors=True)`
- **Understanding impact**: `get_impact_radius_tool` instead of manually tracing imports
- **Code review**: `detect_changes_tool` + `get_review_context_tool` instead of reading entire files
- **Finding relationships**: `query_graph_tool` with callers_of/callees_of/imports_of/tests_for
- **Architecture questions**: `get_architecture_overview_tool` + `list_communities_tool`

### Verify in the source

- Answer from `include_source=True, expand_neighbors=True`; read a file only if truncated.
- Do not change code from graph output alone: for any non-trivial change,
  read the implementation and the relevant tests before concluding.
- Verify the exact source when touching behavior, database logic, migrations, retries, fallbacks,
  recovery, or compatibility code.
- When the graph and the source disagree, the source wins. The graph may be stale.
- An empty graph result can mean "not indexed" or "not statically visible", not "does not exist".

### Key Tools

| Tool | Use when |
| ------ | ---------- |
| `detect_changes_tool` | Reviewing code changes — gives risk-scored analysis |
| `get_review_context_tool` | Need source snippets for review — token-efficient |
| `get_impact_radius_tool` | Understanding blast radius of a change |
| `get_affected_flows_tool` | Finding which execution paths are impacted |
| `query_graph_tool` | Tracing callers, callees, imports, tests, dependencies |
| `semantic_search_nodes_tool` | Finding functions/classes by name or keyword |
| `get_architecture_overview_tool` | Understanding high-level codebase structure |
| `refactor_tool` | Planning renames, finding dead code |

### Workflow

1. The graph auto-updates on file changes (via hooks).
2. Use `detect_changes_tool` for code review.
3. Use `get_affected_flows_tool` to understand impact.
4. Use `query_graph_tool` pattern="tests_for" to check coverage.
<!-- /code-review-graph MCP tools -->

## Agent instructions for this repo

This file is tracked and shared by every agent working here. It holds how agents work; what the
project is and its quirks live in the project docs. When you learn a new project quirk, write it
into the docs (usually `KNOWN_LIMITATIONS.md` or `docs/SYSTEM_REFERENCE.md`) and add at most a
one-line pointer here. Routers is the sister project of order-checker: same stack, same working
agreement, same code architecture. `docs/ROUTERS_SPEC.md` says what routers is; order-checker is
the reference for how its code is laid out.

### Read first

1. `KNOWN_LIMITATIONS.md`, especially #2 (never read, grep or print active `.env` files; only
   `*.env.example`) and #10 (the phone API `/api/device/*` only grows).
2. `docs/SYSTEM_REFERENCE.md` for current behaviour, `docs/ROUTERS_SPEC.md` for the spec and the
   PoC decisions.
3. Task-specific guides via `docs/PROJECT.md`. `docs/archive/` is history, not current state.
4. `docs/CODE_RULES.md` before writing code: backend routers → services → queries/managers
   (`backend/tests/test_layering.py`), one shared component per UI concept in each frontend.

### Current focus (temporary)

The proof of concept (v0.1.0, 2026-12-19) is built; the repository now has order-checker's
structure (v0.2.0). Everything not fully done is in `TODO.md` at the root: the PoC's field
checks, the pinned spec questions (Q1–Q12) with their working defaults, and the backlog. Never
treat a TODO item as done unless the maintainer said so.

### Working agreement

- Branches: feature branch off `dev` → PR to `dev`; releases as in `docs/RELEASE.md` (release
  branch → `dev` first, then a `dev` → `master` PR and the tag). Commit locally; push, tag, open
  PRs or change GitHub settings only when the maintainer says so.
- Worktrees are created under `.claude/worktrees/` (for example
  `git worktree add .claude/worktrees/<name> -b <branch> dev`), not beside the checkout.
- Remove the worktree (`git worktree remove`) and its local branch once its PR is merged and the
  work is done. Before removing, check `git status --ignored` in it and ask peer sessions, since
  ignored files (`.env`, `node_modules`, local data) are lost with it.
- Ask before adding a runtime dependency or service, dropping a table or column, or changing
  anything the phone app calls (`/api/device/*`; `backend/tests/contracts/device_v1.json` must
  stay unchanged or grow additively: old APKs stay in the field).
- **Privacy boundary** (spec §1, §7): tracking only during a shift and only the company phone,
  with the permanent notification. Never add tracking outside a shift, hidden tracking, or
  collection of anything beyond the spec without the maintainer's decision.
- The console (`frontend/console`) is used on desktop **and** on phones: every console screen
  needs both layouts (below 768 px: cards and stacked controls, not a squeezed table) and is
  checked at both widths before it is done (`docs/UX.md` §1.3). A page with a list freezes its
  header, footer and table header row (`components/FrozenPage.vue`).
- When a console change is ready, keep a mock running for the maintainer to check (a local
  backend on a throwaway seeded database, `scripts.seed_dev`, with the console's Vite dev server
  in front of it) and give its URL and login. Stop it only when they are done with it.
- Every Android screen is checked on the operations phone's size (an AVD close to it;
  `docs/TESTING.md`) before it is done.
- Every fix comes with a test that fails without it. Detector changes get a test in
  `backend/tests/test_detect.py`.
- Definition of done: `docs/SYSTEM_REFERENCE.md` §7 checks pass (Ruff lint and format, `ty
  check`, full pytest including the PostGIS integration tests, the migration gate when
  migrations change, the console's and the Android app's checks when touched), docs updated in
  the same change (`docs/TESTING.md` has the commands).
- `TODO.md` holds only pending work (not done, not accepted, or not decided). Once an item is
  done, ticked and decided, remove it from `TODO.md` instead of leaving it ticked, and close it
  out where it was decided (spec question, delta round, plan row).
- **Bump versions with the change:** the first change to the backend, the console or the
  Android app after its last release bumps its version in the same change (SemVer):
  `backend/pyproject.toml` (then `uv lock`) and `backend/src/version.py`,
  `frontend/console/package.json` (and `package-lock.json`), `frontend/android/gradle.properties`
  (`rt.versionCode` + 1, never reused, and `rt.versionName`). Later changes before the next
  release keep it, unless they make it a bigger bump. CI's `versions` job
  (`.github/scripts/check_versions.py`) fails when a component changed since the latest `v*` tag
  without a higher version.
- `docs/IMPLEMENTATION_PLAN.md` holds **only open tasks**: its §1 (how the plan works), §2 the
  active tracker, §3 the open tasks. Update the task's tracker row in the same change as the
  task. A done task moves unchanged into `docs/archive/IMPLEMENTATION_PLAN_ARCHIVE_<YYYY-MM-DD>.md`
  (with a row in `docs/archive/README.md`). Ids are never reused. Next step 1, next default P-1.

### Planning flow for a milestone

Same as order-checker. Follow it for any multi-step change.

1. **Review / spec** (`docs/<NAME>_REVIEW.md` or `_SPEC.md`): name the commit it was checked
   against. Verify every claim about current behaviour in the code first; the code wins. Then
   give a system map, findings or feasibility, and questions, each with a recommendation. No
   code changes.
2. **Decision delta** (`docs/<NAME>_DELTA.md`): one dated round per maintainer reply, with a
   decisions table, consequences, and one open-questions table (✅ decided, ⚠️ revisit, ❓ open
   with its working default, 📌 kept). Never rewrite earlier rounds; later rounds win.
   Precedence: **delta > plan > review** (`ROUTERS_SPEC.md`: PoC round > draft).
3. **Side discussions** for a single design topic get their own file.
4. **Plan:** a new step in `docs/IMPLEMENTATION_PLAN.md`. Tasks follow the
   Goal/Refs/Change/Tests/Docs/Accept format, with P-* planning defaults the maintainer can
   veto, and rows in the plan's active tracker (§2). Write it only once the "before planning"
   questions are answered.
5. **Implement** only on an explicit go-ahead, one step or task at a time.
6. **Close:** bring `SYSTEM_REFERENCE.md` and the guides up to date, then move the
   review/delta/discussion files to `docs/archive/` with a dated banner and a row in its README.

### Environment notes for agents

- This machine is for development only. Production and live data are on the server. To diagnose
  a live issue, ask the maintainer for samples or give them the commands to run there.
- **Order-checker's production is on this LAN** (`192.168.1.50`); routers will share that server
  (Q12). Never point a development build, script, test, mock or request at it: build the app
  with `-Prt.defaultServer=http://10.0.2.2:<mock port>` (debug builds default to
  `10.0.2.2:8090`).
- The Docker socket may be unavailable; rootless Podman works for the PostGIS test database
  (`postgis/postgis:17-3.5-alpine`, any `*_test` database via `TEST_DATABASE_URL`).
- `ref/` (git-ignored) may hold a checkout of order-checker for reference. Read it; never edit
  it or import from it.
- The console image is built from `frontend/web/Dockerfile`; check nginx changes with `nginx -t`
  in an `nginx:alpine` container after the template's envsubst step.
