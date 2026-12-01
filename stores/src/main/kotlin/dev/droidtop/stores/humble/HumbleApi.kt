package dev.droidtop.stores.humble

import dev.droidtop.stores.util.StoreHttp
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.Request
import org.json.JSONArray
import org.json.JSONObject
import org.json.JSONTokener

/**
 * Humble Bundle's library API as its own site reads it (docs/SPEC.md 7g, "Stores", mytop-project/tracker#335): the account's
 * orders (`/api/v1/user/order`), then those orders in batches (`/api/v1/orders?gamekeys=...`), each with the DRM-free
 * products it holds and their downloads. Signed in by the site's own session cookie (`_simpleauth_sess`), which the
 * person's sign-in on Humble's page leaves; nothing else is sent.
 */
internal object HumbleApi {
    const val SITE = "https://www.humblebundle.com"
    const val SESSION_COOKIE = "_simpleauth_sess"
    private val modernSessionCookie = Regex("ory_session_[A-Za-z0-9_-]+")

    /** Keep only Humble's session cookie from the signed-in library page. */
    fun selectSession(cookieHeader: String): String? {
        val cookies = cookieHeader.split(';').map(String::trim).filter { cookie ->
            cookie.substringAfter('=', "").isNotBlank() && cookie.none(Char::isISOControl)
        }
        return cookies.firstOrNull { modernSessionCookie.matches(it.substringBefore('=')) }
            ?: cookies.firstOrNull { it.substringBefore('=') == SESSION_COOKIE }
    }

    /** How many orders one `/api/v1/orders` call asks for (the site's own batch). */
    private const val BATCH = 40

    /** One file of a product: [platform] (windows, linux, mac, android), its name, its link (signed, short-lived), size and MD5. */
    data class Download(val platform: String, val name: String, val url: String, val sizeBytes: Long, val md5: String)

    /** One DRM-free product in an order: what droidtop lists as a game. */
    data class Product(val id: String, val title: String, val iconUrl: String?, val gameKey: String, val downloads: List<Download>)

    class SignedOut : IllegalStateException("Sign in to Humble again")

    /** The account's order keys from `/api/v1/user/order`. Pure. */
    fun parseOrderKeys(json: String): List<String> {
        val array = JSONArray(json.ifBlank { "[]" })
        return (0 until array.length()).mapNotNull { array.optJSONObject(it)?.optString("gamekey", "")?.takeIf { key -> key.isNotBlank() } }
    }

    /**
     * The products of an `/api/v1/orders` answer (order key to order), each with its downloads that have a direct link.
     * Only games this device can run are kept: a product with no Windows or Linux build ([choose]: a key only, a
     * soundtrack, a book, a Mac-only game) is left out. Pure.
     */
    fun parseProducts(json: String): List<Product> {
        val orders = JSONObject(json.ifBlank { "{}" })
        val products = ArrayList<Product>()
        for (key in orders.keys()) {
            val order = orders.optJSONObject(key) ?: continue
            val sub = order.optJSONArray("subproducts") ?: continue
            for (i in 0 until sub.length()) {
                val product = sub.optJSONObject(i) ?: continue
                val id = product.optString("machine_name", "").takeIf { it.isNotBlank() } ?: continue
                val downloads = downloadsOf(product.optJSONArray("downloads"))
                if (choose(downloads) == null) continue
                products += Product(
                    id = id,
                    title = product.optString("human_name", id).trim().ifBlank { id },
                    iconUrl = product.optString("icon", "").takeIf { it.startsWith("http") },
                    gameKey = key,
                    downloads = downloads,
                )
            }
        }
        return products.distinctBy { it.id }
    }

    private fun downloadsOf(array: JSONArray?): List<Download> {
        array ?: return emptyList()
        val out = ArrayList<Download>()
        for (i in 0 until array.length()) {
            val entry = array.optJSONObject(i) ?: continue
            val platform = entry.optString("platform", "").lowercase()
            val files = entry.optJSONArray("download_struct") ?: continue
            for (j in 0 until files.length()) {
                val file = files.optJSONObject(j) ?: continue
                val url = file.optJSONObject("url")?.optString("web", "").orEmpty()
                if (!url.startsWith("https://")) continue
                out += Download(platform, file.optString("name", "").trim(), url, file.optLong("file_size", 0L), file.optString("md5", ""))
            }
        }
        return out
    }

