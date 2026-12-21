package com.bakingholic.routers.enroll

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** The QR text and typed codes as the server makes them (backend tests/test_enrollment.py). */
class EnrollmentTest {
    @Test fun typedCodesAreNormalised() {
        assertEquals("ABCD1234", Enrollment.normalise("ABCD-1234"))
        assertEquals("ABCD1234", Enrollment.normalise(" abcd 1234 "))
        assertEquals("ABCD1214", Enrollment.normalise("abcd-i2l4"))
        assertEquals("00000000", Enrollment.normalise("o0o0-o0o0"))
    }

    @Test fun textThatCannotBeACodeIsRefused() {
        for (t in listOf("", "ABCD-123", "ABCD-12345", "ABCD-123U", "rt-enroll:1:x:y")) assertNull(t, Enrollment.normalise(t))
    }

    @Test fun aRoutersQrGivesTheAddressAndTheCode() {
        assertEquals(
            Enrollment.Target("http://10.0.0.2:8090", "ABCD1234"),
            Enrollment.parseQr("rt-enroll:1:http://10.0.0.2:8090:ABCD1234"),
        )
        assertEquals(
            Enrollment.Target("https://ops.example", "ABCD1234"),
            Enrollment.parseQr("rt-enroll:1:https://ops.example/:abcd-1234"),
        )
    }

    @Test fun otherQrsAreRefused() {
        for (t in listOf(
            "oc-enroll:1:http://x:8000:ABCD1234",
            "https://example.com",
            "rt-enroll:2:http://x:1:ABCD1234",
            "rt-enroll:1:ftp://x:ABCD1234",
            "rt-enroll:1:http://x:8090:NOPE",
            "rt-enroll:1:ABCD1234",
        )) assertNull(t, Enrollment.parseQr(t))
    }

    @Test fun codesAreGroupedForReading() = assertEquals("ABCD-1234", Enrollment.grouped("ABCD1234"))
}
