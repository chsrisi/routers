package com.bakingholic.routers.ui

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.performClick
import com.bakingholic.routers.updater.Release
import com.bakingholic.routers.updater.UpdateState
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config

@RunWith(RobolectricTestRunner::class)
@Config(sdk = [35], qualifiers = "w360dp-h800dp")
class UpdateViewsTest {
    @get:Rule val compose = createComposeRule()
    private val release = Release(versionCode = 3, versionName = "0.2.1", apkUrl = "/x", sha256 = "")

    @Test fun anOptionalUpdateOffersUpdateAndLater() {
        var updates = 0
        var later = 0
        compose.setContent { UpdateCard(UpdateState.Available(release, false), { updates++ }, { later++ }) }
        compose.onNodeWithTag("update_now").performClick()
        compose.onNodeWithTag("update_later").performClick()
        assertEquals(1 to 1, updates to later)
    }

    @Test fun duringAShiftItOnlySaysItWaits() {
        compose.setContent { UpdateCard(UpdateState.AfterShift(release), {}, {}) }
        compose.onNodeWithTag("update_after_shift").assertIsDisplayed()
        compose.onNodeWithTag("update_now").assertDoesNotExist()
    }

    @Test fun aRequiredUpdateHasNoLater() {
        compose.setContent { UpdateBlockingScreen(UpdateState.Available(release, true), "0.2.0") {} }
        compose.onNodeWithTag("update_blocking").assertIsDisplayed()
        compose.onNodeWithTag("update_later").assertDoesNotExist()
    }

    @Test fun upToDateShowsNoCard() {
        compose.setContent { UpdateCard(UpdateState.UpToDate, {}, {}) }
        compose.onNodeWithTag("update_card").assertDoesNotExist()
    }
}
