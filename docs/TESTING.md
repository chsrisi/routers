# Testing

> Scaffold (v0.2.0): headings from order-checker's `docs/TESTING.md`. The commands are in
> [SYSTEM_REFERENCE.md](SYSTEM_REFERENCE.md) §7 until this is written.

## Test layers

### Contracts and OpenAPI exports

### PostGIS integration layer

### Smoke tests

## Commands

## Test conventions

## Release gate

## Synthetic data

## Android: emulator and the operations phone

- **The operations phone:** itel A6611L, Android 15, 720×1612 at 320 dpi, no Play Services
  assumed (shared with order-checker). adb serial `178353767D057915`. **Never install on it
  without the maintainer's OK.**
- **Emulator:** order-checker's AVD `oc_phone` has the same size; check every screen there
  (CLAUDE.md).
- **Camera on the emulator:** the virtual camera stamps every frame with the same timestamp, so
  CameraX `ImageAnalysis` (KEEP_ONLY_LATEST) analyses only the first frame. The preview and still
  photos work, but live frame analysis can't be tested on the emulator.
- **Reference:** if routers ever reads codes with the camera (for example proof of delivery, Q9),
  order-checker's camera scanning is the model: CameraX 1.7.0 + zxing-cpp (its
  `docs/CAMERA_SCAN_SPEC.md`, branch `feat/camera-scan`, draft PR #99). Today routers uses the camera only for
  photos, through the system camera app.

## Continuous integration

### Repository settings (maintainer)
