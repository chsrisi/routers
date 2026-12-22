package com.bakingholic.routers.shift

import android.content.Context
import android.content.Intent
import androidx.core.content.ContextCompat
import com.bakingholic.routers.core.Schedule
import com.bakingholic.routers.core.Store
import com.bakingholic.routers.settings.Prefs
import com.bakingholic.routers.tracker.Telemetry
import com.bakingholic.routers.tracker.TrackerService
import java.time.ZoneId
import java.time.ZonedDateTime
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/** Opening and closing the shift on the phone. The phone's state is the truth for tracking;
 *  the server is told as soon as it can be (startPending / endPending). */
object ShiftControl {
    fun zone(prefs: Prefs): ZoneId = runCatching { ZoneId.of(prefs.opsTz) }.getOrDefault(ZoneId.of("Asia/Jakarta"))
    fun localDay(prefs: Prefs): String = ZonedDateTime.now(zone(prefs)).toLocalDate().toString()

    fun event(kind: String, detail: JsonObject = JsonObject(emptyMap())) = buildJsonObject {
        put("client_id", Telemetry.id())
        put("t", Telemetry.now())
        put("kind", kind)
        put("detail", detail)
    }

    fun start(ctx: Context, auto: Boolean, reason: String) {
        val prefs = Prefs(ctx)
        if (!prefs.shiftOpen) {
            prefs.shiftOpen = true
            prefs.shiftAuto = auto
            prefs.shiftStartedAt = Telemetry.now()
            prefs.shiftServerId = 0
            prefs.startPending = true
            if (auto) prefs.lastAutoDay = localDay(prefs)
            Store.get(ctx).enqueue("event", event("shift_start", buildJsonObject { put("auto", auto); put("reason", reason) }).toString())
        }
        startService(ctx, reason)
    }

    fun end(ctx: Context, auto: Boolean) {
        val prefs = Prefs(ctx)
        if (!prefs.shiftOpen) return
        Store.get(ctx).enqueue("event", event("shift_end", buildJsonObject { put("auto", auto) }).toString())
        prefs.shiftOpen = false
        prefs.endPending = Telemetry.now() + "|" + auto
        if (!auto) prefs.manualEndDay = localDay(prefs)
        // The service flushes the queue and tells the server, then stops.
        startService(ctx, "end")
    }

    fun startService(ctx: Context, reason: String) {
        val i = Intent(ctx, TrackerService::class.java).putExtra(TrackerService.EXTRA_REASON, reason)
        runCatching { ContextCompat.startForegroundService(ctx, i) }
            .onFailure {
                Store.get(ctx).enqueue("event", event("service_start_failed", buildJsonObject { put("error", it.toString().take(200)) }).toString())
            }
    }

    /** Called by every alarm and at boot: auto start in the window, restart a dead service,
     *  auto end after the window. */
    fun check(ctx: Context, why: String) {
        val prefs = Prefs(ctx)
        if (!prefs.configured) return
        val now = ZonedDateTime.now(zone(prefs))
        when {
            prefs.shiftOpen && why == "alarm_end" -> end(ctx, auto = true)
            prefs.shiftOpen && prefs.shiftAuto && !Schedule.inWindow(now, prefs.opsStart, prefs.opsEnd) -> end(ctx, auto = true)
            prefs.shiftOpen && !TrackerService.running -> {
                Store.get(ctx).enqueue("event", event("service_restart", buildJsonObject { put("by", why) }).toString())
                startService(ctx, why)
            }
            Schedule.shouldAutoStart(now, prefs.opsStart, prefs.opsEnd, prefs.shiftOpen, prefs.lastAutoDay, prefs.manualEndDay) ->
                start(ctx, auto = true, reason = why)
            // Shift over but something still waits to upload (end, last points, photos): the
            // service flushes and stops.
            !prefs.shiftOpen && !TrackerService.running && (prefs.endPending.isNotEmpty() || Store.get(ctx).pending() > 0) ->
                startService(ctx, "flush")
        }
        Alarms.schedule(ctx)
    }
}
