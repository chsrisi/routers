package com.bakingholic.routers.net

import com.bakingholic.routers.BuildConfig
import com.bakingholic.routers.core.Store
import com.bakingholic.routers.enroll.DeviceAccess
import com.bakingholic.routers.settings.Prefs
import java.io.File
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.asRequestBody
import okhttp3.RequestBody.Companion.toRequestBody

class ApiException(val code: Int, message: String) : IOException(message)

/** The backend's /api/device endpoints. Blocking: call from Dispatchers.IO. */
class Api(private val prefs: Prefs) {
    private val json = Json { ignoreUnknownKeys = true }
    private val jsonType = "application/json".toMediaType()

    private fun request(path: String) = Request.Builder()
        .url(prefs.serverUrl + path)
        .header("Authorization", "Bearer ${prefs.deviceKey}")
        .header("X-App-Version", BuildConfig.VERSION_NAME)
        .apply { prefs.access?.headers()?.forEach { (k, v) -> header(k, v) } }

    private fun call(req: Request): JsonObject {
        client.newCall(req).execute().use { res ->
            val body = res.body.string()
            if (!res.isSuccessful) throw ApiException(res.code, body.take(300))
            return json.parseToJsonElement(body).jsonObject
        }
    }

    fun today(): JsonObject = call(request("/api/device/today").get().build())

    fun post(path: String, body: JsonElement): JsonObject =
        call(request(path).post(body.toString().toRequestBody(jsonType)).build())

    fun shiftStart(startedAt: String, auto: Boolean) =
        post("/api/device/shift/start", buildJsonObject { put("started_at", startedAt); put("auto", auto) })

    fun shiftEnd(endedAt: String, auto: Boolean) =
        post("/api/device/shift/end", buildJsonObject { put("ended_at", endedAt); put("auto", auto) })

    fun photo(p: Store.PhotoRow): JsonObject {
        val form = MultipartBody.Builder().setType(MultipartBody.FORM)
            .addFormDataPart("client_id", p.clientId)
            .addFormDataPart("kind", p.kind)
            .addFormDataPart("t", p.t)
            .addFormDataPart("file", "photo.jpg", File(p.path).asRequestBody("image/jpeg".toMediaType()))
        p.value?.let { form.addFormDataPart("value", it) }
        p.lat?.let { form.addFormDataPart("lat", it.toString()) }
        p.lng?.let { form.addFormDataPart("lng", it.toString()) }
        return call(request("/api/device/photos").post(form.build()).build())
    }

    companion object {
        /**
         * Trades a one-time enrollment code for this device's key (`POST /api/device/enroll`, the
         * only call without a key; QR_ENROLLMENT_SPEC §4.2): the key and the Access token update
         * (E7). Through the tunnel this path bypasses Access. Blocking.
         */
        fun enroll(server: String, code: String): Pair<String, DeviceAccess.Update> {
            val body = buildJsonObject { put("code", code) }.toString().toRequestBody("application/json".toMediaType())
            val req = Request.Builder()
                .url(server.trim().trimEnd('/') + "/api/device/enroll")
                .header("X-App-Version", BuildConfig.VERSION_NAME)
                .post(body)
                .build()
            client.newCall(req).execute().use { res ->
                val text = res.body.string()
                if (!res.isSuccessful) throw ApiException(res.code, text.take(300))
                val answer = Json { ignoreUnknownKeys = true }.parseToJsonElement(text).jsonObject
                val key = (answer["key"] as? kotlinx.serialization.json.JsonPrimitive)?.content
                    ?: throw ApiException(res.code, "no key in the answer")
                return key to DeviceAccess.update(answer)
            }
        }

        val client: OkHttpClient = OkHttpClient.Builder()
            .connectTimeout(15, TimeUnit.SECONDS)
            .readTimeout(30, TimeUnit.SECONDS)
            .writeTimeout(60, TimeUnit.SECONDS)
            .build()
    }
}
