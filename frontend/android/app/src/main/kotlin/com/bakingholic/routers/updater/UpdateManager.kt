package com.bakingholic.routers.updater

import androidx.annotation.StringRes
import com.bakingholic.routers.R
import java.io.File
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

/** Everything the app shows about updates. */
sealed interface UpdateState {
    data object Idle : UpdateState

    data object Checking : UpdateState

    data object UpToDate : UpdateState

    data class Unreachable(val error: String?) : UpdateState

    /** An optional update while a shift is open: offered once it ends (OTA_UPDATES_SPEC O5). */
    data class AfterShift(val release: Release) : UpdateState

    data class Available(val release: Release, val required: Boolean) : UpdateState

    data class Downloading(val release: Release, val required: Boolean, val progress: Float) : UpdateState

    data class Installing(val release: Release, val required: Boolean) : UpdateState

    /** [reason] in the app's words; [detail] as it came (the installer's message, an error). */
    data class Failed(val release: Release?, val required: Boolean, @param:StringRes val reason: Int, val detail: String? = null) : UpdateState
}

/** True when the app must not be used until it is updated. */
fun UpdateState.blocking(): Boolean = when (this) {
    is UpdateState.Available -> required
    is UpdateState.Downloading -> required
    is UpdateState.Installing -> required
    is UpdateState.Failed -> required
    else -> false
}

/** Hands a verified APK to the system installer (Android: a PackageInstaller session). */
interface ApkInstaller {
    /** May this app install packages? False: the app explains and opens Settings. */
    fun canInstall(): Boolean

    fun openInstallPermissionSettings()

    /** Starts the install; the outcome arrives through [UpdateManager.installFinished]. */
    fun install(apk: File)
}

/**
 * Check → download → verify → install (as order-checker's UpdateManager). One operation at a time;
 * a required update stays required until the app is replaced. Routers' rule (O5): an optional
 * update waits while a shift is open, because installing restarts the app and its tracking.
 */
class UpdateManager(
    private val installedVersionCode: Int,
    private val source: ReleaseSource,
    private val verifier: ApkVerifier,
    private val installer: ApkInstaller,
    private val downloadDir: File,
    private val shiftOpen: () -> Boolean,
    private val clock: () -> Long = System::currentTimeMillis,
) {
    private val _state = MutableStateFlow<UpdateState>(UpdateState.Idle)
    val state: StateFlow<UpdateState> = _state
    private val lock = Mutex()
    private var lastCheck = 0L
    private var postponed: Int? = null

    /** Deletes leftover downloads (a successful install replaces the process before it can). */
    fun clearDownloads() {
        downloadDir.listFiles()?.forEach { it.delete() }
    }

    /** Checks unless one ran within [minIntervalMillis]. Returns the decision. */
    suspend fun check(minIntervalMillis: Long = 0): UpdateDecision? = lock.withLock {
        if (_state.value is UpdateState.Downloading || _state.value is UpdateState.Installing) return null
        if (minIntervalMillis > 0 && lastCheck > 0 && clock() - lastCheck < minIntervalMillis) return null
        lastCheck = clock()
        _state.value = UpdateState.Checking
        when (val result = source.latest()) {
            is CheckResult.Unreachable -> {
                _state.value = UpdateState.Unreachable(result.error)
                null
            }
            is CheckResult.Answered -> {
                val decision = UpdatePolicy.decide(installedVersionCode, result.release)
                _state.value = when (decision) {
                    UpdateDecision.UpToDate -> UpdateState.UpToDate
                    is UpdateDecision.Optional -> when {
                        postponed == decision.release.versionCode -> UpdateState.UpToDate
                        shiftOpen() -> UpdateState.AfterShift(decision.release)
                        else -> UpdateState.Available(decision.release, false)
                    }
                    is UpdateDecision.Required -> UpdateState.Available(decision.release, true)
                }
                decision
            }
        }
    }

    /** "Check for updates": checks now and shows even a release the driver postponed. */
    suspend fun checkNow(): UpdateDecision? {
        postponed = null
        return check()
    }

    /** "Later" on an optional update: hidden until a newer one is published. */
    fun postpone() {
        val current = _state.value as? UpdateState.Available ?: return
        if (current.required) return
        postponed = current.release.versionCode
        _state.value = UpdateState.UpToDate
    }

    /** Downloads, verifies and installs the available release. */
    suspend fun update() {
        val available = _state.value as? UpdateState.Available
            ?: (_state.value as? UpdateState.Failed)?.takeIf { it.release != null }?.let { check(); _state.value as? UpdateState.Available }
            ?: return
        val release = available.release
        if (!available.required && shiftOpen()) {
            _state.value = UpdateState.AfterShift(release)
            return
        }
        if (!installer.canInstall()) {
            _state.value = UpdateState.Failed(release, available.required, R.string.update_permission)
            installer.openInstallPermissionSettings()
            return
        }
        val target = File(downloadDir, "routers-${release.versionCode}.apk")
        try {
            _state.value = UpdateState.Downloading(release, available.required, 0f)
            source.download(release, target) { progress ->
                _state.value = UpdateState.Downloading(release, available.required, progress)
            }
            verifier.verify(target, release.sha256)?.let { reason ->
                target.delete()
                _state.value = UpdateState.Failed(release, available.required, reason.text)
                return
            }
            _state.value = UpdateState.Installing(release, available.required)
            installer.install(target)
        } catch (e: Exception) {
            target.delete()
            _state.value = UpdateState.Failed(release, available.required, R.string.update_download_failed, e.message)
        }
    }

    /** From the installer's result receiver. Success replaces the process. */
    fun installFinished(success: Boolean, message: String?) {
        val current = _state.value as? UpdateState.Installing
        clearDownloads()
        _state.value = if (success) UpdateState.UpToDate
        else UpdateState.Failed(current?.release, current?.required ?: false, R.string.update_install_failed, message)
    }
}
