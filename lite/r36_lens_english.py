"""Pure: Google Lens becomes the fourth engine, and the settings screen speaks English.

Lens reads a page and translates it in the same request. The crupload endpoint answers the
TRANSLATE filter with the recognised text, a box per paragraph, and one translation per text
object keyed by the object id it carries, so the engine sends one request per tile instead of a
read followed by a translate, and the page is drawn once. If Lens fails on a page the runner
falls back to the keyless engine, exactly like the other engines do.

The settings screen was the last Arabic surface in the app. Every label, summary, button and
dialog on it is English now, and the engine row offers the fourth engine.
"""
import re
import sys

KOTLIN = 'app/src/main/kotlin/org/skepsun/kototoro/reader/mangatranslate'
SETTINGS = KOTLIN + '/TranslateSettings.kt'
BLOCK = KOTLIN + '/TranslateBlock.kt'
CLIENT = KOTLIN + '/LensClient.kt'
LENS_OCR = KOTLIN + '/LensOcrEngine.kt'
PAGE = KOTLIN + '/PageTranslationEngine.kt'
RUNNER = KOTLIN + '/TranslateRunner.kt'
ACTIVITY = KOTLIN + '/TranslateSettingsActivity.kt'


def die(message):
    print('lens: ' + message)
    sys.exit(1)


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def rep(path, old, new, count=1):
    text = read(path)
    found = text.count(old)
    if found != count:
        die('%s: expected %d occurrence(s) of %r, found %d' % (path, count, old[:90], found))
    write(path, text.replace(old, new))


def need(path, fragment):
    if fragment not in read(path):
        die('%s: %r is missing' % (path, fragment[:90]))


# --- 1. the fourth engine -------------------------------------------------
rep(SETTINGS, '''enum class TranslateEngine {
    FAST,
    AI,
    HYBRID,
}''', '''enum class TranslateEngine {
    FAST,
    AI,
    HYBRID,

    /** Reads the page and translates it in one Lens request, with no key and no separate pass. */
    LENS,
}''')

# --- 2. a bubble remembers which Lens object it came from ------------------
rep(BLOCK, '''    val bottom: Float,
) {''', '''    val bottom: Float,
    /** Lens's id for the text object this bubble came from, so its translation can be attached. */
    val objectId: String = "",
) {''')

# --- 3. the Lens client can ask for the translation too -------------------
need(CLIENT, 'private fun buildRequest(')
need(CLIENT, 'private const val FILTER_AUTO = 7')
rep(CLIENT, '    private const val FILTER_AUTO = 7',
    '    private const val FILTER_AUTO = 7\n'
    '    private const val FILTER_TRANSLATE = 2')

