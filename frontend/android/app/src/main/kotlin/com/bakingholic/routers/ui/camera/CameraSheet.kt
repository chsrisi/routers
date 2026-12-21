package com.bakingholic.routers.ui.camera

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.size
import androidx.compose.material3.Button
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.IconToggleButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import com.bakingholic.routers.R

private val CameraBackground = Color(0xFF111111)
private val OnCamera = Color.White
private val Scrim = Color(0xCC000000)
private val Refused = Color(0xFFF57C00)
private val TorchOn = Color(0xFFFFD54F)

/**
 * The full-screen camera (from order-checker's `CameraSheet`): the first QR that [check] accepts
 * goes to [onRead], which closes it; [check] answers a refusal text for anything else (not a
 * Routers code) and the sheet stays open. ✕ or Back calls [onClose] without a read.
 */
@Composable
fun CameraSheet(onRead: (String) -> Unit, onClose: () -> Unit, check: (String) -> String?) {
    Dialog(onDismissRequest = onClose, properties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false)) {
        val host = LocalCameraHost.current
        val permission = host.permission()
        var torch by remember { mutableStateOf(false) }
        var done by remember { mutableStateOf(false) }
        var refusal by remember { mutableStateOf<String?>(null) }
        var refused by remember { mutableStateOf<String?>(null) }
        val read by rememberUpdatedState(onRead)
        LaunchedEffect(Unit) { if (permission.access == CameraAccess.ASK) permission.ask() }
        Box(Modifier.fillMaxSize().background(CameraBackground).testTag("camera_sheet")) {
            if (permission.access == CameraAccess.GRANTED) {
                host.surface(
                    CameraRun(running = !done, torch = torch) { texts ->
                        if (done) return@CameraRun
                        for (value in texts) {
                            if (value == refused) continue
                            val why = check(value)
                            if (why != null) {
                                refused = value
                                refusal = why
                            } else {
                                done = true
                                read(value)
                                return@CameraRun
                            }
                        }
                    },
                    Modifier.fillMaxSize(),
                )
                Box(
                    Modifier.align(Alignment.Center).fillMaxWidth(0.7f).aspectRatio(1f)
                        .border(2.dp, if (refusal != null) Refused else OnCamera)
                        .testTag("camera_target"),
                )
            } else {
                AccessPanel(permission)
            }
            Row(Modifier.align(Alignment.TopEnd).safeDrawingPadding().padding(4.dp)) {
                if (permission.access == CameraAccess.GRANTED) {
                    IconToggleButton(checked = torch, onCheckedChange = { torch = it }, modifier = Modifier.testTag("camera_torch")) {
                        Icon(painterResource(R.drawable.ic_flashlight), contentDescription = stringResource(R.string.camera_torch), tint = if (torch) TorchOn else OnCamera)
                    }
                }
                IconButton(onClick = onClose, modifier = Modifier.testTag("camera_close")) {
                    Icon(painterResource(R.drawable.ic_close), contentDescription = stringResource(R.string.action_close), tint = OnCamera)
                }
            }
            Text(
                refusal ?: stringResource(R.string.camera_point_at_qr),
                color = OnCamera,
                textAlign = TextAlign.Center,
                modifier = Modifier
                    .align(Alignment.BottomCenter)
                    .safeDrawingPadding()
                    .fillMaxWidth()
                    .background(Scrim)
                    .padding(12.dp)
                    .testTag(if (refusal != null) "camera_refusal" else "camera_hint"),
            )
        }
    }
}

/** Asking for the camera, or refused: the typed fallbacks still work behind the sheet. */
@Composable
private fun BoxScope.AccessPanel(permission: CameraPermission) {
    val denied = permission.access == CameraAccess.DENIED
    Column(
        Modifier.align(Alignment.Center).padding(16.dp).testTag(if (denied) "camera_denied" else "camera_ask"),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(painterResource(R.drawable.ic_camera), contentDescription = null, tint = OnCamera, modifier = Modifier.size(32.dp))
        Text(stringResource(if (denied) R.string.camera_denied else R.string.camera_why), color = OnCamera, textAlign = TextAlign.Center)
        if (denied) {
            Button(onClick = permission::openSettings, modifier = Modifier.testTag("camera_settings")) { Text(stringResource(R.string.camera_open_settings)) }
        } else {
            Button(onClick = permission::ask, modifier = Modifier.testTag("camera_allow")) { Text(stringResource(R.string.camera_allow)) }
        }
    }
}
