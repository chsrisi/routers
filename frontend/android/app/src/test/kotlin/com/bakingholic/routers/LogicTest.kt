package com.bakingholic.routers

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test
import java.time.ZoneId
import java.time.ZonedDateTime

class ScheduleTest {
    private val jkt = ZoneId.of("Asia/Jakarta")
    private fun at(h: Int, m: Int) = ZonedDateTime.of(2026, 12, 20, h, m, 0, 0, jkt)

    @Test fun window() {
        assertFalse(Schedule.inWindow(at(7, 59), "08:00", "21:00"))
        assertTrue(Schedule.inWindow(at(8, 0), "08:00", "21:00"))
        assertFalse(Schedule.inWindow(at(21, 0), "08:00", "21:00"))
    }

    @Test fun nextIsTomorrowOncePassed() {
        assertEquals(at(8, 0), Schedule.next(at(7, 0), "08:00", jkt))
        assertEquals(at(8, 0).plusDays(1), Schedule.next(at(8, 0), "08:00", jkt))
    }

    @Test fun autoStartOncePerDayAndNotAfterManualEnd() {
        assertTrue(Schedule.shouldAutoStart(at(8, 0), "08:00", "21:00", false, "", ""))
        assertTrue(Schedule.shouldAutoStart(at(10, 0), "08:00", "21:00", false, "2026-12-19", "")) // phone was off at 8
        assertFalse(Schedule.shouldAutoStart(at(9, 0), "08:00", "21:00", false, "2026-12-20", ""))
        assertFalse(Schedule.shouldAutoStart(at(9, 0), "08:00", "21:00", false, "", "2026-12-20"))
        assertFalse(Schedule.shouldAutoStart(at(9, 0), "08:00", "21:00", true, "", ""))
        assertFalse(Schedule.shouldAutoStart(at(22, 0), "08:00", "21:00", false, "", ""))
    }
}

class SamplerTest {
    @Test fun stillEveryMinuteMovingEveryTenSeconds() {
        val s = Sampler()
        assertTrue(s.keep(0, -6.2, 106.8, 0f))
        assertFalse(s.keep(30_000, -6.2, 106.8, 0f))
        assertTrue(s.keep(60_000, -6.2, 106.8, 0f))
        assertFalse(s.keep(65_000, -6.2005, 106.8, 10f))
        assertTrue(s.keep(70_000, -6.2005, 106.8, 10f))
    }
}

class StopWatcherTest {
    @Test fun asksOnceAfterEightMinutesAwayFromKnownPlaces() {
        val w = StopWatcher()
        val min = 60_000L
        assertFalse(w.update(0, -6.25, 106.85, emptyList()))
        assertFalse(w.update(7 * min, -6.25, 106.85, emptyList()))
        assertTrue(w.update(8 * min, -6.2501, 106.85, emptyList()))
        assertFalse(w.update(9 * min, -6.25, 106.85, emptyList()))
        // moved on, stopped again near a known place: no question
        val depot = Circle("Depot", -6.2, 106.8, 100.0)
        assertFalse(w.update(10 * min, -6.2, 106.8, listOf(depot)))
        assertFalse(w.update(20 * min, -6.2, 106.8, listOf(depot)))
    }

    @Test fun distance() {
        val d = Geo.distanceM(-6.2, 106.8, -6.21, 106.8)
        assertTrue(d in 1100.0..1125.0)
    }
}
