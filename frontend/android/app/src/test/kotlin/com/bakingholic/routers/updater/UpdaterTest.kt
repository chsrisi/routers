package com.bakingholic.routers.updater

import com.bakingholic.routers.R
import java.io.File
import java.nio.file.Files
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

private fun release(code: Int, min: Int? = null, sha: String = "") =
    Release(versionCode = code, versionName = "0.2.$code", apkUrl = "/api/device/app/apk/$code", sha256 = sha, minSupportedVersionCode = min)

class UpdatePolicyTest {
    @Test fun nothingOrOlderIsUpToDate() {
        assertEquals(UpdateDecision.UpToDate, UpdatePolicy.decide(2, null))
        assertEquals(UpdateDecision.UpToDate, UpdatePolicy.decide(2, release(2)))
    }

    @Test fun newerIsOptionalUntilBelowTheMinimum() {
        assertTrue(UpdatePolicy.decide(2, release(3)) is UpdateDecision.Optional)
        assertTrue(UpdatePolicy.decide(2, release(3, min = 2)) is UpdateDecision.Optional)
        assertTrue(UpdatePolicy.decide(2, release(3, min = 3)) is UpdateDecision.Required)
    }
}

private class FakeInspector(var installed: PackageIdentity, var archive: PackageIdentity?) : PackageInspector {
    override fun installed() = installed
    override fun archive(apk: File) = archive
}

class ApkVerifierTest {
    private val apk = Files.createTempFile("app", ".apk").toFile().apply { writeText("apk bytes"); deleteOnExit() }
    private val sha = ApkVerifier.sha256(apk)
    private val mine = PackageIdentity("com.bakingholic.routers", 2, setOf("key"))

    private fun verify(archive: PackageIdentity?, expected: String = sha) = ApkVerifier(FakeInspector(mine, archive)).verify(apk, expected)

    @Test fun aGoodApkPasses() = assertNull(verify(mine.copy(versionCode = 3)))

    @Test fun everyRejection() {
        assertEquals(RejectReason.HASH_MISMATCH, verify(mine.copy(versionCode = 3), expected = "00"))
        assertEquals(RejectReason.UNREADABLE, verify(null))
        assertEquals(RejectReason.WRONG_PACKAGE, verify(mine.copy(packageName = "x", versionCode = 3)))
        assertEquals(RejectReason.WRONG_SIGNER, verify(mine.copy(versionCode = 3, signerDigests = setOf("debug"))))
        assertEquals(RejectReason.WRONG_SIGNER, verify(mine.copy(versionCode = 3, signerDigests = emptySet())))
        assertEquals(RejectReason.NOT_NEWER, verify(mine))
    }
}

private class FakeSource(var result: CheckResult, val bytes: ByteArray = "apk bytes".toByteArray()) : ReleaseSource {
    var checks = 0
    override suspend fun latest(): CheckResult { checks++; return result }
    override suspend fun download(release: Release, target: File, onProgress: (Float) -> Unit): String {
        target.parentFile?.mkdirs()
        target.writeBytes(bytes)
        onProgress(1f)
        return ApkVerifier.sha256(target)
    }
}

private class FakeInstaller(var allowed: Boolean = true) : ApkInstaller {
    val installed = mutableListOf<File>()
    var settingsOpened = 0
    override fun canInstall() = allowed
    override fun openInstallPermissionSettings() { settingsOpened++ }
    override fun install(apk: File) { installed += apk }
}

class UpdateManagerTest {
    private val dir = Files.createTempDirectory("updates").toFile()
    private val sha = ApkVerifier.sha256("apk bytes".byteInputStream())
    private val inspector = FakeInspector(
        PackageIdentity("com.bakingholic.routers", 2, setOf("key")),
        PackageIdentity("com.bakingholic.routers", 3, setOf("key")),
    )
    private var shift = false
    private var now = 1_000L

    private fun manager(source: FakeSource, installer: FakeInstaller = FakeInstaller()) =
        UpdateManager(2, source, ApkVerifier(inspector), installer, dir, shiftOpen = { shift }, clock = { now })

    @Test fun anOptionalUpdateWaitsForTheEndOfTheShift() = runTest {
        shift = true
        val m = manager(FakeSource(CheckResult.Answered(release(3, sha = sha))))
        m.check()
        assertTrue(m.state.value is UpdateState.AfterShift)
        shift = false
        m.check()
        assertEquals(UpdateState.Available(release(3, sha = sha), false), m.state.value)
    }

    @Test fun aRequiredUpdateIsOfferedDuringAShift() = runTest {
        shift = true
        val m = manager(FakeSource(CheckResult.Answered(release(3, min = 3, sha = sha))))
        m.check()
        assertTrue(m.state.value.blocking())
    }

    @Test fun aShiftStartedAfterTheCheckStillHoldsAnOptionalUpdate() = runTest {
        val installer = FakeInstaller()
        val m = manager(FakeSource(CheckResult.Answered(release(3, sha = sha))), installer)
        m.check()
        shift = true
        m.update()
        assertTrue(m.state.value is UpdateState.AfterShift)
        assertTrue(installer.installed.isEmpty())
    }

    @Test fun updateDownloadsVerifiesAndInstalls() = runTest {
        val installer = FakeInstaller()
        val m = manager(FakeSource(CheckResult.Answered(release(3, sha = sha))), installer)
        m.check()
        m.update()
        assertTrue(m.state.value is UpdateState.Installing)
        assertEquals("routers-3.apk", installer.installed.single().name)
        m.installFinished(false, "INSTALL_FAILED_X")
        assertEquals(R.string.update_install_failed, (m.state.value as UpdateState.Failed).reason)
        assertTrue(dir.listFiles().isNullOrEmpty())
    }

    @Test fun aDamagedDownloadIsNotInstalled() = runTest {
        val installer = FakeInstaller()
        val m = manager(FakeSource(CheckResult.Answered(release(3, sha = "0".repeat(64)))), installer)
        m.check()
        m.update()
        assertEquals(R.string.update_reject_hash, (m.state.value as UpdateState.Failed).reason)
        assertTrue(installer.installed.isEmpty())
    }

    @Test fun withoutInstallPermissionSettingsOpen() = runTest {
        val installer = FakeInstaller(allowed = false)
        val m = manager(FakeSource(CheckResult.Answered(release(3, sha = sha))), installer)
        m.check()
        m.update()
        assertEquals(R.string.update_permission, (m.state.value as UpdateState.Failed).reason)
        assertEquals(1, installer.settingsOpened)
    }

    @Test fun laterHidesThatReleaseUntilANewerOneOrCheckNow() = runTest {
        val source = FakeSource(CheckResult.Answered(release(3, sha = sha)))
        val m = manager(source)
        m.check()
        m.postpone()
        m.check()
        assertEquals(UpdateState.UpToDate, m.state.value)
        source.result = CheckResult.Answered(release(4, sha = sha))
        m.check()
        assertTrue(m.state.value is UpdateState.Available)
        m.postpone()
        m.checkNow()
        assertTrue(m.state.value is UpdateState.Available)
    }

    @Test fun offTheLanIsUnreachableAndChecksAreSpaced() = runTest {
        val source = FakeSource(CheckResult.Unreachable("timeout"))
        val m = manager(source)
        m.check(minIntervalMillis = 60_000)
        assertTrue(m.state.value is UpdateState.Unreachable)
        now += 30_000
        m.check(minIntervalMillis = 60_000)
        assertEquals(1, source.checks)
        now += 31_000
        m.check(minIntervalMillis = 60_000)
        assertEquals(2, source.checks)
    }
}
