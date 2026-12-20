package com.bakingholic.routers

import android.content.Intent
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.ui.Modifier
import com.bakingholic.routers.shift.ShiftControl
import com.bakingholic.routers.ui.App
import com.bakingholic.routers.ui.Blue

class MainActivity : ComponentActivity() {
    private val stopSince = mutableLongStateOf(0L)

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        stopSince.longValue = intent.getLongExtra(EXTRA_STOP_SINCE, 0L)
        setContent {
            MaterialTheme(colorScheme = lightColorScheme(primary = Blue)) {
                Surface(Modifier.fillMaxSize()) { App(stopSince.longValue) { stopSince.longValue = 0 } }
            }
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        stopSince.longValue = intent.getLongExtra(EXTRA_STOP_SINCE, 0L)
    }

    override fun onResume() {
        super.onResume()
        ShiftControl.check(this, "app_open")
    }

    companion object {
        const val EXTRA_STOP_SINCE = "stop_since"
    }
}

