# Release checklist

What a release goes through, from `dev` to production (as order-checker's `docs/RELEASE.md`).
Branch model: feature branches → `dev`; a release branch `release/vX.Y.Z` off `dev` → PR to
`dev`; then a separate `dev` → `master` PR, tagged `vX.Y.Z`. The release branch is never opened
against `master`. How the deploy itself runs is [DEPLOY_RUNBOOK.md](DEPLOY_RUNBOOK.md).

A release is the **backend and the console** (the console's image ships with the backend). The
**Android app** is installed on the company phone on its own schedule (§5); it keeps working
across backend releases as long as the phone API only grows (KNOWN_LIMITATIONS #10).

## 1. Prepare (release branch off `dev`)

- [ ] `TODO.md` reviewed: what this release carries, and what waits for after it.
- [ ] **Versions are already bumped**, each with the first change after the last release
      (CLAUDE.md; the CI job `versions` fails otherwise): `backend/pyproject.toml` (and
      `uv.lock`) with `backend/src/version.py`, `frontend/console/package.json` (and
      `package-lock.json`), `frontend/android/gradle.properties`. SemVer; **the release's tag is
      the backend version.** Nothing else bumps a version in the release branch.
- [ ] New migrations since the last tag reviewed by hand, each with a working `downgrade()`.
      List them with their down revisions.
- [ ] A section for this release in [DEPLOY_RUNBOOK.md](DEPLOY_RUNBOOK.md) §4: migrations and the
      rollback revision, `.env` or secret changes, scripts to run, extra smoke tests, whether
      anyone logs in again. "none" where nothing applies.
- [ ] Release notes: what operators or admins notice (relogin, new console pages, an app to
      install).
- [ ] Docs up to date: API.md, OPERATIONS.md, KNOWN_LIMITATIONS.md, SYSTEM_REFERENCE.md.
- [ ] The release branch merged into `dev` by its own PR (never straight to `master`).

## 2. Release PR (`dev` → `master`)

- [ ] CI green: `ci-ok` (versions, backend with contracts and PostGIS, migration gate, android,
      console, workflow lint, security scans).
- [ ] **Phone API sign-off.** `backend/tests/contracts/device_v1.json` only grew: no removed or
      changed operation an APK in the field calls; any change is explained in the PR.
- [ ] The PR description has the release notes and links the DEPLOY_RUNBOOK section.

## 3. Tag (maintainer, after the merge)

Only the merge commit of the `dev` → `master` release PR gets a tag, named after the backend
version on `master`.

```bash
git checkout master && git pull
grep '^version' backend/pyproject.toml          # version = "X.Y.Z"
git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z
```

## 4. Deploy

- [ ] Outside operating hours (OPS_START–OPS_END); during operations only for an urgent fix.
- [ ] DEPLOY_RUNBOOK §0 on the first deployment, then this release's section in §4.
- [ ] Smoke test passed; if not, roll back (DEPLOY_RUNBOOK §3).

## 5. Phone app releases

The app (`frontend/android`) is installed on the company phone by the maintainer (no
over-the-air updates yet; TODO backlog). Install it **after** the backend it needs is deployed.

- [ ] `rt.versionCode` raised by 1 (never reused), `rt.versionName` bumped.
- [ ] Release build signed with the release key (none yet: TODO backlog "Release signing key";
      until then a debug build, installed by the maintainer).
- [ ] One phone updated and checked (a shift starts, the trail arrives) before others.

### Signing key

Not generated yet (TODO backlog).

## 6. After the release

- [ ] Tracker rows (`docs/IMPLEMENTATION_PLAN.md` §2) and `TODO.md` updated: what shipped, and
      the acceptance checks that can run now. Done tasks move to the dated plan archive.
