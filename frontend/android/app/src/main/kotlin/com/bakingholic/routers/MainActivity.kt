package com.bakingholic.routers

import android.Manifest
import android.annotation.SuppressLint
import android.app.AlarmManager
import android.content.Intent
import android.content.pm.PackageManager
import android.net.Uri
import android.os.Build
import android.os.Bundle
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.safeDrawingPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.core.content.FileProvider
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlinx.serialization.json.put
import java.io.File
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter

private val Blue = Color(0xFF335C92)
private val FUEL = listOf("E", "1/4", "1/2", "3/4", "F")
private val REASONS = listOf("Traffic", "Fuel", "Meal / prayer / toilet", "Customer not there", "Loading / unloading", "Vehicle problem", "Other")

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

@Composable
private fun App(stopSince: Long, clearStop: () -> Unit) {
    val ctx = LocalContext.current
    val prefs = remember { Prefs(ctx) }
    var tick by remember { mutableIntStateOf(0) }
    LaunchedEffect(Unit) {
        while (true) {
            delay(2000)
            tick++
        }
    }
    var configured by remember { mutableStateOf(prefs.configured) }
    Column(
        Modifier.fillMaxSize().safeDrawingPadding().verticalScroll(rememberScrollState()).padding(12.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text("Routers", fontSize = 22.sp, fontWeight = FontWeight.Bold, color = Blue)
        if (!configured) {
            Setup(prefs) { configured = true }
        } else {
            tick.let { _ -> }
            Permissions(tick)
            ShiftCard(prefs, tick)
            PhotoCard(prefs, tick)
            RouteCard(prefs, tick)
            SettingsCard(prefs) { configured = false }
        }
    }
    if (stopSince > 0) ReasonDialog(stopSince, clearStop)
}

@Composable
private fun Setup(prefs: Prefs, done: () -> Unit) {
    val ctx = LocalContext.current
    val scope = rememberCoroutineScope()
    var server by remember { mutableStateOf(prefs.serverUrl) }
    var key by remember { mutableStateOf(prefs.deviceKey) }
    var status by remember { mutableStateOf("") }
    Section("Connect this phone") {
        Text("Server address and the device key from the console (Devices → Add a phone).", fontSize = 13.sp)
        OutlinedTextField(server, { server = it }, label = { Text("Server, e.g. http://192.168.1.10:8090") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        OutlinedTextField(key, { key = it }, label = { Text("Device key rt_…") }, singleLine = true, modifier = Modifier.fillMaxWidth())
        Button(onClick = {
            prefs.serverUrl = server
            prefs.deviceKey = key
            status = "Connecting…"
            scope.launch {
                val r = withContext(Dispatchers.IO) { runCatching { Api(prefs).today() } }
                r.onSuccess {
                    TrackerService.saveToday(ctx, it)
                    Alarms.schedule(ctx)
                    done()
                }.onFailure { status = "Failed: ${it.message}" }
            }
        }) { Text("Connect") }
        if (status.isNotEmpty()) Text(status, fontSize = 13.sp)
    }
}

/** Everything tracking needs; the shift cannot be relied on until all are green. */
@Composable
private fun Permissions(tick: Int) {
    val ctx = LocalContext.current
    fun has(p: String) = ContextCompat.checkSelfPermission(ctx, p) == PackageManager.PERMISSION_GRANTED
    val fine = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {}
    val one = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {}
    tick.let { _ -> }
    val am = ctx.getSystemService(AlarmManager::class.java)
    val items = buildList {
        add(Triple("Location", has(Manifest.permission.ACCESS_FINE_LOCATION)) {
            fine.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION, Manifest.permission.ACCESS_COARSE_LOCATION))
        })
        add(Triple("Location: Allow all the time", has(Manifest.permission.ACCESS_BACKGROUND_LOCATION)) {
            if (!has(Manifest.permission.ACCESS_FINE_LOCATION)) fine.launch(arrayOf(Manifest.permission.ACCESS_FINE_LOCATION))
            else one.launch(Manifest.permission.ACCESS_BACKGROUND_LOCATION)
        })
        if (Build.VERSION.SDK_INT >= 33) add(Triple("Notifications", has(Manifest.permission.POST_NOTIFICATIONS)) {
            one.launch(Manifest.permission.POST_NOTIFICATIONS)
        })
        if (Build.VERSION.SDK_INT >= 31) add(Triple("Exact alarms (auto start at ${Prefs(ctx).opsStart})", Alarms.canExact(am)) {
            ctx.startActivity(Intent(Settings.ACTION_REQUEST_SCHEDULE_EXACT_ALARM, Uri.parse("package:${ctx.packageName}")))
        })
        add(Triple("No battery optimisation", Telemetry.ignoringBatteryOptimizations(ctx)) {
            @SuppressLint("BatteryLife")
            val i = Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, Uri.parse("package:${ctx.packageName}"))
            ctx.startActivity(i)
        })
        add(Triple("GPS switched on", Telemetry.gpsEnabled(ctx)) {
            ctx.startActivity(Intent(Settings.ACTION_LOCATION_SOURCE_SETTINGS))
        })
    }
    if (items.all { it.second }) return
    Section("Setup needed", Color(0xFFFFF3E0)) {
        items.forEach { (label, ok, fix) ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(if (ok) "✅" else "❌", modifier = Modifier.width(28.dp))
                Text(label, Modifier.weight(1f), fontSize = 14.sp)
                if (!ok) TextButton(onClick = fix) { Text("Fix") }
            }
        }
    }
}

