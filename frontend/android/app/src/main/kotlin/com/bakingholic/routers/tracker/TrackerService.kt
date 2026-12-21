package com.bakingholic.routers.tracker

import android.annotation.SuppressLint
import android.app.Notification
import android.app.NotificationManager
import android.app.PendingIntent
import android.app.Service
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.ServiceInfo
import android.location.Location
import android.location.LocationListener
import android.location.LocationManager
import android.os.Build
import android.os.IBinder
import android.os.Looper
import android.os.PowerManager
import androidx.core.app.NotificationCompat
import androidx.core.app.ServiceCompat
import com.bakingholic.routers.enroll.DeviceAccess
import com.bakingholic.routers.MainActivity
import com.bakingholic.routers.R
import com.bakingholic.routers.RoutersApp
import com.bakingholic.routers.core.Store
import com.bakingholic.routers.net.Api
import com.bakingholic.routers.net.ApiException
import com.bakingholic.routers.settings.Prefs
import com.bakingholic.routers.shift.Alarms
import com.bakingholic.routers.shift.ShiftControl
import java.time.Instant
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive
import kotlinx.coroutines.launch
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.double
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.long
import kotlinx.serialization.json.put
import kotlinx.serialization.json.putJsonArray

/**
 * The tracker: a location foreground service that runs for the whole shift. Its permanent
 * notification is also the driver's notice that tracking is on.
 *
 * - GPS fixes (platform LocationManager), thinned by [Sampler], into the [Store] queue
 * - a heartbeat every minute, even without a fix (so a gap means the app was not running)
 * - GPS on/off events, mock-location detection
 * - uploads the queue every 20 s and photos when possible; refreshes /today every 2 min
 * - asks the driver for a reason when the van stands still away from known places
 */
class TrackerService : Service() {
    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private lateinit var prefs: Prefs
    private lateinit var store: Store
    private lateinit var api: Api
    private val sampler = Sampler()
    private val stopWatcher = StopWatcher()
    private var lastFix: Location? = null
    private var lastFixAt = 0L
    private var stopping = false
    private var wakeLock: PowerManager.WakeLock? = null
    private var mockReported = false

    private val listener = LocationListener { onFix(it) }

    private val gpsReceiver = object : BroadcastReceiver() {
        private var last: Boolean? = null
        override fun onReceive(context: Context, intent: Intent) {
            val on = Telemetry.gpsEnabled(context)
            if (on != last) {
                last = on
                store.enqueue("event", ShiftControl.event(if (on) "gps_on" else "gps_off").toString())
                updateNotification()
            }
        }
    }

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onCreate() {
        super.onCreate()
        prefs = Prefs(this)
        store = Store.get(this)
        api = Api(prefs)
        running = true
    }