rep(CLIENT, '    private fun buildRequest(', '''    /**
     * Reads the page and translates it in the same request: with the TRANSLATE filter the endpoint
     * answers with the recognised text and one translation per text object, keyed by the object id.
     */
    fun translate(
        client: OkHttpClient,
        jpeg: ByteArray,
        width: Int,
        height: Int,
        sourceLanguage: String,
        targetLanguage: String,
    ): List<TranslateBlock> {
        val request = Request.Builder()
            .url(ENDPOINT)
            .header("X-Goog-Api-Key", API_KEY)
            .header("User-Agent", USER_AGENT)
            .header("Accept-Language", "$sourceLanguage,$sourceLanguage;q=0.9")
            .post(buildTranslateRequest(jpeg, width, height, sourceLanguage, targetLanguage).toRequestBody(mediaType))
            .build()
        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) {
                throw IllegalStateException("Lens translate failed: HTTP ${response.code}")
            }
            val bytes = response.body?.bytes() ?: throw IllegalStateException("Lens translate: empty body")
            return parseTranslated(bytes)
        }
    }

    private fun buildTranslateRequest(
        jpeg: ByteArray,
        width: Int,
        height: Int,
        sourceLanguage: String,
        targetLanguage: String,
    ): ByteArray {
        val requestId = ProtoWriter()
            .apply {
                fieldVarint(1, System.currentTimeMillis() * 1_000_000L + (0..999_999).random())
                fieldVarint(2, 1)
                fieldVarint(3, 1)
            }
            .toByteArray()
        val locale = ProtoWriter()
            .apply {
                fieldString(1, sourceLanguage)
                fieldString(2, "US")
                fieldString(3, "Africa/Cairo")
            }
            .toByteArray()
        val translate = ProtoWriter()
            .apply {
                fieldString(1, targetLanguage)
                fieldString(2, sourceLanguage)
            }
            .toByteArray()
        // Chromium sends TRANSLATE instead of AUTO_FILTER when it wants the page translated.
        val appliedFilter = ProtoWriter()
            .apply {
                fieldVarint(1, FILTER_TRANSLATE.toLong())
                fieldMessage(3, translate)
            }
            .toByteArray()
        val filters = ProtoWriter().apply { fieldMessage(1, appliedFilter) }.toByteArray()
        val clientContext = ProtoWriter()
            .apply {
                fieldVarint(1, PLATFORM_WEB.toLong())
                fieldVarint(2, SURFACE_CHROMIUM.toLong())
                fieldMessage(4, locale)
                fieldMessage(17, filters)
            }
            .toByteArray()
        val requestContext = ProtoWriter()
            .apply {
                fieldMessage(3, requestId)
                fieldMessage(4, clientContext)
            }
            .toByteArray()
        val payload = ProtoWriter().apply { fieldBytes(1, jpeg) }.toByteArray()
        val metadata = ProtoWriter()
            .apply {
                fieldVarint(1, width.toLong())
                fieldVarint(2, height.toLong())
            }
            .toByteArray()
        val imageData = ProtoWriter()
            .apply {
                fieldMessage(1, payload)
                fieldMessage(3, metadata)
            }
            .toByteArray()
        val objectsRequest = ProtoWriter()
            .apply {
                fieldMessage(1, requestContext)
                fieldMessage(3, imageData)
            }
            .toByteArray()
        return ProtoWriter().apply { fieldMessage(1, objectsRequest) }.toByteArray()
    }

    /**
     * The text objects with their boxes, each carrying the translation the same response gave for
     * it. A bubble the endpoint did not translate is left out, so the caller can fall back.
     */
    private fun parseTranslated(bytes: ByteArray): List<TranslateBlock> {
        val root = ProtoNode.parse(bytes) ?: return emptyList()
        val objects = root.message(2) ?: return emptyList()
        val text = objects.message(3) ?: return emptyList()
        val layout = text.message(1) ?: return emptyList()
        val translations = HashMap<String, String>()
        for (gleam in objects.messages(4)) {
            val id = gleam.string(11)
            val translated = gleam.message(10)?.string(4).orEmpty().trim()
            if (id.isNotEmpty() && translated.isNotEmpty()) translations[id] = translated
        }
        if (translations.isEmpty()) return emptyList()
        val out = ArrayList<TranslateBlock>()
        for (paragraph in layout.messages(1)) {
            val id = paragraph.string(6)
            val translated = translations[id] ?: continue
            val lineTexts = ArrayList<String>()
            for (line in paragraph.messages(2)) {
                val words = ArrayList<String>()
                for (word in line.messages(1)) {
                    val plain = word.string(2)
                    if (plain.isNotEmpty()) words.add(plain)
                }
                if (words.isNotEmpty()) lineTexts.add(words.joinToString(" "))
            }
            val sentence = lineTexts.joinToString(" ").replace(Regex("\\\\s+"), " ").trim()
            if (sentence.length < 2) continue
            val box = paragraph.message(3)?.message(1) ?: continue
            if (box.int(6) != COORD_NORMALIZED) continue
            val cx = box.float(1)
            val cy = box.float(2)
            val w = box.float(3)
            val h = box.float(4)
            if (w <= 0f || h <= 0f) continue
            val left = (cx - w / 2f).coerceIn(0f, 1f)
            val top = (cy - h / 2f).coerceIn(0f, 1f)
            val right = (cx + w / 2f).coerceIn(0f, 1f)
            val bottom = (cy + h / 2f).coerceIn(0f, 1f)
            if (left >= right || top >= bottom) continue
            out += TranslateBlock(
                original = sentence,
                translated = translated,
                left = left,
                top = top,
                right = right,
                bottom = bottom,
                objectId = id,
            )
        }
        return out
    }

    private fun buildRequest(''')