@Composable
private fun ShiftCard(prefs: Prefs, tick: Int) {
    val ctx = LocalContext.current
    var confirmEnd by remember { mutableStateOf(false) }
    tick.let { _ -> }
    val store = Store.get(ctx)
    val zone = ShiftControl.zone(prefs)
    Section(if (prefs.shiftOpen) "Shift open" else "No shift", if (prefs.shiftOpen) Color(0xFFE8F5E9) else Color(0xFFF2F2F2)) {
        if (prefs.shiftOpen) {
            Text("Since ${fmt(prefs.shiftStartedAt, zone)} (${if (prefs.shiftAuto) "started automatically" else "started by hand"})")
            Text("Tracking: ${if (TrackerService.running) "running" else "NOT RUNNING"}", color = if (TrackerService.running) Color.Unspecified else Color.Red)
        } else {
            Text("Tracking starts on its own at ${prefs.opsStart} and ends at ${prefs.opsEnd}.", fontSize = 13.sp)
        }
        val pending = store.pending()
        val synced = if (prefs.lastSyncAt > 0) "${(System.currentTimeMillis() - prefs.lastSyncAt) / 60_000} min ago" else "never"
        Text("Waiting to upload: $pending · server checked $synced", fontSize = 12.sp, color = Color.Gray)
        if (prefs.lastError.isNotEmpty()) Text("Last error: ${prefs.lastError}", fontSize = 12.sp, color = Color(0xFFB00020))
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            if (prefs.shiftOpen) OutlinedButton(onClick = { confirmEnd = true }) { Text("End shift") }
            else Button(onClick = { ShiftControl.start(ctx, auto = false, reason = "manual") }) { Text("Start shift") }
        }
    }
    if (confirmEnd) {
        val done = photosDone(prefs, ctx)
        val missing = listOf("end_odo" to "end odometer", "end_fuel" to "end fuel").filter { it.first !in done }.map { it.second }
        AlertDialog(
            onDismissRequest = { confirmEnd = false },
            title = { Text("End the shift?") },
            text = { Text(if (missing.isEmpty()) "Tracking stops." else "Missing photos: ${missing.joinToString()}. Take them first, or end anyway (it will be flagged).") },
            confirmButton = { TextButton(onClick = { confirmEnd = false; ShiftControl.end(ctx, auto = false) }) { Text("End shift") } },
            dismissButton = { TextButton(onClick = { confirmEnd = false }) { Text("Cancel") } },
        )
    }
}

