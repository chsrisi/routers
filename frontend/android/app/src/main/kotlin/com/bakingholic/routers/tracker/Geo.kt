package com.bakingholic.routers.tracker

import kotlin.math.asin
import kotlin.math.cos
import kotlin.math.sin
import kotlin.math.sqrt

object Geo {
    fun distanceM(lat1: Double, lng1: Double, lat2: Double, lng2: Double): Double {
        val p1 = Math.toRadians(lat1)
        val p2 = Math.toRadians(lat2)
        val dp = p2 - p1
        val dl = Math.toRadians(lng2 - lng1)
        val a = sin(dp / 2) * sin(dp / 2) + cos(p1) * cos(p2) * sin(dl / 2) * sin(dl / 2)
        return 2 * 6_371_000.0 * asin(sqrt(a))
    }
}

data class Circle(val name: String, val lat: Double, val lng: Double, val radiusM: Double)

/** Which fixes to keep: every 10 s while moving, else when moved 20 m or a minute passed. */
class Sampler(private val movingEveryMs: Long = 10_000, private val stillEveryMs: Long = 60_000, private val minMoveM: Double = 20.0) {
    private var has = false
    private var lastT = 0L
    private var lastLat = 0.0
    private var lastLng = 0.0

    fun keep(tMs: Long, lat: Double, lng: Double, speedMs: Float?): Boolean {
        if (!has) return take(tMs, lat, lng)
        val dt = tMs - lastT
        if (dt <= 0) return false
        val moved = Geo.distanceM(lastLat, lastLng, lat, lng)
        val moving = (speedMs ?: 0f) > 2f || moved > minMoveM
        return if ((moving && dt >= movingEveryMs) || dt >= stillEveryMs) take(tMs, lat, lng) else false
    }

    private fun take(t: Long, lat: Double, lng: Double): Boolean {
        has = true; lastT = t; lastLat = lat; lastLng = lng
        return true
    }
}

/** On-phone stop detection, only to ask the driver for a reason while the stop happens.
 *  The server decides what is flagged. */
class StopWatcher(private val radiusM: Double = 60.0, private val askAfterMs: Long = 8 * 60_000L) {
    private var anchored = false
    private var anchorLat = 0.0
    private var anchorLng = 0.0
    var since = 0L
        private set
    private var asked = false

    /** Returns true once per stop, when the driver should be asked. */
    fun update(tMs: Long, lat: Double, lng: Double, known: List<Circle>): Boolean {
        if (!anchored || Geo.distanceM(anchorLat, anchorLng, lat, lng) > radiusM) {
            anchored = true; anchorLat = lat; anchorLng = lng; since = tMs; asked = false
            return false
        }
        if (asked || tMs - since < askAfterMs) return false
        if (known.any { Geo.distanceM(it.lat, it.lng, lat, lng) <= it.radiusM + 20 }) return false
        asked = true
        return true
    }
}