# --- 4. the Lens recogniser can read and translate in one call ------------
rep(LENS_OCR, '''    private companion object {
        const val TARGET_WIDTH = 1080
    }''', '''    /** One Lens request for the whole tile: the recognised text and its translation together. */
    suspend fun readTranslated(
        bitmap: Bitmap,
        source: String,
        target: String,
        priority: Boolean = false,
    ): List<TranslateBlock> =
        withContext(Dispatchers.IO) {
            val scaled = if (bitmap.width <= TARGET_WIDTH) {
                bitmap
            } else {
                val ratio = TARGET_WIDTH.toFloat() / bitmap.width
                Bitmap.createScaledBitmap(
                    bitmap,
                    TARGET_WIDTH,
                    (bitmap.height * ratio).toInt().coerceAtLeast(1),
                    true,
                )
            }
            try {
                val out = ByteArrayOutputStream()
                scaled.compress(Bitmap.CompressFormat.JPEG, 90, out)
                LensClient.translate(client, out.toByteArray(), scaled.width, scaled.height, source, target)
            } finally {
                if (scaled !== bitmap) scaled.recycle()
            }
        }

    private companion object {
        const val TARGET_WIDTH = 1080
    }''')

# --- 5. the page engine drives the Lens pass per tile ---------------------
need(PAGE, 'fun planTiles(')
need(PAGE, 'private fun mapToPage(')
need(PAGE, 'fun dedupe(')
need(PAGE, 'fun groupBubbles(')
need(PAGE, 'private val tilePermits')
rep(PAGE, '    /** Fills the bubbles through the keyless translator. */', '''    private val lens = LensOcrEngine()

    /**
     * One Lens request per tile: the page is read and translated in the same call, so a tile that
     * comes back carries both its original and its Arabic. Empty when Lens translated nothing.
     */
    suspend fun readTranslated(
        bitmap: Bitmap,
        source: String,
        target: String,
        priority: Boolean = false,
    ): List<TranslateBlock> = withContext(Dispatchers.IO) {
        val tiles = planTiles(bitmap.width, bitmap.height)
        val lastError = java.util.concurrent.atomic.AtomicReference<Throwable?>(null)
        val anySucceeded = java.util.concurrent.atomic.AtomicBoolean(false)
        val results = coroutineScope {
            tiles.map { tile ->
                async {
                    tilePermits.withPermit {
                        val fullPage = tile.y0 == 0 && tile.y1 == bitmap.height
                        val region = try {
                            if (fullPage) {
                                bitmap
                            } else {
                                Bitmap.createBitmap(bitmap, 0, tile.y0, bitmap.width, tile.y1 - tile.y0)
                            }
                        } catch (e: Exception) {
                            lastError.compareAndSet(null, e)
                            return@withPermit emptyList()
                        }
                        try {
                            val blocks = lens.readTranslated(region, source, target, priority)
                            anySucceeded.set(true)
                            mapToPage(blocks, tile, bitmap.height)
                        } catch (e: Exception) {
                            lastError.compareAndSet(null, e)
                            emptyList()
                        } finally {
                            if (region !== bitmap) region.recycle()
                        }
                    }
                }
            }.awaitAll()
        }
        if (!anySucceeded.get()) {
            throw lastError.get() ?: IllegalStateException("Lens could not read this page")
        }
        val readable = results.flatten().filter { it.original.isNotBlank() && it.translated.isNotBlank() }
        if (readable.isEmpty()) return@withContext emptyList()
        dedupe(groupBubbles(readable))
    }

    /** Fills the bubbles through the keyless translator. */''')

# a merged bubble keeps the translations its halves came with
rep(PAGE, '''                    original = group.joinToString(" ") { it.original }.replace(Regex("\\\\s+"), " ").trim(),
                    translated = "",''', '''                    original = group.joinToString(" ") { it.original }.replace(Regex("\\\\s+"), " ").trim(),
                    translated = group.joinToString(" ") { it.translated }.replace(Regex("\\\\s+"), " ").trim(),''')

# --- 6. the runner: Lens draws the page once, and falls back to the fast path
need(RUNNER, 'TranslateSettings.engine(context) == TranslateEngine.FAST) return null')
rep(RUNNER, '        if (TranslateSettings.engine(context) == TranslateEngine.FAST) return null',
    '        val chosen = TranslateSettings.engine(context)\n'
    '        if (chosen != TranslateEngine.AI && chosen != TranslateEngine.HYBRID) return null')

need(RUNNER, 'private const val FAST_TAG = "fast"')
rep(RUNNER, '    private const val FAST_TAG = "fast"',
    '    private const val FAST_TAG = "fast"\n'
    '    private const val LENS_TAG = "lens"')

