package com.bakingholic.routers.updater

import java.io.File
import java.io.IOException
import java.security.MessageDigest
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.SerializationException
import kotlinx.serialization.json.Json
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.OkHttpClient
import okhttp3.Request

/** Result of asking the server for its newest release. */
sealed interface CheckResult {
    /** The server answered; [release] is null when nothing is published (404). */
    data class Answered(val release: Release?) : CheckResult

    /** No answer (off the company Wi-Fi, server down): try again later, never crash. */
    data class Unreachable(val error: String?) : CheckResult
}

/** Where releases come from; [UpdateChecker] on the phone, a fake in tests. */
interface ReleaseSource {
    suspend fun latest(): CheckResult

    /** Downloads [release] into [target]; returns the SHA-256 hex of what was written. */
    suspend fun download(release: Release, target: File, onProgress: (Float) -> Unit = {}): String
}

/**
 * The update routes (plan T4.1). Updates are LAN-only (P-9): [address] is `updates_address` from
 * `/today`, or the phone's own server. No Cloudflare Access headers: the routes are refused through
 * the tunnel anyway. The device key goes along when there is one; the routes don't need it (O3).
 */
class UpdateChecker(
    private val http: OkHttpClient,
    private val address: () -> String,
    private val deviceKey: () -> String = { "" },
    private val versionName: String = "",
) : ReleaseSource {
    private val json = Json { ignoreUnknownKeys = true }

    override suspend fun latest(): CheckResult = withContext(Dispatchers.IO) {
        try {
            http.newCall(request(address().trimEnd('/') + "/api/device/app/latest")).execute().use { response ->
                when {
                    response.code == 404 -> CheckResult.Answered(null)
                    response.isSuccessful -> CheckResult.Answered(json.decodeFromString(Release.serializer(), response.body.string()))
                    else -> CheckResult.Unreachable("HTTP ${response.code}")
                }
            }
        } catch (e: IOException) {
            CheckResult.Unreachable(e.message ?: e.javaClass.simpleName)
        } catch (e: SerializationException) {
            CheckResult.Unreachable(e.message)
        } catch (e: IllegalArgumentException) {
            CheckResult.Unreachable(e.message) // a malformed address
        }
    }

    override suspend fun download(release: Release, target: File, onProgress: (Float) -> Unit): String = withContext(Dispatchers.IO) {
        val url = address().trimEnd('/').toHttpUrl().resolve(release.apkUrl) ?: throw IOException("Bad apk_url")
        http.newCall(request(url.toString())).execute().use { response ->
            if (!response.isSuccessful) throw IOException("HTTP ${response.code}")
            target.parentFile?.mkdirs()
            val digest = MessageDigest.getInstance("SHA-256")
            val total = response.body.contentLength().takeIf { it > 0 } ?: release.sizeBytes
            var written = 0L
            response.body.byteStream().use { input ->
                target.outputStream().use { output ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        val read = input.read(buffer)
                        if (read < 0) break
                        output.write(buffer, 0, read)
                        digest.update(buffer, 0, read)
                        written += read
                        total?.let { onProgress((written.toFloat() / it).coerceIn(0f, 1f)) }
                    }
                }
            }
            digest.digest().joinToString("") { "%02x".format(it) }
        }
    }

    private fun request(url: String): Request = Request.Builder().url(url)
        .header("X-App-Version", versionName)
        .apply { deviceKey().takeIf { it.isNotBlank() }?.let { header("Authorization", "Bearer $it") } }
        .build()
}
