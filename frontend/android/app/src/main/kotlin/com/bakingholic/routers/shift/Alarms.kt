package com.bakingholic.routers.shift

import android.app.AlarmManager
import android.app.PendingIntent
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.os.Build
import com.bakingholic.routers.core.Schedule
import com.bakingholic.routers.core.Store
import com.bakingholic.routers.settings.Prefs
import java.time.ZonedDateTime

/** Exact alarms: one at the start of operations, one at the end, and a 15-minute watchdog that
 *  restarts tracking if it died. An exact alarm may start a foreground service from the
 *  background. */
object Alarms {
    /** Exact alarms need a grant from Android 12 (API 31); before that they are always allowed. */
    fun canExact(am: AlarmManager): Boolean = Build.VERSION.SDK_INT < 31 || am.canScheduleExactAlarms()

    private const val WATCHDOG_MS = 15 * 60_000L

    fun schedule(ctx: Context) {
        val prefs = Prefs(ctx)
        val am = ctx.getSystemService(Context.ALARM_SERVICE) as AlarmManager
        val zone = ShiftControl.zone(prefs)
        val now = ZonedDateTime.now(zone)
        set(am, ctx, 1, "start", Schedule.next(now, prefs.opsStart, zone).toInstant().toEpochMilli())
        set(am, ctx, 2, "end", Schedule.next(now, prefs.opsEnd, zone).toInstant().toEpochMilli())
        set(am, ctx, 3, "watchdog", System.currentTimeMillis() + WATCHDOG_MS)
    }

    private fun set(am: AlarmManager, ctx: Context, code: Int, what: String, at: Long) {
        val pi = PendingIntent.getBroadcast(
            ctx, code, Intent(ctx, AlarmReceiver::class.java).putExtra("what", what),
            PendingIntent.FLAG_UPDATE_CURRENT or PendingIntent.FLAG_IMMUTABLE,
        )
        if (canExact(am)) am.setExactAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
        else am.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, at, pi)
    }
}

class AlarmReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        ShiftControl.check(context, "alarm_" + (intent.getStringExtra("what") ?: "?"))
    }
}

class BootReceiver : BroadcastReceiver() {
    override fun onReceive(context: Context, intent: Intent) {
        val store = Store.get(context)
        when (intent.action) {
            Intent.ACTION_SHUTDOWN -> store.enqueue("event", ShiftControl.event("shutdown").toString())
            Intent.ACTION_BOOT_COMPLETED -> {
                store.enqueue("event", ShiftControl.event("boot").toString())
                ShiftControl.check(context, "boot")
            }
            else -> ShiftControl.check(context, "updated")
        }
    }
}