need(RUNNER, '                val rawBlocks = reuseBlocks ?: run {')
rep(RUNNER, '                val rawBlocks = reuseBlocks ?: run {', '''                if (mode == TranslateEngine.LENS && reuseBlocks == null) {
                    val lensStarted = System.currentTimeMillis()
                    val lensBlocks = try {
                        cloudEngine.readTranslated(
                            page_,
                            TranslateSettings.sourceCode(context),
                            TranslateSettings.TARGET_LANGUAGE,
                            priority = !queued,
                        )
                    } catch (e: CancellationException) {
                        throw e
                    } catch (e: Throwable) {
                        TranslateStore.record("lens failed page=${page.id}: ${e.message}")
                        emptyList()
                    }
                    translateMs += System.currentTimeMillis() - lensStarted
                    if (lensBlocks.isNotEmpty()) {
                        val lensRenderStarted = System.currentTimeMillis()
                        publish(
                            context,
                            page_,
                            page.id,
                            lensBlocks,
                            overlay,
                            store.key(page.id, overlay, LENS_TAG),
                            state,
                            "lens",
                            pinned,
                        )
                        renderMs += System.currentTimeMillis() - lensRenderStarted
                        TranslateStore.record("lens page=${page.id} bubbles=${lensBlocks.size}")
                        return@withPermit
                    }
                    TranslateStore.record("lens gave nothing back, using the keyless engine page=${page.id}")
                }
                val rawBlocks = reuseBlocks ?: run {''')

