package com.bakingholic.routers.ui.camera

import androidx.compose.runtime.Composable
import androidx.compose.runtime.Stable
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Modifier

/** Whether the app may use the camera (asked when Scan QR is tapped, QR_ENROLLMENT_SPEC §4.4). */
enum class CameraAccess {
    /** Not granted, not refused yet: the sheet asks when it opens. */
    ASK,
    GRANTED,

    /** Refused: "Camera not allowed" and a button to the app's Android settings. */
    DENIED,
}

/** The camera permission as the views see it. */
@Stable
interface CameraPermission {
    val access: CameraAccess

    /** Shows Android's permission dialog. */
    fun ask()

    /** Opens the app's page in Android's settings, where a refused permission is turned back on. */
    fun openSettings()
}

/**
 * One request to the camera: run it while [running], with the torch on while [torch], and pass
 * every analysed frame's QR texts to [onTexts] (main thread).
 */
class CameraRun(val running: Boolean, val torch: Boolean, val onTexts: (List<String>) -> Unit)

/**
 * The Android side of the camera sheet (as order-checker's `CameraHost`): the camera surface and
 * the permission. The app uses CameraX ([Real]); the Compose tests swap in a fake, since
 * Robolectric has no camera.
 */
class CameraHost(
    val surface: @Composable (run: CameraRun, modifier: Modifier) -> Unit,
    val permission: @Composable () -> CameraPermission,
) {
    companion object {
        val Real = CameraHost(
            surface = { run, modifier -> CameraXSurface(run, modifier) },
            permission = { rememberCameraPermission() },
        )
    }
}

val LocalCameraHost = staticCompositionLocalOf { CameraHost.Real }