    /**
     * The download a Windows device runs: a Windows build, else a Linux one (droidtop runs both), the first file of it
     * that is not a soundtrack or a document. Null when the product has neither. Pure.
     */
    fun choose(downloads: List<Download>): Download? {
        val playable = downloads.filter { d -> listOf("pdf", "mp3", "flac", "epub", "mobi", "cbz").none { d.url.substringBefore('?').lowercase().endsWith(".$it") } }
        return playable.firstOrNull { it.platform == "windows" } ?: playable.firstOrNull { it.platform == "linux" }
    }

    /** The file name of a Humble download link: its path's last part. Pure. */
    fun fileName(url: String): String = url.substringBefore('?').substringAfterLast('/').ifBlank { "download" }

    private fun get(session: String, url: String, libraryPage: Boolean = false): String {
        val request = Request.Builder().url(url)
            .header("Cookie", selectSession(session) ?: "$SESSION_COOKIE=$session")
            .header("Accept", if (libraryPage) "text/x-component" else "application/json")
            .apply { if (libraryPage) header("RSC", "1") }
            .build()
        val client = StoreHttp.http.newBuilder().followRedirects(false).build()
        return client.newCall(request).execute().use { response ->
            if (response.code == 401 || response.code == 403) throw SignedOut()
            check(response.code != 404 && response.code != 410) {
                "Humble's library endpoint is unavailable (HTTP ${response.code})."
            }
            check(response.isSuccessful) { "Humble did not answer (HTTP ${response.code})" }
            val body = response.body?.string().orEmpty()
            check(body.isNotBlank()) { "Humble returned no library data. Your saved library was kept." }
            body
        }
    }

    fun validateSession(session: String) {
        if (!modernSessionCookie.matches(session.substringBefore('='))) {
            orderKeys(session)
            return
        }
        val payload = get(session, "$SITE/home/library", libraryPage = true)
        check(libraryItems(payload) != null) { "Humble did not return a signed-in library page." }
    }

    /** Find the bundle list in the JSON rows of the site's library flight response. */
    private fun libraryItems(payload: String): JSONArray? {
        for (line in payload.lineSequence()) {
            val json = line.substringAfter(':', "")
            if (!json.startsWith('[') && !json.startsWith('{')) continue
            val root = runCatching { JSONTokener(json).nextValue() }.getOrNull() ?: continue
            val pending = ArrayDeque<Any>().apply { add(root) }
            while (pending.isNotEmpty()) {
                when (val value = pending.removeLast()) {
                    is JSONObject -> {
                        value.optJSONArray("bundleItems")?.let { return it }
                        value.keys().forEach { key -> value.opt(key)?.let(pending::add) }
                    }
                    is JSONArray -> for (i in 0 until value.length()) value.opt(i)?.let(pending::add)
                }
            }
        }
        return null
    }

    fun orderKeys(session: String): List<String> = parseOrderKeys(get(session, "$SITE/api/v1/user/order?ajax=true"))

    /** The raw `/api/v1/orders` answers for [keys], one per batch. */
    fun orders(session: String, keys: List<String>): List<String> = keys.chunked(BATCH).map { batch ->
        val url = "$SITE/api/v1/orders".toHttpUrl().newBuilder().addQueryParameter("all_tpkds", "true")
            .apply { batch.forEach { addQueryParameter("gamekeys", it) } }
            .build()
        val body = get(session, url.toString())
        val orders = JSONObject(body)
        check(batch.all { orders.optJSONObject(it) != null }) {
            "Humble returned an incomplete order list. Your saved library was kept."
        }
        body
    }

    /** One order's answer, for a fresh signed link at install time. */
    fun order(session: String, key: String): String = get(session, "$SITE/api/v1/order/$key?all_tpkds=true").let { body ->
        // The single-order call answers the order itself; shaped as the batch answer so one parser reads both.
        JSONObject().put(key, JSONObject(body.ifBlank { "{}" })).toString()
    }
}
