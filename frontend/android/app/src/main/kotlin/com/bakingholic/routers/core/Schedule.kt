package com.bakingholic.routers.core

import java.time.LocalTime
import java.time.ZoneId
import java.time.ZonedDateTime

/** The operations window in the operations' time zone. Pure, so it is unit-tested. */
object Schedule {
    fun parse(hhmm: String): LocalTime = runCatching { LocalTime.parse(hhmm) }.getOrDefault(LocalTime.of(8, 0))

    fun inWindow(now: ZonedDateTime, start: String, end: String): Boolean {
        val t = now.toLocalTime()
        return !t.isBefore(parse(start)) && t.isBefore(parse(end))
    }

    /** Next time-of-day `hhmm` strictly after now, in zone. */
    fun next(now: ZonedDateTime, hhmm: String, zone: ZoneId): ZonedDateTime {
        val local = now.withZoneSameInstant(zone)
        var at = local.with(parse(hhmm)).withSecond(0).withNano(0)
        if (!at.isAfter(local)) at = at.plusDays(1)
        return at
    }

    /** Should the phone open a shift on its own now? Once a day, inside the window, unless the
     *  driver already ended one by hand today or one is open. */
    fun shouldAutoStart(now: ZonedDateTime, start: String, end: String, shiftOpen: Boolean, lastAutoDay: String, manualEndDay: String): Boolean {
        val day = now.toLocalDate().toString()
        return !shiftOpen && inWindow(now, start, end) && lastAutoDay != day && manualEndDay != day
    }
}