private fun photosDone(prefs: Prefs, ctx: android.content.Context): Set<String> {
    val server = runCatching {
        (Json.parseToJsonElement(prefs.today).jsonObject["photos"] as? JsonArray)?.map { it.jsonPrimitive.content }
    }.getOrNull().orEmpty()
    val local = Store.get(ctx).photos(unsentOnly = false).filter { it.t >= prefs.shiftStartedAt }.map { it.kind }
    return (server + local).toSet()
}

@Composable
private fun PhotoCard(prefs: Prefs, tick: Int) {
    if (!prefs.shiftOpen) return
    val ctx = LocalContext.current
    tick.let { _ -> }
    var pendingKind by remember { mutableStateOf<String?>(null) }
    var file by remember { mutableStateOf<File?>(null) }
    var askValue by remember { mutableStateOf(false) }
    val camera = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { ok -> askValue = ok }
    val done = photosDone(prefs, ctx)
    Section("Odometer and fuel photos") {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            for ((kind, label) in listOf("start_odo" to "Start odometer", "start_fuel" to "Start fuel", "end_odo" to "End odometer", "end_fuel" to "End fuel")) {
                val ok = kind in done
                val colors = if (ok) ButtonDefaults.outlinedButtonColors() else ButtonDefaults.buttonColors()
                Button(onClick = {
                    pendingKind = kind
                    val f = Photos.newFile(ctx)
                    file = f
                    camera.launch(FileProvider.getUriForFile(ctx, "${ctx.packageName}.files", f))
                }, colors = colors) { Text((if (ok) "✓ " else "📷 ") + label) }
            }
        }
    }
    val kind = pendingKind
    val f = file
    if (askValue && kind != null && f != null) {
        ValueDialog(kind, onCancel = { askValue = false; f.delete() }) { value ->
            askValue = false
            val shrunk = Photos.shrink(f)
            val fix = lastKnown(ctx)
            Store.get(ctx).addPhoto(Store.PhotoRow(0, Telemetry.id(), kind, value, Telemetry.now(), fix?.first, fix?.second, shrunk.path, false, null))
        }
    }
}

@Composable
private fun ValueDialog(kind: String, onCancel: () -> Unit, onSave: (String) -> Unit) {
    var value by remember { mutableStateOf("") }
    val odo = kind.endsWith("odo")
    AlertDialog(
        onDismissRequest = onCancel,
        title = { Text(if (odo) "Odometer reading (km)" else "Fuel level") },
        text = {
            if (odo) {
                OutlinedTextField(value, { value = it.filter { c -> c.isDigit() || c == '.' } }, singleLine = true,
                    keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Decimal), label = { Text("km as on the dashboard") })
            } else {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    FUEL.forEach { FilterChip(selected = value == it, onClick = { value = it }, label = { Text(it) }) }
                }
            }
        },
        confirmButton = { TextButton(enabled = value.isNotEmpty(), onClick = { onSave(value) }) { Text("Save") } },
        dismissButton = { TextButton(onClick = onCancel) { Text("Cancel") } },
    )
}

