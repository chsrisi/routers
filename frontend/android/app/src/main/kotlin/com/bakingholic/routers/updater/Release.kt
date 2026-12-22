package com.bakingholic.routers.updater

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/** `GET /api/device/app/latest` (plan T4.1): the newest published APK. */
@Serializable
data class Release(
    @SerialName("version_code") val versionCode: Int,
    @SerialName("version_name") val versionName: String = "",
    @SerialName("apk_url") val apkUrl: String,
    val sha256: String,
    @SerialName("size_bytes") val sizeBytes: Long? = null,
    @SerialName("min_supported_version_code") val minSupportedVersionCode: Int? = null,
    val notes: String? = null,
)

/** What the published release means for the installed app (as order-checker's UpdatePolicy). */
sealed interface UpdateDecision {
    data object UpToDate : UpdateDecision

    /** A newer build; the driver may postpone it, and it waits for the end of a shift (O5). */
    data class Optional(val release: Release) : UpdateDecision

    /** The installed build is below `min_supported_version_code`: the app is blocked until it updates. */
    data class Required(val release: Release) : UpdateDecision
}

object UpdatePolicy {
    fun decide(installedVersionCode: Int, release: Release?): UpdateDecision {
        if (release == null || release.versionCode <= installedVersionCode) return UpdateDecision.UpToDate
        val minimum = release.minSupportedVersionCode
        return if (minimum != null && installedVersionCode < minimum) UpdateDecision.Required(release)
        else UpdateDecision.Optional(release)
    }
}
