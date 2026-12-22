package com.bakingholic.routers.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.bakingholic.routers.R
import com.bakingholic.routers.updater.UpdateState

/** The update card at the top of the main screen (plan T4.2); nothing when there is nothing to say. */
@Composable
fun UpdateCard(state: UpdateState, onUpdate: () -> Unit, onLater: () -> Unit) {
    val show = when (state) {
        is UpdateState.Available, is UpdateState.AfterShift, is UpdateState.Downloading, is UpdateState.Installing -> true
        is UpdateState.Failed -> state.release != null
        else -> false
    }
    if (!show) return
    Card(Modifier.fillMaxWidth().testTag("update_card")) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            UpdateProgress(state, onUpdate, onLater = onLater)
        }
    }
}

/** Instead of the main screen while the installed app is below the published minimum. */
@Composable
fun UpdateBlockingScreen(state: UpdateState, currentVersion: String, onUpdate: () -> Unit) {
    Column(Modifier.fillMaxWidth().padding(vertical = 24.dp).testTag("update_blocking"), verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(stringResource(R.string.update_required), style = MaterialTheme.typography.headlineSmall)
        Text(stringResource(R.string.update_installed, currentVersion))
        UpdateProgress(state, onUpdate, onLater = null)
    }
}

/** The "Check for updates" line in the Connection section. */
@Composable
fun UpdateStatus(state: UpdateState, onCheck: () -> Unit) {
    val text = when (state) {
        UpdateState.Checking -> stringResource(R.string.update_checking)
        UpdateState.UpToDate -> stringResource(R.string.update_up_to_date)
        is UpdateState.Unreachable -> stringResource(R.string.update_unreachable)
        else -> null
    }
    text?.let { Text(it, fontSize = 12.sp, modifier = Modifier.testTag("update_status")) }
    OutlinedButton(onClick = onCheck, enabled = state != UpdateState.Checking, modifier = Modifier.testTag("update_check")) {
        Text(stringResource(R.string.action_check_updates))
    }
}

@Composable
private fun UpdateProgress(state: UpdateState, onUpdate: () -> Unit, onLater: (() -> Unit)?) {
    when (state) {
        is UpdateState.Available -> {
            Text(stringResource(R.string.update_available, state.release.versionName) + (state.release.notes?.let { "\n$it" } ?: ""))
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Button(onClick = onUpdate, modifier = Modifier.testTag("update_now")) { Text(stringResource(R.string.action_update)) }
                if (onLater != null && !state.required) OutlinedButton(onClick = onLater, modifier = Modifier.testTag("update_later")) { Text(stringResource(R.string.action_later)) }
            }
        }
        is UpdateState.AfterShift -> Text(stringResource(R.string.update_after_shift, state.release.versionName), modifier = Modifier.testTag("update_after_shift"))
        is UpdateState.Downloading -> {
            Text(stringResource(R.string.update_downloading, state.release.versionName))
            LinearProgressIndicator(progress = { state.progress }, modifier = Modifier.fillMaxWidth())
        }
        is UpdateState.Installing -> Text(stringResource(R.string.update_installing, state.release.versionName))
        is UpdateState.Failed -> {
            Text(stringResource(state.reason) + (state.detail?.let { " ($it)" } ?: ""), color = MaterialTheme.colorScheme.error, modifier = Modifier.testTag("update_error"))
            Button(onClick = onUpdate) { Text(stringResource(R.string.action_try_again)) }
        }
        is UpdateState.Unreachable -> Text(stringResource(R.string.update_unreachable))
        UpdateState.Checking -> Text(stringResource(R.string.update_checking))
        UpdateState.Idle, UpdateState.UpToDate -> Unit
    }
}
