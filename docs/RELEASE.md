# Release checklist

What a release goes through, from `dev` to production (as order-checker's `docs/RELEASE.md`).
Branch model: feature branches → `dev`; a release branch `release/vX.Y.Z` off `dev` → PR to
`dev`; then a separate `dev` → `main` PR, tagged `vX.Y.Z`. The release branch is never opened
against `main`. How the deploy itself runs is [DEPLOY_RUNBOOK.md](DEPLOY_RUNBOOK.md).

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
- [ ] The release branch merged into `dev` by its own PR (never straight to `main`).

## 2. Release PR (`dev` → `main`)

- [ ] CI green: `ci-ok` (versions, backend with contracts and PostGIS, migration gate, android,
      console, workflow lint, security scans).
- [ ] **Phone API sign-off.** `backend/tests/contracts/device_v1.json` only grew: no removed or
      changed operation an APK in the field calls; any change is explained in the PR.
- [ ] The PR description has the release notes and links the DEPLOY_RUNBOOK section.

## 3. Tag (maintainer, after the merge)

Only the merge commit of the `dev` → `main` release PR gets a tag, named after the backend
version on `main`.

```bash
git checkout main && git pull
grep '^version' backend/pyproject.toml          # version = "X.Y.Z"
git tag -a vX.Y.Z -m "vX.Y.Z" && git push origin vX.Y.Z
```

## 4. Deploy

- [ ] Outside operating hours (OPS_START–OPS_END); during operations only for an urgent fix.
- [ ] DEPLOY_RUNBOOK §0 on the first deployment, then this release's section in §4.
- [ ] Smoke test passed; if not, roll back (DEPLOY_RUNBOOK §3).

## 5. Phone app releases

The app (`frontend/android`) updates itself from routers' server, on the LAN (OPERATIONS
"Publishing an app release"). Publish it **after** the backend it needs is deployed, and never
in the same window as another rollout.

- [ ] `rt.versionCode` raised by 1 (never reused), `rt.versionName` bumped.
- [ ] Release build signed with the release key:
      `cd frontend/android && ./gradlew :app:assembleRelease` with `keystore.properties` (below).
- [ ] Signature checked against the fingerprint below:
      `apksigner verify --print-certs app/build/outputs/apk/release/app-release.apk`, the
      `Signer #1 certificate SHA-256 digest` line. A mismatch means the wrong key: do not publish
      (every phone would refuse it: "not signed with Routers' key").
- [ ] Published with `scripts.publish_client_release`: dry run, then `--confirm`. Raise
      `--min-supported` only when older builds must stop (they show "Update required").
- [ ] One phone updated and checked (a shift starts, the trail arrives) before others.

### Signing key

One permanent key for every routers build (OTA_UPDATES_SPEC O1): Android installs an update only
when it is signed with the same key as the installed app. Lost key = every phone uninstalled and
set up again by cable.

**Generate it once, on your machine** (`keytool` comes with the JDK):

```bash
mkdir -p ~/keys/routers && chmod 700 ~/keys/routers
keytool -genkeypair -v \
  -keystore ~/keys/routers/routers-release.p12 -storetype PKCS12 \
  -alias routers -keyalg RSA -keysize 4096 -validity 36500 \
  -dname "CN=Bakingholic Routers"
keytool -list -v -keystore ~/keys/routers/routers-release.p12 -alias routers | grep -E "SHA256:"
```

PKCS12 uses one password for the store and the key: a long random one from the password
manager. **Back it up before the first release build:** the password manager (password, alias,
fingerprint, the `.p12` attached), and an offline copy on a USB stick kept apart, the password
written separately. Restore test: copy the backup to a temporary folder, run `keytool -list` on
it, compare the fingerprint. Never in the repository (`*.p12`, `*.jks`, `keystore.properties`
are git-ignored).

`frontend/android/keystore.properties` (on your machine only):

```properties
storeFile=/home/<you>/keys/routers/routers-release.p12
storePassword=<password>
keyAlias=routers
keyPassword=<same password>
```

- Release key (alias `routers`, generated 2026-12-22): `SHA256: 67:D3:C5:26:21:7E:01:D1:8B:2E:DF:F5:EE:44:B5:06:D0:43:2B:15:BB:9D:FA:AA:EB:79:1C:60:1E:76:29:45`

## 6. After the release

- [ ] Tracker rows (`docs/IMPLEMENTATION_PLAN.md` §2) and `TODO.md` updated: what shipped, and
      the acceptance checks that can run now. Done tasks move to the dated plan archive.
