package com.bakingholic.routers.tracker

import android.Manifest
import android.content.Context
import android.content.Intent
import android.content.IntentFilter
import android.content.pm.PackageManager
import android.location.LocationManager
import android.net.ConnectivityManager
import android.net.NetworkCapabilities
import android.os.BatteryManager
import android.os.PowerManager
import android.os.SystemClock
import android.provider.Settings
import androidx.core.content.ContextCompat
import com.bakingholic.routers.BuildConfig
import java.time.Instant
import java.util.UUID
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put

/** Phone health for the heartbeat. */
object Telemetry {
    fun now(): String = Instant.now().toString()
    fun id(): String = UUID.randomUUID().toString()

    fun gpsEnabled(ctx: Context): Boolean =
        (ctx.getSystemService(Context.LOCATION_SERVICE) as LocationManager).isProviderEnabled(LocationManager.GPS_PROVIDER)

    fun locationPermission(ctx: Context): String {
        fun has(p: String) = ContextCompat.checkSelfPermission(ctx, p) == PackageManager.PERMISSION_GRANTED
        return when {
            !has(Manifest.permission.ACCESS_FINE_LOCATION) -> "none"
            !has(Manifest.permission.ACCESS_BACKGROUND_LOCATION) -> "foreground"
            else -> "always"
        }
    }

    fun ignoringBatteryOptimizations(ctx: Context): Boolean =
        (ctx.getSystemService(Context.POWER_SERVICE) as PowerManager).isIgnoringBatteryOptimizations(ctx.packageName)

    fun network(ctx: Context): String {
        val cm = ctx.getSystemService(Context.CONNECTIVITY_SERVICE) as ConnectivityManager
        val caps = cm.getNetworkCapabilities(cm.activeNetwork) ?: return "none"
        return when {
            caps.hasTransport(NetworkCapabilities.TRANSPORT_WIFI) -> "wifi"
            caps.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR) -> "mobile"
            else -> "other"
        }
    }

    fun heartbeat(ctx: Context, pending: Int, lastFixAgeS: Long?): JsonObject {
        val battery = ctx.registerReceiver(null, IntentFilter(Intent.ACTION_BATTERY_CHANGED))
        val level = battery?.let {
            val l = it.getIntExtra(BatteryManager.EXTRA_LEVEL, -1)
            val s = it.getIntExtra(BatteryManager.EXTRA_SCALE, -1)
            if (l >= 0 && s > 0) l * 100 / s else null
        }
        val plugged = (battery?.getIntExtra(BatteryManager.EXTRA_PLUGGED, 0) ?: 0) != 0
        val airplane = Settings.Global.getInt(ctx.contentResolver, Settings.Global.AIRPLANE_MODE_ON, 0) == 1
        return buildJsonObject {
            put("client_id", id())
            put("t", now())
            level?.let { put("battery", it) }
            put("charging", plugged)
            put("gps_enabled", gpsEnabled(ctx))
            put("location_permission", locationPermission(ctx))
            put("network", network(ctx))
            put("airplane", airplane)
            put("uptime_s", SystemClock.elapsedRealtime() / 1000)
            put("app_version", BuildConfig.VERSION_NAME)
            put("pending", pending)
            lastFixAgeS?.let { put("last_fix_age_s", it) }
        }
    }
}
