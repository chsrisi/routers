package com.bakingholic.routers.photos

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import java.io.File
import java.io.FileOutputStream

object Photos {
    fun dir(ctx: Context): File = File(ctx.filesDir, "photos").apply { mkdirs() }

    fun newFile(ctx: Context): File = File(dir(ctx), "cap_${System.currentTimeMillis()}.jpg")

    /** Shrink a camera photo to at most ~1600 px (still readable for an odometer), JPEG 80. */
    fun shrink(src: File): File {
        val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        BitmapFactory.decodeFile(src.path, bounds)
        var sample = 1
        while (maxOf(bounds.outWidth, bounds.outHeight) / (sample * 2) >= 1600) sample *= 2
        val bmp = BitmapFactory.decodeFile(src.path, BitmapFactory.Options().apply { inSampleSize = sample }) ?: return src
        val out = File(src.parentFile, src.nameWithoutExtension + "_s.jpg")
        FileOutputStream(out).use { bmp.compress(Bitmap.CompressFormat.JPEG, 80, it) }
        bmp.recycle()
        src.delete()
        return out
    }
}
