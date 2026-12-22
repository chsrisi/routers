package com.bakingholic.routers.enroll

/**
 * Enrollment codes as the server makes them (QR_ENROLLMENT_SPEC §4.2, backend
 * `domain/enrollment.py`): 8 characters of Crockford base32, shown as `ABCD-1234`, carried in the
 * console's QR as `rt-enroll:1:<address>:<code>`. Pure, so it is tested on the JVM.
 */
object Enrollment {
    const val ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"
    const val LENGTH = 8
    const val QR_PREFIX = "rt-enroll:1:"

    /** What a QR from the console holds: the server address and the code. */
    data class Target(val address: String, val code: String)

    /**
     * The code as the server stores it, from what a person typed: case, spaces and dashes
     * ignored, I and L read as 1, O as 0. Null when it can't be a code.
     */
    fun normalise(text: String): String? {
        val code = text.filterNot { it.isWhitespace() || it == '-' }.uppercase()
            .map { when (it) { 'I', 'L' -> '1'; 'O' -> '0'; else -> it } }
            .joinToString("")
        return code.takeIf { it.length == LENGTH && it.all { c -> c in ALPHABET } }
    }

    /**
     * A Routers enrollment QR, or null for anything else (an order-checker QR, a URL, a code
     * from another app): the phone refuses those before any request (spec §4.2).
     */
    fun parseQr(text: String): Target? {
        if (!text.startsWith(QR_PREFIX)) return null
        val rest = text.removePrefix(QR_PREFIX)
        val split = rest.lastIndexOf(':')
        if (split <= 0) return null
        val address = rest.substring(0, split).trimEnd('/')
        val code = normalise(rest.substring(split + 1)) ?: return null
        if (!(address.startsWith("http://") || address.startsWith("https://"))) return null
        return Target(address, code)
    }

    fun grouped(code: String): String = if (code.length == LENGTH) "${code.take(4)}-${code.drop(4)}" else code
}
