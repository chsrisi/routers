package com.bakingholic.routers.ui

import com.bakingholic.routers.net.ApiException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

/** The enroll call's answers as the setup card shows them (docs/API.md error codes). */
class EnrollErrorTest {
    @Test fun serverRefusalsMapToTheirTexts() {
        assertEquals(ConnectError.CodeRefused, enrollError(ApiException(404, "")))
        assertEquals(ConnectError.TooMany, enrollError(ApiException(429, "")))
        assertEquals(ConnectError.Disabled, enrollError(ApiException(403, "")))
        assertTrue(enrollError(java.io.IOException("timeout")) is ConnectError.Failed)
    }
}