# --- 7. the settings screen, in English -----------------------------------
ENGLISH = [
    (' (فشل ${chapterState?.failed})', ' (failed ${chapterState?.failed})'),
    ('%.1f ميجا (منها %.1f ميجا مثبتة)', '%.1f MB (%.1f MB installed)'),
    ('%d صفحة جاهزة للترجمة. الشغل بيشتغل في الخلفية وانت بتقرا.',
     '%d pages ready to translate. It runs in the background while you read.'),
    ('Gemini بمفتاح Google AI Studio، أو أي خدمة بتتكلم OpenAI.',
     'Gemini with a Google AI Studio key, or any OpenAI-compatible service.'),
    ('إزالة خطك', 'Remove your font'),
    ('إعدادات الترجمة', 'Translation settings'),
    ('إغلاق', 'Close'),
    ('إلغاء', 'Cancel'),
    ('اتترجم %d من %d صفحة%s', '%d of %d pages translated%s'),
    ('اترك هذا العنوان بدون ترجمة حتى لو الترجمة شغالة.',
     'Leave this title untranslated even when translation is on.'),
    ('اختبار الترجمة', 'Test translation'),
    ('اختَر مجلد من الموبايل، زي مكان تنزيل الفصول.',
     'Pick a folder on the phone, like where chapters are downloaded.'),
    ('اختَر ملف خط من التخزين. بيفضل على الموبايل.',
     'Pick a font file from storage. It stays on the phone.'),
    ('ارسم النص المترجم عريض بدل العادي.', 'Draw the translated text bold instead of regular.'),
    ('ارسم لون البلونة الأصلي ورا النص العربي.', "Draw the bubble's original colour behind the Arabic text."),
    ('افتح فصل الأول، وبعدها ارجع هنا.', 'Open a chapter first, then come back here.'),
    ('الترجمة دايماً بتطلع بالعربي.', 'The translation is always in Arabic.'),
    ('التشغيل، لغة الصفحة، وقراءة النص', 'Switches, page language and text reading'),
    ('الخط اللي بيترسم بيه النص العربي.', 'The font the Arabic text is drawn with.'),
    ('الخط والحجم والعرض العريض', 'Font, size and bold'),
    ('الخط', 'Font'),
    ('السريع مجاني وبدون مفتاح. الهجين بيرسم السريع الأول وبعدين يستبدله.',
     'Free needs no key. Hybrid draws the free translation first, then replaces it with the AI one.'),
    ('الصفحات المترجمة', 'Translated pages'),
    ('الفصل الحالي', 'Current chapter'),
    ('الفصل كامل يترجم ويتحفظ للقراءة أوفلاين', 'A whole chapter translated and saved for offline reading'),
    ('الفصل كله بيترجم بالمحرك السريع، لأن حد الذكاء الاصطناعي اليومي مش بيكفي فصل كامل.',
     'A whole chapter runs on the free engine, because the daily AI limit does not cover one.'),
    ('المحرك والمفتاح والاختبار', 'Engine, key and test'),
    ('المحرك', 'Engine'),
    ('المفتاح بيتخزن على الموبايل بس، ومش بيتبعت لحد غير خدمة الترجمة اللي تختارها.',
     'The key is stored on the phone only, and is sent to no one but the translation service you pick.'),
    ('المكان الحالي', 'Current location'),
    ('المكان ده مش قابل للكتابة. اختَر مجلد تاني، أو امنح التطبيق صلاحية كل الملفات.',
     'This folder is not writable. Pick another one, or grant the app all-files access.'),
    ('الموديل', 'Model'),
    ('امسح الخط اللي اخترته وارجع لخط النظام.', 'Remove the font you picked and go back to the system font.'),
    ('امنح التطبيق صلاحية الوصول لكل الملفات عشان يقدر يكتب في المجلد.',
     'Grant the app all-files access so it can write in the folder.'),
    ('انقل ملفات الترجمة لمكان التطبيق الأساسي.', "Move the translation files to the app's own folder."),
    ('بسم الله الرحمن الرحيم', 'In the name of God, the Most Gracious, the Most Merciful'),
    ('بيبعت جملة واحدة للمحرك ويتأكد إن المفتاح شغال.',
     'Sends one sentence to the engine and checks that the key works.'),
    ('بيتحفظ على الموبايل، فتقراه مترجم وانت أوفلاين.',
     'Saved on the phone, so you read it translated while offline.'),
    ('بيحط سجل الصفحات والتوقيتات على الحافظة.', 'Copies the page log and timings to the clipboard.'),
    ('بيمسح الكاش. الفصول المترجمة في مجلدك مش بتتمسح.',
     'Clears the cache. Translated chapters in your own folder are kept.'),
    ('تحميل الصفحات التالية', 'Load the next pages'),
    ('تراخيص الخطوط المضمّنة', 'Bundled font licences'),
    ('تراخيص الخطوط', 'Font licences'),
    ('ترجم الصفحتين اللي بعد الحالية قبل ما توصلهم.',
     'Translate the two pages after the current one before you reach them.'),
    ('ترجم كل صفحة وهي بتتفتح.', 'Translate every page as it opens.'),
    ('ترجمة الصفحات', 'Page translation'),
    ('ترجمة الفصل كله', 'Translate the whole chapter'),
    ('ترجمة تلقائية', 'Automatic translation'),
    ('تعذّر النقل. الملفات لسه في مكانها.', 'The move failed. The files are still where they were.'),
    ('تعذّر تحميل هذا الخط. لم يتغيّر خطك السابق.',
     'This font could not be loaded. Your previous font is unchanged.'),
    ('تغيير المكان', 'Change location'),
    ('تم اختيار المكان.', 'Location set.'),
    ('تم تحميل خطك.', 'Your font is loaded.'),
    ('تم نسخ سجل الترجمة', 'Translation log copied'),
    ('تم نقل $moved ملف للمكان الجديد. افتح الفصل تاني عشان يترسم من هناك.',
     'Moved $moved files to the new location. Open the chapter again so it is drawn from there.'),
    ('تم نقل $moved ملف لذاكرة التطبيق. افتح الفصل تاني عشان يترسم من هناك.',
     'Moved $moved files to the app storage. Open the chapter again so it is drawn from there.'),
    ('جاري الاختبار...', 'Testing...'),
    ('جاري نقل ملفات الترجمة...', 'Moving the translation files...'),
    ('حجم الترجمة', 'Translation size'),
    ('حجم النص جوه البالون.', 'The text size inside the bubble.'),
    ('خط الترجمة وحجمها', 'Translation font and size'),
    ('خط النظام', 'System font'),
    ('خط عريض', 'Bold'),
    ('خط محفوظ على الموبايل. اضغط لاستخدامه.', 'A font saved on the phone. Tap to use it.'),
    ('خط من جهازك', 'A font from your phone'),
    ('خطك المحمّل', 'Your loaded font'),
    ('خطك', 'Your font'),
    ('خلفية بلون البلونة', 'Bubble-coloured background'),
    ('ذاكرة التطبيق', 'App storage'),
    ('ذكاء اصطناعي', 'AI'),
    ('رجوع لذاكرة التطبيق', 'Back to app storage'),
    ('سجل الترجمة', 'Translation log'),
    ('سحابي (جوجل لينس)', 'Cloud (Google Lens)'),
    ('سريع (بدون مفتاح)', 'Free (no key)'),
    ('صورة الصفحة بتتبعت لجوجل لينس.', 'The page image is sent to Google Lens.'),
    ('صورة الصفحة مش بتسيب الموبايل.', 'The page image never leaves the phone.'),
    ('صلاحية كل الملفات', 'All-files access'),
    ('صغير', 'Small'),
    ('عادي', 'Regular'),
    ('على الجهاز', 'On the device'),
    ('قراءة النص من الصفحة', 'Reading the page text'),
    ('كبير', 'Large'),
    ('لا تترجم هذا المانجا', 'Do not translate this manga'),
    ('لغة النص الأصلي', 'Source language'),
    ('لون النص المترجم', 'Translated text colour'),
    ('محرك الترجمة ومفتاحه', 'Translation engine and key'),
    ('مزوّد الخدمة', 'Provider'),
    ('مستخدَم دلوقتي. اضغط لاختيار خط تاني.', 'In use now. Tap to pick another font.'),
    ('مسح الصفحات المترجمة', 'Clear the translated pages'),
    ('معاينة', 'Preview'),
    ('مفتاح الذكاء الاصطناعي', 'AI key'),
    ('مفيش خط محمّل، فبيترسم بخط النظام.', 'No font loaded, so the system font is used.'),
    ('مكان حفظ الصفحات المترجمة', 'Where translated pages are saved'),
    ('مكان ملفات الترجمة', 'Translation files location'),
    ('من ${sourceLanguage.englishName} إلى العربية. متوقفة افتراضياً.',
     'From ${sourceLanguage.englishName} to Arabic. Off by default.'),
    ('نسخ السجل ومسح الصفحات المترجمة', 'Copy the log and clear the translated pages'),
    ('نسخ سجل الترجمة', 'Copy the translation log'),
    ('هجين (الأسرع والأفضل)', 'Hybrid (fastest and best)'),
    ('وقف ترجمة الفصل الجاري.', 'Stop translating the chapter in progress.'),
    ('النص المترجم أبيض دايماً.', 'The translated text is always white.'),
    ('النص المترجم أسود دايماً.', 'The translated text is always black.'),
    ('بياخد لون الكتابة الأصلي من كل بالون، ولو مش واضح بيرجع لأبيض أو أسود.',
     'Takes the original lettering colour from each bubble, and falls back to white or black when it is unclear.'),
    ('أبيض', 'White'),
    ('أسود', 'Black'),
    ('زي الأصل', 'Same as the original'),
]

