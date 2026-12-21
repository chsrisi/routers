package com.bakingholic.routers.enroll

import android.graphics.Bitmap
import androidx.camera.core.ImageProxy
import zxingcpp.BarcodeReader

/**
 * Turns a camera frame into the QR texts in it (from order-checker's `BarcodeDecoder`, trimmed to
 * QR: the console shows one code on a screen, so there is no aiming line or format choice).
 */
interface QrDecoder {
    fun decode(frame: ImageProxy): List<String>
}

/** CameraX + zxing-cpp, QR only. */
class ZxingQrDecoder : QrDecoder {
    private val reader = BarcodeReader(
        BarcodeReader.Options(formats = setOf(BarcodeReader.Format.QR_CODE), tryRotate = true),
    )

    override fun decode(frame: ImageProxy): List<String> = reader.read(frame).mapNotNull { it.text?.takeIf(String::isNotBlank) }

    /** The same decoding over a still image (the decoder's image test). */
    fun decode(bitmap: Bitmap): List<String> = reader.read(bitmap).mapNotNull { it.text?.takeIf(String::isNotBlank) }
}
