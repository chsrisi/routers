package com.bakingholic.routers.enroll

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** The Access service token from the server's answers (E7). */
class DeviceAccessTest {
    private fun answer(text: String) = Json.parseToJsonElement(text).jsonObject

    @Test fun aTokenInTheAnswerIsTaken() {
        assertEquals(
            DeviceAccess.Update.Set(DeviceAccess("abc.access", "s3cret")),
            DeviceAccess.update(answer("""{"key":"rt_1.x","access":{"client_id":"abc.access","client_secret":"s3cret"}}""")),
        )
    }

    @Test fun nullClearsAndAMissingFieldKeeps() {
        assertEquals(DeviceAccess.Update.Clear, DeviceAccess.update(answer("""{"access":null}""")))
        assertEquals(DeviceAccess.Update.Keep, DeviceAccess.update(answer("""{"ops":{}}""")))
        assertEquals(DeviceAccess.Update.Clear, DeviceAccess.update(answer("""{"access":{"client_id":"a","client_secret":""}}""")))
    }

    @Test fun headersOnlyWithBothHalves() {
        assertNull(DeviceAccess.of("a", ""))
        assertEquals(
            mapOf("CF-Access-Client-Id" to "a", "CF-Access-Client-Secret" to "b"),
            DeviceAccess.of("a", "b")!!.headers(),
        )
    }
}
