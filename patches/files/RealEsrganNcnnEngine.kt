package org.skepsun.kototoro.reader.translate.data

import android.graphics.Bitmap

class RealEsrganNcnnEngine(private val gpuId: Int = 0) {
    suspend fun initialize(paramPath: String, binPath: String, ttaMode: Boolean = false, scale: Int = 4): Boolean = false
    suspend fun process(inBitmap: Bitmap): Bitmap? = null
    fun release() {}
}
