package com.bakingholic.routers.ui

import androidx.compose.foundation.layout.Box
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.performTextInput
import com.bakingholic.routers.ui.camera.CameraAccess
import com.bakingholic.routers.ui.camera.CameraHost
import com.bakingholic.routers.ui.camera.CameraPermission
import com.bakingholic.routers.ui.camera.CameraRun
import com.bakingholic.routers.ui.camera.LocalCameraHost
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

/** A camera that hands the sheet whatever the test shows it (Robolectric has no camera). */
private class FakeCamera(access: CameraAccess = CameraAccess.GRANTED) : CameraPermission {
    override var access by mutableStateOf(access)
    var asked = 0
    var run: CameraRun? = null
    override fun ask() { asked++ }
    override fun openSettings() {}
    fun show(vararg texts: String) = run!!.onTexts(texts.toList())
    val host = CameraHost(
        surface = { r: CameraRun, modifier: Modifier -> run = r; Box(modifier) },
        permission = { this },
    )
}

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35])
class SetupCardTest {
    @get:Rule val rule = createComposeRule()

    private val enrolled = mutableListOf<Pair<String, String>>()
    private val keys = mutableListOf<Pair<String, String>>()

    @Composable
    private fun Card(camera: FakeCamera, answer: ConnectError? = null) {
        CompositionLocalProvider(LocalCameraHost provides camera.host) {
            SetupCard(
                initialServer = "http://10.0.2.2:8090",
                initialKey = "",
                enroll = { s, c -> enrolled += s to c; answer },
                connectKey = { s, k -> keys += s to k; null },
            )
        }
    }

    @Test fun scanningARoutersQrEnrollsWithItsAddressAndCode() {
        val camera = FakeCamera()
        rule.setContent { Card(camera) }
        rule.onNodeWithTag("setup_scan").performClick()
        rule.onNodeWithTag("camera_sheet").assertIsDisplayed()
        rule.runOnIdle { camera.show("rt-enroll:1:http://192.168.7.2:8090:ABCD1234") }
        rule.waitForIdle()
        assertEquals(listOf("http://192.168.7.2:8090" to "ABCD1234"), enrolled)
        assertEquals(0, rule.onAllNodesWithTagCount("camera_sheet"))
    }

    @Test fun anotherQrIsRefusedAndTheSheetStaysOpen() {
        val camera = FakeCamera()
        rule.setContent { Card(camera) }
        rule.onNodeWithTag("setup_scan").performClick()
        rule.runOnIdle { camera.show("https://example.com") }
        rule.onNodeWithTag("camera_refusal").assertIsDisplayed()
        rule.onNodeWithTag("camera_sheet").assertIsDisplayed()
        assertTrue(enrolled.isEmpty())
    }

    @Test fun theSheetAsksForTheCameraWhenItOpens() {
        val camera = FakeCamera(CameraAccess.ASK)
        rule.setContent { Card(camera) }
        rule.onNodeWithTag("setup_scan").performClick()
        rule.onNodeWithTag("camera_ask").assertIsDisplayed()
        assertEquals(1, camera.asked)
    }

    @Test fun aRefusedCameraOffersTheSettings() {
        val camera = FakeCamera(CameraAccess.DENIED)
        rule.setContent { Card(camera) }
        rule.onNodeWithTag("setup_scan").performClick()
        rule.onNodeWithTag("camera_settings").assertIsDisplayed()
    }

    @Test fun aTypedCodeIsNormalisedBeforeItIsSent() {
        rule.setContent { Card(FakeCamera()) }
        rule.onNodeWithTag("setup_mode_code").performClick()
        rule.onNodeWithTag("setup_code").performTextInput("abcd-i234")
        rule.onNodeWithTag("setup_connect_code").performClick()
        rule.waitForIdle()
        assertEquals(listOf("http://10.0.2.2:8090" to "ABCD1234"), enrolled)
    }

    @Test fun aMistypedCodeIsCaughtWithoutARequest() {
        rule.setContent { Card(FakeCamera()) }
        rule.onNodeWithTag("setup_mode_code").performClick()
        rule.onNodeWithTag("setup_code").performTextInput("ABC")
        rule.onNodeWithTag("setup_connect_code").performClick()
        rule.onNodeWithTag("setup_error").assertIsDisplayed()
        assertTrue(enrolled.isEmpty())
    }

    @Test fun aRefusedCodeSaysSo() {
        rule.setContent { Card(FakeCamera(), answer = ConnectError.CodeRefused) }
        rule.onNodeWithTag("setup_mode_code").performClick()
        rule.onNodeWithTag("setup_code").performTextInput("ABCD-1234")
        rule.onNodeWithTag("setup_connect_code").performClick()
        rule.onNodeWithTag("setup_error").assertIsDisplayed()
    }

    @Test fun theKeyStaysAsTheLastFallback() {
        rule.setContent { Card(FakeCamera()) }
        rule.onNodeWithTag("setup_mode_key").performClick()
        rule.onNodeWithTag("setup_key").performTextInput("rt_1.secret")
        rule.onNodeWithTag("setup_connect_key").performClick()
        rule.waitForIdle()
        assertEquals(listOf("http://10.0.2.2:8090" to "rt_1.secret"), keys)
    }

    private fun androidx.compose.ui.test.junit4.ComposeContentTestRule.onAllNodesWithTagCount(tag: String) =
        onAllNodes(androidx.compose.ui.test.hasTestTag(tag)).fetchSemanticsNodes().size
}
