package org.skepsun.kototoro.video.data

import android.content.Context
import dagger.hilt.android.qualifiers.ApplicationContext
import okhttp3.OkHttpClient
import org.skepsun.kototoro.core.network.ContentHttpClient
import org.skepsun.kototoro.core.prefs.AppSettings
import java.io.File
import javax.inject.Inject
import javax.inject.Singleton

@Singleton
class TorrentStreamService @Inject constructor(
    @ApplicationContext private val context: Context,
    @ContentHttpClient private val httpClient: OkHttpClient,
    private val settings: AppSettings,
) {
    fun peerStats(streamUrl: String): TorrentPeerStats? = null
    fun pause(streamUrl: String?) {}
    fun resume(streamUrl: String?) {}
    fun release(streamUrl: String?) {}

    suspend fun clearCache() {
        File(context.applicationContext.cacheDir, "torrent_streams").deleteRecursively()
    }

    suspend fun resolve(locator: String, headers: Map<String, String> = emptyMap()): String =
        openStream(locator, headers).streamUrl

    suspend fun openStream(locator: String, headers: Map<String, String> = emptyMap()): TorrentResolvedStream =
        throw java.io.IOException("Torrent support was removed from this build")
}

data class TorrentPeerStats(
    val connectedSeeds: Int,
    val totalSeeds: Int?,
)

data class TorrentResolvedStream(
    val streamUrl: String,
    val fileName: String,
    val length: Long,
)
