package com.bakingholic.routers.core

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
