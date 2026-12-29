package org.skepsun.kototoro.reader.translate.data

import android.graphics.Bitmap

class RealCuganNcnnEngine(private val gpuId: Int = 0) {
    suspend fun initialize(paramPath: String, binPath: String, ttaMode: Boolean = false): Boolean = false
    suspend fun process(inBitmap: Bitmap): Bitmap? = null
    fun release() {}

    companion object {
        @JvmStatic
        fun pauseForNative(durationMs: Long) {}
    }
}
