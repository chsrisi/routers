package com.bakingholic.routers.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.Button
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bakingholic.routers.R
import com.bakingholic.routers.enroll.Enrollment
import com.bakingholic.routers.ui.camera.CameraSheet
import kotlinx.coroutines.launch

/** Why connecting failed, shown under the card. */
sealed interface ConnectError {
    data object BadCode : ConnectError
    data object CodeRefused : ConnectError
    data object TooMany : ConnectError
    data object Disabled : ConnectError
    data class Failed(val message: String) : ConnectError
}

/** The three ways to connect (QR_ENROLLMENT_SPEC §4.4): the QR first, typing as fallbacks. */
enum class SetupMode { SCAN, CODE, KEY }

/**
 * The setup card: **Scan QR** (the camera sheet; only a `rt-enroll` QR is taken), **Enter the
 * code** (`ABCD-1234` and the server), **Enter a key** (the key shown once on the console, the
 * last fallback and what old setups know). [enroll] and [connectKey] do the work and answer null
 * on success.
 */
@Composable
internal fun SetupCard(
    initialServer: String,
    initialKey: String,
    enroll: suspend (server: String, code: String) -> ConnectError?,
    connectKey: suspend (server: String, key: String) -> ConnectError?,
) {
    val scope = rememberCoroutineScope()
    val haptics = LocalHapticFeedback.current
    var mode by rememberSaveable { mutableStateOf(SetupMode.SCAN) }
    var scanning by remember { mutableStateOf(false) }
    var server by rememberSaveable { mutableStateOf(initialServer) }
    var code by rememberSaveable { mutableStateOf("") }
    var key by rememberSaveable { mutableStateOf(initialKey) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<ConnectError?>(null) }
    val notRouters = stringResource(R.string.camera_not_routers)

    fun run(work: suspend () -> ConnectError?) {
        busy = true
        error = null
        scope.launch {
            error = work()
            busy = false
        }
    }

    Section(stringResource(R.string.setup_title)) {
        Text(stringResource(R.string.setup_intro), fontSize = 13.sp)
        Button(onClick = { scanning = true }, enabled = !busy, modifier = Modifier.fillMaxWidth().testTag("setup_scan")) {
            Text(stringResource(R.string.setup_scan))
        }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
            TextButton(onClick = { mode = SetupMode.CODE }, modifier = Modifier.testTag("setup_mode_code")) { Text(stringResource(R.string.setup_enter_code)) }
            TextButton(onClick = { mode = SetupMode.KEY }, modifier = Modifier.testTag("setup_mode_key")) { Text(stringResource(R.string.setup_enter_key)) }
        }
        if (mode != SetupMode.SCAN) {
            OutlinedTextField(server, { server = it }, label = { Text(stringResource(R.string.setup_server)) }, singleLine = true, modifier = Modifier.fillMaxWidth().testTag("setup_server"))
        }
        if (mode == SetupMode.CODE) {
            OutlinedTextField(code, { code = it }, label = { Text(stringResource(R.string.setup_code)) }, singleLine = true, modifier = Modifier.fillMaxWidth().testTag("setup_code"))
            Button(onClick = {
                val normal = Enrollment.normalise(code)
                if (normal == null) error = ConnectError.BadCode else run { enroll(server, normal) }
            }, enabled = !busy, modifier = Modifier.testTag("setup_connect_code")) { Text(stringResource(R.string.setup_connect)) }
        }
        if (mode == SetupMode.KEY) {
            OutlinedTextField(key, { key = it }, label = { Text(stringResource(R.string.setup_key)) }, singleLine = true, modifier = Modifier.fillMaxWidth().testTag("setup_key"))
            Button(onClick = { run { connectKey(server, key) } }, enabled = !busy, modifier = Modifier.testTag("setup_connect_key")) { Text(stringResource(R.string.setup_connect)) }
        }
        if (busy) Text(stringResource(R.string.setup_connecting), fontSize = 13.sp)
        error?.let { Text(it.text(), fontSize = 13.sp, color = androidx.compose.ui.graphics.Color(0xFFB3261E), modifier = Modifier.testTag("setup_error")) }
    }

    if (scanning) {
        CameraSheet(
            onRead = { text ->
                scanning = false
                val target = Enrollment.parseQr(text) ?: return@CameraSheet
                haptics.performHapticFeedback(HapticFeedbackType.Confirm)
                server = target.address
                run { enroll(target.address, target.code) }
            },
            onClose = { scanning = false },
            check = { text -> if (Enrollment.parseQr(text) == null) notRouters else null },
        )
    }
}

@Composable
private fun ConnectError.text(): String = when (this) {
    ConnectError.BadCode -> stringResource(R.string.setup_bad_code)
    ConnectError.CodeRefused -> stringResource(R.string.setup_code_refused)
    ConnectError.TooMany -> stringResource(R.string.setup_too_many)
    ConnectError.Disabled -> stringResource(R.string.setup_device_disabled)
    is ConnectError.Failed -> stringResource(R.string.setup_failed, message)
}
