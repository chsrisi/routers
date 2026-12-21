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
- **The enrollment QR camera** (CameraX 1.7.0 + zxing-cpp, copied from order-checker's
  `feat/camera-scan`, PR #99): the setup card and the scan sheet are tested on Robolectric with a
  fake camera (`SetupCardTest`); the native decoder is tested on the emulator over QR images
  rendered like the console's (`DecoderImagesTest`, images from `frontend/android/scripts/
  make_qr_images.cjs`). Live scanning is checked on the real phone only. Debug builds include
  x86_64 for the emulator; release builds ship ARM only.
- **Commands** (`ANDROID_HOME=$HOME/Android/Sdk`): `./gradlew lintDebug testDebugUnitTest
  assembleDebug`; for the decoder test start the AVD, then install **by serial** (never
  `connectedAndroidTest`, which installs on every attached device, the operations phone
  included): `./gradlew assembleDebug assembleDebugAndroidTest`, `adb -s emulator-5554 install -r
  -t` both APKs, `adb -s emulator-5554 shell am instrument -w -e class
  com.bakingholic.routers.enroll.DecoderImagesTest
  com.bakingholic.routers.debug.test/androidx.test.runner.AndroidJUnitRunner`.

## Continuous integration

### Repository settings (maintainer)
