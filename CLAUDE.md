## Agent instructions for this repo

Shared by every agent working here. How agents work lives here; what the project is and its
quirks live in the docs (`KNOWN_LIMITATIONS.md`, `docs/SYSTEM_REFERENCE.md`).

### Read first

1. `KNOWN_LIMITATIONS.md`, especially #2 (never read, grep or print active `.env` files; only
   `*.env.example`).
2. `docs/SYSTEM_REFERENCE.md` for current behaviour; `docs/ROUTERS_SPEC.md` for the spec and
   the PoC decisions; `TODO.md` for open work and the pinned questions.

### Working agreement (same as order-checker)

- Commit locally; push, tag, open PRs or change GitHub settings only when the maintainer says so.
- Ask before adding a runtime dependency, dropping a table or column, or changing what the
  phone app calls (`/api/device/*`: additive changes only, old APKs stay in the field).
- Privacy boundary: tracking only during a shift and only the company phone. Never add tracking
  outside a shift, hidden tracking, or collection of anything beyond the spec without the
  maintainer's decision.
- The console is used on desktop **and** phones: check every screen at both widths.
- Every fix comes with a test that fails without it. Detector changes get a test in
  `backend/tests/test_detect.py`.
- Definition of done: `docs/SYSTEM_REFERENCE.md` §7 checks pass, docs updated in the same change.
- Bump versions with the first change after a release: `backend/pyproject.toml` (then
  `uv lock`) and `src/main.py` VERSION, `frontend/console/package.json`,
  `frontend/android/gradle.properties` (`rt.versionCode` + 1, never reused, and `rt.versionName`).
- `TODO.md` holds only pending work; remove items once done and accepted.