@Composable
private fun RouteCard(prefs: Prefs, tick: Int) {
    if (!prefs.shiftOpen) return
    val ctx = LocalContext.current
    tick.let { _ -> }
    val today = runCatching { Json.parseToJsonElement(prefs.today).jsonObject }.getOrNull()
    val stops = (today?.get("route_stops") as? JsonArray)?.map { it.jsonObject }.orEmpty()
    val confirmed = remember { mutableStateOf(setOf<Long>()) }
    Section("Today's route") {
        if (stops.isEmpty()) Text("No route given for this shift. Tracking still runs.", fontSize = 13.sp)
        stops.forEach { s ->
            val id = s["id"]!!.jsonPrimitive.long
            val name = s["name"]!!.jsonPrimitive.content
            val lat = s["lat"]!!.jsonPrimitive.double
            val lng = s["lng"]!!.jsonPrimitive.double
            Card(colors = CardDefaults.cardColors(containerColor = Color.White), modifier = Modifier.fillMaxWidth()) {
                Column(Modifier.padding(8.dp)) {
                    Text("${s["seq"]?.jsonPrimitive?.contentOrNull}. $name", fontWeight = FontWeight.SemiBold)
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        OutlinedButton(onClick = {
                            val uri = Uri.parse("https://www.google.com/maps/dir/?api=1&destination=$lat,$lng&travelmode=driving")
                            ctx.startActivity(Intent(Intent.ACTION_VIEW, uri))
                        }) { Text("Open in Maps") }
                        if (id in confirmed.value) Text("✓ arrived", Modifier.align(Alignment.CenterVertically))
                        else Button(onClick = {
                            val fix = lastKnown(ctx)
                            Store.get(ctx).enqueue("event", ShiftControl.event("checkpoint_confirm", buildJsonObject {
                                put("route_stop_id", id)
                                fix?.let { put("lat", it.first); put("lng", it.second) }
                            }).toString())
                            confirmed.value = confirmed.value + id
                        }) { Text("Arrived") }
                    }
                }
            }
        }
    }
}

@Composable
private fun ReasonDialog(since: Long, close: () -> Unit) {
    val ctx = LocalContext.current
    var note by remember { mutableStateOf("") }
    var reason by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = close,
        title = { Text("Why are you stopped?") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
                FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    REASONS.forEach { FilterChip(selected = reason == it, onClick = { reason = it }, label = { Text(it) }) }
                }
                OutlinedTextField(note, { note = it }, label = { Text("Note (optional)") })
            }
        },
        confirmButton = {
            TextButton(enabled = reason.isNotEmpty(), onClick = {
                Store.get(ctx).enqueue("event", ShiftControl.event("stop_reason", buildJsonObject {
                    put("reason", reason)
                    put("note", note)
                    put("since", Instant.ofEpochMilli(since).toString())
                }).toString())
                close()
            }) { Text("Send") }
        },
        dismissButton = { TextButton(onClick = close) { Text("Later") } },
    )
}

@Composable
private fun SettingsCard(prefs: Prefs, reset: () -> Unit) {
    var open by remember { mutableStateOf(false) }
    TextButton(onClick = { open = !open }) { Text(if (open) "Hide connection" else "Connection…", color = Color.Gray) }
    if (open) Section("Connection") {
        Text("Server: ${prefs.serverUrl}", fontSize = 13.sp)
        Text("App ${BuildConfig.VERSION_NAME}", fontSize = 13.sp)
        if (!prefs.shiftOpen) OutlinedButton(onClick = { prefs.deviceKey = ""; reset() }) { Text("Change server / key") }
        else Text("End the shift to change the connection.", fontSize = 12.sp, color = Color.Gray)
    }
}

@Composable
private fun Section(title: String, bg: Color = Color(0xFFF7F8FA), content: @Composable () -> Unit) {
    Card(colors = CardDefaults.cardColors(containerColor = bg), modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text(title, fontWeight = FontWeight.Bold, fontSize = 16.sp)
            content()
        }
    }
    Spacer(Modifier.padding(0.dp))
}

private fun fmt(iso: String, zone: ZoneId): String =
    runCatching { DateTimeFormatter.ofPattern("HH:mm").withZone(zone).format(Instant.parse(iso)) }.getOrDefault("?")

@SuppressLint("MissingPermission")
private fun lastKnown(ctx: android.content.Context): Pair<Double, Double>? {
    val lm = ctx.getSystemService(android.location.LocationManager::class.java)
    return runCatching {
        (lm.getLastKnownLocation(android.location.LocationManager.GPS_PROVIDER)
            ?: lm.getLastKnownLocation(android.location.LocationManager.NETWORK_PROVIDER))?.let { it.latitude to it.longitude }
    }.getOrNull()
}

@Suppress("unused")
private fun JsonObject.str(k: String) = this[k]?.jsonPrimitive?.contentOrNull
