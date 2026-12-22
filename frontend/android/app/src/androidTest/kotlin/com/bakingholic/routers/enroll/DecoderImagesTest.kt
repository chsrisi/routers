package com.bakingholic.routers.enroll

import android.graphics.BitmapFactory
import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test
import org.junit.runner.RunWith

/**
 * The native QR decoder over QR images rendered like the console's (bwip-js; assets/qr). Runs on
 * an emulator: zxing-cpp is native, and the emulator's camera can't feed frame analysis
 * (docs/TESTING.md), so this is how the decoding is tested before the real phone.
 */
@RunWith(AndroidJUnit4::class)
class DecoderImagesTest {
    private val decoder = ZxingQrDecoder()

    private fun read(name: String): List<String> {
        val assets = InstrumentationRegistry.getInstrumentation().context.assets
        val bitmap = assets.open("qr/$name").use { BitmapFactory.decodeStream(it) }
        return decoder.decode(bitmap)
    }

    @Test fun readsTheConsolesQr() {
        val text = read("enroll_lan.png").single()
        assertEquals(Enrollment.Target("http://192.168.7.2:8090", "ABCD1234"), Enrollment.parseQr(text))
    }

    @Test fun readsASmallQr() {
        val text = read("enroll_https_small.png").single()
        assertEquals("7K3M9QXZ", Enrollment.parseQr(text)?.code)
    }

    @Test fun anotherQrIsReadButNotTaken() {
        val text = read("other_url.png").single()
        assertNull(Enrollment.parseQr(text))
    }
}
