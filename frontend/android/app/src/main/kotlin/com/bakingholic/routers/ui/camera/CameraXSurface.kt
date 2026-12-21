package com.bakingholic.routers.ui.camera

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.provider.Settings
import android.util.Rational
import android.util.Size
import android.view.Surface
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.camera.compose.CameraXViewfinder
import androidx.camera.core.Camera
import androidx.camera.core.CameraSelector
import androidx.camera.core.FocusMeteringAction
import androidx.camera.core.ImageAnalysis
import androidx.camera.core.Preview
import androidx.camera.core.SurfaceOrientedMeteringPointFactory
import androidx.camera.core.SurfaceRequest
import androidx.camera.core.UseCase
import androidx.camera.core.UseCaseGroup
import androidx.camera.core.ViewPort
import androidx.camera.core.resolutionselector.ResolutionSelector
import androidx.camera.core.resolutionselector.ResolutionStrategy
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.lifecycle.awaitInstance
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.unit.IntSize
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.LocalLifecycleOwner
import com.bakingholic.routers.enroll.QrDecoder
import com.bakingholic.routers.enroll.ZxingQrDecoder
import java.util.concurrent.ExecutorService
import java.util.concurrent.Executors
import java.util.concurrent.TimeUnit

/** The analysed frame (QR_ENROLLMENT_SPEC §4.4): plenty for a QR on a laptop screen. */
private const val ANALYSIS_LONG = 1280
private const val ANALYSIS_SHORT = 720

/**
 * The CameraX camera behind the scan sheet (from order-checker's `CameraXSurface`, trimmed: no
 * zoom, no frame grab, no debug readout): a preview and an analysis cropped alike to the view's
 * shape. It focuses on the centre when it starts and on a tap. Bound to the screen's lifecycle.
 */
@Composable
internal fun CameraXSurface(run: CameraRun, modifier: Modifier) {
    val context = LocalContext.current
    val owner = LocalLifecycleOwner.current
    val rotation = LocalView.current.display?.rotation ?: Surface.ROTATION_0
    val engine = remember { CameraEngine(context) }
    var request by remember { mutableStateOf<SurfaceRequest?>(null) }
    var size by remember { mutableStateOf(IntSize.Zero) }
    val onTexts by rememberUpdatedState(run.onTexts)

    DisposableEffect(engine) { onDispose { engine.close() } }
    LaunchedEffect(run.running, size, rotation) {
        if (!run.running || size.width == 0 || size.height == 0) {
            engine.stop()
            request = null
            return@LaunchedEffect
        }
        engine.start(owner, size, rotation, onRequest = { request = it }, onTexts = { onTexts(it) })
    }
    LaunchedEffect(run.torch, request) { engine.torch(run.torch) }

    Box(
        modifier
            .onSizeChanged { size = it }
            .pointerInput(engine) { detectTapGestures { engine.focus() } },
    ) {
        request?.let { CameraXViewfinder(surfaceRequest = it, modifier = Modifier.fillMaxSize()) }
    }
}

/** One camera session: binds and unbinds the use cases and decodes frames on one thread. */
private class CameraEngine(private val context: Context) {
    private val executor: ExecutorService = Executors.newSingleThreadExecutor()
    private val decoder: QrDecoder by lazy { ZxingQrDecoder() }
    private var provider: ProcessCameraProvider? = null
    private var useCases: List<UseCase> = emptyList()
    private var camera: Camera? = null

    suspend fun start(owner: LifecycleOwner, size: IntSize, rotation: Int, onRequest: (SurfaceRequest) -> Unit, onTexts: (List<String>) -> Unit) {
        val p = provider ?: ProcessCameraProvider.awaitInstance(context).also { provider = it }
        unbind()
        val main = ContextCompat.getMainExecutor(context)
        val preview = Preview.Builder().build().apply { setSurfaceProvider(main) { onRequest(it) } }
        val analysis = ImageAnalysis.Builder()
            .setResolutionSelector(
                ResolutionSelector.Builder()
                    .setResolutionStrategy(ResolutionStrategy(Size(ANALYSIS_LONG, ANALYSIS_SHORT), ResolutionStrategy.FALLBACK_RULE_CLOSEST_HIGHER_THEN_LOWER))
                    .build(),
            )
            .setBackpressureStrategy(ImageAnalysis.STRATEGY_KEEP_ONLY_LATEST)
            .build()
        analysis.setAnalyzer(executor) { image ->
            image.use {
                val texts = runCatching { decoder.decode(it) }.getOrDefault(emptyList())
                if (texts.isNotEmpty()) main.execute { onTexts(texts) }
            }
        }
        val group = UseCaseGroup.Builder()
            .setViewPort(ViewPort.Builder(Rational(size.width, size.height), rotation).build())
            .addUseCase(preview)
            .addUseCase(analysis)
            .build()
        useCases = listOf(preview, analysis)
        camera = runCatching { p.bindToLifecycle(owner, CameraSelector.DEFAULT_BACK_CAMERA, group) }.getOrNull()
        focus()
    }

    /** Focuses (and meters) on the centre for 3 s; then the camera's continuous focus takes over. */
    fun focus() {
        val c = camera ?: return
        val point = SurfaceOrientedMeteringPointFactory(1f, 1f).createPoint(0.5f, 0.5f)
        val action = FocusMeteringAction.Builder(point, FocusMeteringAction.FLAG_AF or FocusMeteringAction.FLAG_AE)
            .setAutoCancelDuration(3, TimeUnit.SECONDS)
            .build()
        if (c.cameraInfo.isFocusMeteringSupported(action)) c.cameraControl.startFocusAndMetering(action)
    }

    fun torch(on: Boolean) {
        camera?.takeIf { it.cameraInfo.hasFlashUnit() }?.cameraControl?.enableTorch(on)
    }

    fun stop() = unbind()

    private fun unbind() {
        if (useCases.isNotEmpty()) provider?.unbind(*useCases.toTypedArray())
        useCases = emptyList()
        camera = null
    }

    fun close() {
        unbind()
        executor.shutdown()
    }
}

/** The camera permission through Android's dialog (as order-checker's). */
private class AndroidCameraPermission(private val context: Context) : CameraPermission {
    /** Set by [rememberCameraPermission] to the composition's launcher. */
    var launch: () -> Unit = {}

    override var access by mutableStateOf(initial(context))

    fun refresh() {
        if (granted(context)) access = CameraAccess.GRANTED
    }

    fun answered(ok: Boolean) {
        asked = true
        access = if (ok) CameraAccess.GRANTED else CameraAccess.DENIED
    }

    override fun ask() = launch()

    override fun openSettings() {
        context.startActivity(
            Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS, Uri.fromParts("package", context.packageName, null))
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
        )
    }

    companion object {
        /** Asked once since the app started: later sheets show the refusal instead of asking again. */
        private var asked = false

        fun granted(context: Context) =
            ContextCompat.checkSelfPermission(context, Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED

        fun initial(context: Context) = when {
            granted(context) -> CameraAccess.GRANTED
            asked -> CameraAccess.DENIED
            else -> CameraAccess.ASK
        }
    }
}

@Composable
internal fun rememberCameraPermission(): CameraPermission {
    val context = LocalContext.current
    val permission = remember(context) { AndroidCameraPermission(context) }
    val launcher = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { permission.answered(it) }
    permission.launch = { launcher.launch(Manifest.permission.CAMERA) }
    // Back from Android's settings with the permission turned on.
    LifecycleResumeEffect(permission) {
        permission.refresh()
        onPauseOrDispose { }
    }
    return permission
}
