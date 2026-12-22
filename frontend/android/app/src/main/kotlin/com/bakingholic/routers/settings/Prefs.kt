package com.bakingholic.routers.settings

import android.content.Context
import android.content.SharedPreferences
import androidx.core.content.edit
import com.bakingholic.routers.BuildConfig
import com.bakingholic.routers.enroll.DeviceAccess

/** Settings and the local shift state. SharedPreferences: read synchronously from the service,
 *  the alarm receivers and the UI. */
class Prefs(context: Context) {
    private val sp: SharedPreferences =
        context.applicationContext.getSharedPreferences("routers", Context.MODE_PRIVATE)

    var serverUrl: String
        get() = sp.getString("server", BuildConfig.DEFAULT_SERVER) ?: ""
        set(v) = sp.edit { putString("server", v.trim().trimEnd('/')) }
    var deviceKey: String
        get() = sp.getString("key", "") ?: ""
        set(v) = sp.edit { putString("key", v.trim()) }
    val configured: Boolean get() = serverUrl.isNotBlank() && deviceKey.isNotBlank()

    /** Cloudflare Access service token (E7), from the server; empty on the LAN. */
    var accessClientId: String
        get() = sp.getString("access_id", "") ?: ""
        set(v) = sp.edit { putString("access_id", v) }
    var accessClientSecret: String
        get() = sp.getString("access_secret", "") ?: ""
        set(v) = sp.edit { putString("access_secret", v) }
    val access: DeviceAccess? get() = DeviceAccess.of(accessClientId, accessClientSecret)

    /** The LAN address app updates come from (`updates_address` in /today, plan T4.1, P-9);
     *  empty: the phone's own server. */
    var updatesAddress: String
        get() = sp.getString("updates_address", "") ?: ""
        set(v) = sp.edit { putString("updates_address", v.trim().trimEnd('/')) }
    val updateAddress: String get() = updatesAddress.ifBlank { serverUrl }

    /** Applies an answer's `access` field (enroll, /today). */
    fun apply(update: DeviceAccess.Update) {
        when (update) {
            DeviceAccess.Update.Keep -> Unit
            DeviceAccess.Update.Clear -> { accessClientId = ""; accessClientSecret = "" }
            is DeviceAccess.Update.Set -> { accessClientId = update.access.clientId; accessClientSecret = update.access.clientSecret }
        }
    }

    // Operations window (from the server's /today; defaults until the first sync).
    var opsStart: String
        get() = sp.getString("ops_start", "08:00") ?: "08:00"
        set(v) = sp.edit { putString("ops_start", v) }
    var opsEnd: String
        get() = sp.getString("ops_end", "21:00") ?: "21:00"
        set(v) = sp.edit { putString("ops_end", v) }
    var opsTz: String
        get() = sp.getString("ops_tz", "Asia/Jakarta") ?: "Asia/Jakarta"
        set(v) = sp.edit { putString("ops_tz", v) }

    /** The shift as the phone sees it. Open from "start" until "end", even while offline. */
    var shiftOpen: Boolean
        get() = sp.getBoolean("shift_open", false)
        set(v) = sp.edit { putBoolean("shift_open", v) }
    var shiftStartedAt: String
        get() = sp.getString("shift_started", "") ?: ""
        set(v) = sp.edit { putString("shift_started", v) }
    var shiftAuto: Boolean
        get() = sp.getBoolean("shift_auto", false)
        set(v) = sp.edit { putBoolean("shift_auto", v) }
    var shiftServerId: Long
        get() = sp.getLong("shift_id", 0)
        set(v) = sp.edit { putLong("shift_id", v) }
    /** The server has not yet heard about the start / end. */
    var startPending: Boolean
        get() = sp.getBoolean("start_pending", false)
        set(v) = sp.edit { putBoolean("start_pending", v) }
    var endPending: String
        get() = sp.getString("end_pending", "") ?: ""
        set(v) = sp.edit { putString("end_pending", v) }
    /** Local date (ops time zone) of the last automatic start: once a day only. */
    var lastAutoDay: String
        get() = sp.getString("last_auto_day", "") ?: ""
        set(v) = sp.edit { putString("last_auto_day", v) }
    /** Local date the driver ended the shift by hand: no automatic start again that day. */
    var manualEndDay: String
        get() = sp.getString("manual_end_day", "") ?: ""
        set(v) = sp.edit { putString("manual_end_day", v) }

    /** Last /today answer (route, places, photos done), as JSON. */
    var today: String
        get() = sp.getString("today", "") ?: ""
        set(v) = sp.edit { putString("today", v) }
    var lastSyncAt: Long
        get() = sp.getLong("last_sync", 0)
        set(v) = sp.edit { putLong("last_sync", v) }
    var lastError: String
        get() = sp.getString("last_error", "") ?: ""
        set(v) = sp.edit { putString("last_error", v) }
}