    @SuppressLint("MissingPermission")
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        val reason = intent?.getStringExtra(EXTRA_REASON) ?: "system_restart"
        ServiceCompat.startForeground(
            this, NOTIFICATION_ID, notification(),
            ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION,
        )
        if (!prefs.shiftOpen) {
            // Asked to end (or nothing to do): flush, tell the server, stop.
            scope.launch {
                flush()
                stopping = true
                stopSelf()
            }
            return START_NOT_STICKY
        }
        if (!started) {
            started = true
            store.enqueue("event", ShiftControl.event("service_start", buildJsonObject { put("reason", reason) }).toString())
            startLocation()
            registerReceiver(gpsReceiver, IntentFilter(LocationManager.PROVIDERS_CHANGED_ACTION))
            wakeLock = (getSystemService(POWER_SERVICE) as PowerManager)
                .newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "routers:tracker").apply { acquire(14 * 60 * 60_000L) }
            loops()
        }
        Alarms.schedule(this)
        return START_STICKY
    }

    private var started = false

    @SuppressLint("MissingPermission")
    private fun startLocation() {
        val lm = getSystemService(LOCATION_SERVICE) as LocationManager
        runCatching {
            lm.requestLocationUpdates(LocationManager.GPS_PROVIDER, 5_000L, 0f, listener, Looper.getMainLooper())
        }.onFailure { store.enqueue("event", ShiftControl.event("location_error", buildJsonObject { put("error", it.toString().take(200)) }).toString()) }
        // Network fixes only fill in when GPS has nothing (indoors, garages).
        runCatching {
            lm.requestLocationUpdates(LocationManager.NETWORK_PROVIDER, 30_000L, 0f, listener, Looper.getMainLooper())
        }
    }

    private fun onFix(loc: Location) {
        val now = System.currentTimeMillis()
        val isGps = loc.provider == LocationManager.GPS_PROVIDER
        if (!isGps && now - lastFixAt < 60_000 && lastFix?.provider == LocationManager.GPS_PROVIDER) return
        val mock = if (Build.VERSION.SDK_INT >= 31) loc.isMock else @Suppress("DEPRECATION") loc.isFromMockProvider
        if (mock && !mockReported) {
            mockReported = true
            store.enqueue("event", ShiftControl.event("mock_location").toString())
        }
        lastFix = loc
        lastFixAt = now
        if (!sampler.keep(loc.time, loc.latitude, loc.longitude, if (loc.hasSpeed()) loc.speed else null)) return
        store.enqueue("point", buildJsonObject {
            put("client_id", Telemetry.id())
            put("t", Instant.ofEpochMilli(loc.time).toString())
            put("lat", loc.latitude)
            put("lng", loc.longitude)
            if (loc.hasAccuracy()) put("accuracy", loc.accuracy)
            if (loc.hasSpeed()) put("speed", loc.speed)
            if (loc.hasBearing()) put("bearing", loc.bearing)
            if (loc.hasAltitude()) put("altitude", loc.altitude)
            put("provider", loc.provider ?: "?")
            put("is_mock", mock)
        }.toString())
        if (stopWatcher.update(loc.time, loc.latitude, loc.longitude, knownCircles())) askReason(stopWatcher.since)
    }

    private fun loops() {
        scope.launch {
            while (isActive) {
                val age = if (lastFixAt > 0) (System.currentTimeMillis() - lastFixAt) / 1000 else null
                store.enqueue("hb", Telemetry.heartbeat(this@TrackerService, store.pending(), age).toString())
                updateNotification()
                delay(60_000)
            }
        }
        scope.launch {
            var n = 0
            while (isActive) {
                flush()
                if (n++ % 6 == 0) syncToday(this@TrackerService)
                delay(20_000)
            }
        }
    }

    /** Send the start/end, the queue and the photos. Stops at the first network error. */
    private fun flush() {
        try {
            if (prefs.startPending && prefs.shiftStartedAt.isNotEmpty()) {
                val today = api.shiftStart(prefs.shiftStartedAt, prefs.shiftAuto)
                saveToday(this, today)
                prefs.startPending = false
            }
            while (true) {
                val items = store.peek(300)
                if (items.isEmpty()) break
                val body = buildJsonObject {
                    putJsonArray("points") { items.filter { it.type == "point" }.forEach { add(Json.parseToJsonElement(it.json)) } }
                    putJsonArray("heartbeats") { items.filter { it.type == "hb" }.forEach { add(Json.parseToJsonElement(it.json)) } }
                    putJsonArray("events") { items.filter { it.type == "event" }.forEach { add(Json.parseToJsonElement(it.json)) } }
                }
                api.post("/api/device/ingest", body)
                store.delete(items.map { it.id })
                if (items.size < 300) break
            }
            for (p in store.photos(unsentOnly = true)) {
                try {
                    api.photo(p)
                    store.markPhoto(p.id, true, null)
                } catch (e: ApiException) {
                    // 4xx is permanent (e.g. no shift at that time): keep it visible, stop retrying.
                    if (e.code in 400..499) store.markPhoto(p.id, true, "rejected: ${e.code}") else throw e
                }
            }
            val end = prefs.endPending
            if (end.isNotEmpty()) {
                val (t, auto) = end.split("|")
                saveToday(this, api.shiftEnd(t, auto.toBoolean()))
                prefs.endPending = ""
            }
            prefs.lastError = ""
        } catch (e: Exception) {
            prefs.lastError = e.message?.take(200) ?: e.toString()
        }
    }

    private fun knownCircles(): List<Circle> = todayCircles(prefs)

    private fun askReason(since: Long) {
        val open = PendingIntent.getActivity(
            this, 7,
            Intent(this, MainActivity::class.java).putExtra(MainActivity.EXTRA_STOP_SINCE, since)
                .addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP or Intent.FLAG_ACTIVITY_CLEAR_TOP),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        val n = NotificationCompat.Builder(this, RoutersApp.CHANNEL_ASK)
            .setSmallIcon(R.drawable.ic_launcher)
            .setContentTitle("Stopped for a while")
            .setContentText("Tap to say why (traffic, fuel, meal, …)")
            .setContentIntent(open)
            .setAutoCancel(true)
            .setPriority(NotificationCompat.PRIORITY_HIGH)
            .build()
        (getSystemService(NOTIFICATION_SERVICE) as NotificationManager).notify(ASK_ID, n)
    }

    private fun notification(): Notification {
        val open = PendingIntent.getActivity(this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE)
        val gps = if (Telemetry.gpsEnabled(this)) "" else " · GPS IS OFF"
        val pending = runCatching { store.pending() }.getOrDefault(0)
        return NotificationCompat.Builder(this, RoutersApp.CHANNEL_TRACKING)
            .setSmallIcon(R.drawable.ic_launcher)
            .setContentTitle("Shift tracking is on")
            .setContentText("Location is recorded for this shift$gps" + if (pending > 50) " · $pending waiting to upload" else "")
            .setOngoing(true)
            .setContentIntent(open)
            .setForegroundServiceBehavior(NotificationCompat.FOREGROUND_SERVICE_IMMEDIATE)
            .build()
    }

    private fun updateNotification() {
        (getSystemService(NOTIFICATION_SERVICE) as NotificationManager).notify(NOTIFICATION_ID, notification())
    }

    override fun onDestroy() {
        running = false
        (getSystemService(LOCATION_SERVICE) as LocationManager).removeUpdates(listener)
        runCatching { unregisterReceiver(gpsReceiver) }
        if (started) {
            // Recorded either way; the server flags a stop that was not the end of the shift.
            store.enqueue("event", ShiftControl.event("service_stop", buildJsonObject { put("shift_end", !prefs.shiftOpen) }).toString())
        }
        wakeLock?.takeIf { it.isHeld }?.release()
        scope.cancel()
        if (prefs.shiftOpen && !stopping) ShiftControl.check(this, "service_destroyed")
        super.onDestroy()
    }

    companion object {
        const val EXTRA_REASON = "reason"
        private const val NOTIFICATION_ID = 1
        private const val ASK_ID = 2

        @Volatile var running = false

        fun saveToday(ctx: Context, today: JsonObject) {
            val prefs = Prefs(ctx)
            prefs.today = today.toString()
            prefs.apply(DeviceAccess.update(today)) // a rotated Access token (E7)
            if ("updates_address" in today) {
                prefs.updatesAddress = (today["updates_address"] as? JsonPrimitive)?.contentOrNull ?: ""
            }
            prefs.lastSyncAt = System.currentTimeMillis()
            today["ops"]?.jsonObject?.let { ops ->
                ops["start"]?.jsonPrimitive?.content?.let { prefs.opsStart = it }
                ops["end"]?.jsonPrimitive?.content?.let { prefs.opsEnd = it }
                ops["tz"]?.jsonPrimitive?.content?.let { prefs.opsTz = it }
            }
            val shift = today["shift"]
            if (shift is JsonObject) {
                prefs.shiftServerId = shift["id"]!!.jsonPrimitive.long
            } else if (prefs.shiftOpen && !prefs.startPending) {
                // The server closed it (end of operations, or from the console): follow it.
                prefs.shiftOpen = false
                prefs.shiftServerId = 0
            }
        }

        fun syncToday(ctx: Context) {
            val prefs = Prefs(ctx)
            if (!prefs.configured) return
            try {
                saveToday(ctx, Api(prefs).today())
                prefs.lastError = ""
                if (!prefs.shiftOpen) ctx.stopService(Intent(ctx, TrackerService::class.java))
            } catch (e: Exception) {
                prefs.lastError = e.message?.take(200) ?: e.toString()
            }
        }

        fun todayCircles(prefs: Prefs): List<Circle> {
            val today = runCatching { Json.parseToJsonElement(prefs.today).jsonObject }.getOrNull() ?: return emptyList()
            fun circles(key: String) = (today[key] as? JsonArray)?.map {
                val o = it.jsonObject
                Circle(
                    o["name"]!!.jsonPrimitive.content, o["lat"]!!.jsonPrimitive.double, o["lng"]!!.jsonPrimitive.double,
                    o["radius_m"]!!.jsonPrimitive.double,
                )
            } ?: emptyList()
            return circles("places") + circles("route_stops")
        }
    }
}
