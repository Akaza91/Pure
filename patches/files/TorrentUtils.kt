package eu.kanade.tachiyomi.torrentutils

import eu.kanade.tachiyomi.torrentutils.model.TorrentInfo

object TorrentUtils {
    suspend fun getTorrentInfo(url: String, title: String): TorrentInfo =
        throw UnsupportedOperationException("Torrent support was removed from this build")

    @Deprecated(
        message = "Binary compatibility overload for extensions built against the blocking API",
        level = DeprecationLevel.HIDDEN,
    )
    @JvmName("getTorrentInfo")
    fun blockingShimForGetTorrentInfo(url: String, title: String): TorrentInfo =
        throw UnsupportedOperationException("Torrent support was removed from this build")
}