screen = read(ACTIVITY)
for arabic, english in sorted(ENGLISH, key=lambda pair: len(pair[0]), reverse=True):
    screen = screen.replace(arabic, english)

left = sorted(set(re.findall(r'[\u0600-\u06FF][^\n"]*', screen)))
if left:
    die('the settings screen still has Arabic: %s' % ' | '.join(left[:6]))

# --- 8. the engine row offers Lens, and the reading row steps aside for it
hybrid_option = '                                SettingsChoiceOption(TranslateEngine.HYBRID, "Hybrid (fastest and best)"),'
if screen.count(hybrid_option) != 1:
    die('the engine row is not where it was expected')
screen = screen.replace(hybrid_option, hybrid_option + '\n'
                        '                                SettingsChoiceOption(TranslateEngine.LENS, "Google Lens"),')

old_summary = ('                            summary = "Free needs no key. Hybrid draws the free translation '
               'first, then replaces it with the AI one.",')
if screen.count(old_summary) != 1:
    die('the engine summary is not where it was expected')
screen = screen.replace(old_summary, (
    '                            summary = "Free needs no key. Hybrid adds the AI answer on top. '
    'Google Lens reads the page and translates it in one call.",'))
row_start = screen.find('                    item {\n                        SettingsChoicePreference(\n                            title = "Reading the page text",')
if row_start < 0:
    die('the reading row is not where it was expected')
row_end = screen.find('                                TranslateSettings.setCloudOcr(activity, value)\n                            },\n                        )\n                    }\n', row_start)
if row_end < 0:
    die('the end of the reading row was not found')
row_end += len('                                TranslateSettings.setCloudOcr(activity, value)\n                            },\n                        )\n                    }\n')
row = screen[row_start:row_end]
indented = '\n'.join(('    ' + line) if line.strip() else line for line in row.split('\n'))
wrapped = ('                    // Lens reads and translates in one call, so there is nothing to choose here.\n'
           '                    if (engine != TranslateEngine.LENS) {\n' + indented.rstrip('\n') + '\n                    }\n')
screen = screen[:row_start] + wrapped + screen[row_end:]
write(ACTIVITY, screen)

print('lens: fourth engine wired, page drawn from one Lens call, settings screen in English')
