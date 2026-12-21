package com.bakingholic.routers.enroll

import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive

/**
 * The Cloudflare Access service token the phone sends through the public hostname
 * (ROUTERS_DELTA round 4, E7). The server hands it over with the key on enroll and in every
 * /today answer; it is never in the QR.
 */
data class DeviceAccess(val clientId: String, val clientSecret: String) {
    /** The headers Cloudflare Access checks for a service token. */
    fun headers(): Map<String, String> = mapOf("CF-Access-Client-Id" to clientId, "CF-Access-Client-Secret" to clientSecret)

    /** What an answer's `access` field says. */
    sealed interface Update {
        /** No `access` field (an older server): keep what the phone has. */
        data object Keep : Update

        /** `access: null`: the server has no token (LAN use): drop it. */
        data object Clear : Update

        data class Set(val access: DeviceAccess) : Update
    }

    companion object {
        fun update(answer: JsonObject): Update {
            val field: JsonElement = answer["access"] ?: return Update.Keep
            if (field is JsonNull) return Update.Clear
            val obj = field as? JsonObject ?: return Update.Keep
            val id = obj["client_id"]?.jsonPrimitive?.contentOrNull.orEmpty()
            val secret = obj["client_secret"]?.jsonPrimitive?.contentOrNull.orEmpty()
            return if (id.isNotBlank() && secret.isNotBlank()) Update.Set(DeviceAccess(id, secret)) else Update.Clear
        }

        /** Both halves, or null (then no headers are sent). */
        fun of(id: String, secret: String): DeviceAccess? = if (id.isNotBlank() && secret.isNotBlank()) DeviceAccess(id, secret) else null
    }
}
