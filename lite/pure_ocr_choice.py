"""Pure: the page text can be read on the device (Latin or Korean model) or in the cloud (Lens).

The recogniser was fixed to ML Kit's Latin model and the runner always built the on-device
engine, so the cloud engine that already existed could never be reached. Now:
  - the Korean model joins the Latin one, picked by the source language;
  - the reader's OCR mode is a setting (on-device by default), and the runner follows it;
  - the settings screen offers it right under the source-language choice.

The Korean recogniser is the Play Services variant, so its model is downloaded on demand instead
of being packed into the APK; only the thin client (~50 KB) is shipped.
"""
import sys

KOTLIN = 'app/src/main/kotlin/org/skepsun/kototoro'
OCR = KOTLIN + '/reader/mangatranslate/MlKitOcrEngine.kt'
RUNNER = KOTLIN + '/reader/mangatranslate/TranslateRunner.kt'
SETTINGS = KOTLIN + '/reader/mangatranslate/TranslateSettings.kt'
ACTIVITY = KOTLIN + '/reader/mangatranslate/TranslateSettingsActivity.kt'
GRADLE = 'app/build.gradle'


def die(message):
    print('ocr: ' + message)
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
        die('%s: expected %d occurrence(s) of %r, found %d' % (path, count, old[:80], found))
    write(path, text.replace(old, new))


# --- 1. the Korean recogniser --------------------------------------------
rep(GRADLE,
    '	implementation "com.google.android.gms:play-services-mlkit-text-recognition:19.0.2"',
    '	implementation "com.google.android.gms:play-services-mlkit-text-recognition:19.0.2"\n'
    '	implementation "com.google.android.gms:play-services-mlkit-text-recognition-korean:16.0.2"')

rep(OCR,
    'import com.google.mlkit.vision.text.latin.TextRecognizerOptions',
    'import com.google.mlkit.vision.text.korean.KoreanTextRecognizerOptions\n'
    'import com.google.mlkit.vision.text.latin.TextRecognizerOptions')

rep(OCR,
    '''    private val clients = ArrayDeque<TextRecognizer>()
    private val clientsLock = Any()

    private fun obtain(): TextRecognizer = synchronized(clientsLock) {
        clients.removeFirstOrNull()
    } ?: TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)

    private fun give(recognizer: TextRecognizer) {
        synchronized(clientsLock) {
            if (clients.size < OCR_CONCURRENCY) {
                clients.addLast(recognizer)
                return
            }
        }
        runCatching { recognizer.close() }
    }''',
    '''    private val clients = ArrayDeque<TextRecognizer>()
    private val koreanClients = ArrayDeque<TextRecognizer>()
    private val clientsLock = Any()

    /** Korean pages need the Korean model; every other language is read by the Latin one. */
    private fun isKorean(language: String): Boolean = language == "ko"

    private fun obtain(language: String): TextRecognizer = synchronized(clientsLock) {
        if (isKorean(language)) koreanClients.removeFirstOrNull() else clients.removeFirstOrNull()
    } ?: if (isKorean(language)) {
        TextRecognition.getClient(KoreanTextRecognizerOptions.Builder().build())
    } else {
        TextRecognition.getClient(TextRecognizerOptions.DEFAULT_OPTIONS)
    }

    private fun give(recognizer: TextRecognizer, language: String) {
        synchronized(clientsLock) {
            val pool = if (isKorean(language)) koreanClients else clients
            if (pool.size < OCR_CONCURRENCY) {
                pool.addLast(recognizer)
                return
            }
        }
        runCatching { recognizer.close() }
    }''')

rep(OCR,
    '''            return readWith(obtain(), bitmap)''',
    '''            return readWith(obtain(language), bitmap, language)''')

rep(OCR,
    '''    private suspend fun readWith(recognizer: TextRecognizer, bitmap: Bitmap): List<TranslateBlock> =
        withContext(Dispatchers.IO) {
            try {
                readBlocks(recognizer, bitmap)
            } finally {
                give(recognizer)
            }
        }''',
    '''    private suspend fun readWith(
        recognizer: TextRecognizer,
        bitmap: Bitmap,
        language: String,
    ): List<TranslateBlock> =
        withContext(Dispatchers.IO) {
            try {
                readBlocks(recognizer, bitmap)
            } finally {
                give(recognizer, language)
            }
        }''')

# --- 2. the setting ------------------------------------------------------
rep(SETTINGS,
    '    private const val KEY_BOLD = "translate_bold"',
    '    private const val KEY_BOLD = "translate_bold"\n'
    '    private const val KEY_CLOUD_OCR = "translate_cloud_ocr"')

rep(SETTINGS,
    '    /** Draw the translated text bold. */',
    '''    /**
     * Read the page text in the cloud (Google Lens) instead of on the phone. Off by default: the
     * on-device recogniser never sends the page image anywhere.
     */
    fun isCloudOcr(context: Context): Boolean = init(context).getBoolean(KEY_CLOUD_OCR, false)

    fun setCloudOcr(context: Context, cloud: Boolean) {
        init(context).edit().putBoolean(KEY_CLOUD_OCR, cloud).apply()
    }

    /** Draw the translated text bold. */''')

# --- 3. the runner follows the setting -----------------------------------
rep(RUNNER,
    '    private val engine = PageTranslationEngine(MlKitOcrEngine())',
    '''    /** Two engines, built once each: the on-device recogniser and the cloud one. */
    private val onDeviceEngine by lazy { PageTranslationEngine(MlKitOcrEngine()) }
    private val cloudEngine by lazy { PageTranslationEngine(LensOcrEngine()) }

    private fun engine(context: android.content.Context): PageTranslationEngine =
        if (TranslateSettings.isCloudOcr(context)) cloudEngine else onDeviceEngine''')

rep(RUNNER,
    'val read = engine.read(page_, TranslateSettings.sourceCode(context), priority = !queued)',
    'val read = engine(context).read(page_, TranslateSettings.sourceCode(context), priority = !queued)')

rep(RUNNER,
    'val blocks = engine.dedupe(rawBlocks)',
    'val blocks = engine(context).dedupe(rawBlocks)')

rep(RUNNER,
    '                        val translatedBlocks = engine.translateBlocks(',
    '                        val translatedBlocks = engine(context).translateBlocks(')

# --- 4. the switch in the settings screen --------------------------------
rep(ACTIVITY,
    '''            TranslateSettings.SourceLanguage.entries.forEach { option ->
                EngineChoice(
                    title = option.arabicName,
                    subtitle = option.englishName,
                    selected = sourceLanguage == option,
                ) {
                    sourceLanguage = option
                    TranslateSettings.setSourceLanguage(activity, option)
                }
            }''',
    '''            TranslateSettings.SourceLanguage.entries.forEach { option ->
                EngineChoice(
                    title = option.arabicName,
                    subtitle = option.englishName,
                    selected = sourceLanguage == option,
                ) {
                    sourceLanguage = option
                    TranslateSettings.setSourceLanguage(activity, option)
                }
            }
            Text(
                "قراءة النص من الصفحة",
                style = MaterialTheme.typography.bodyLarge,
                modifier = Modifier.padding(top = 12.dp),
            )
            Text(
                "Where the page text is read. On the device the page image never leaves the phone; " +
                    "the cloud reader sends it to Google Lens.",
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.padding(top = 2.dp),
            )
            EngineChoice(
                title = "على الجهاز",
                subtitle = "On the device. Free, and the page never leaves the phone.",
                selected = !cloudOcr,
            ) {
                cloudOcr = false
                TranslateSettings.setCloudOcr(activity, false)
            }
            EngineChoice(
                title = "سحابي (جوجل لينس)",
                subtitle = "Cloud, through Google Lens. Sends the page image off the phone.",
                selected = cloudOcr,
            ) {
                cloudOcr = true
                TranslateSettings.setCloudOcr(activity, true)
            }''')

rep(ACTIVITY,
    '    var sourceLanguage by remember { mutableStateOf(TranslateSettings.sourceLanguage(activity)) }',
    '    var sourceLanguage by remember { mutableStateOf(TranslateSettings.sourceLanguage(activity)) }\n'
    '    var cloudOcr by remember { mutableStateOf(TranslateSettings.isCloudOcr(activity)) }')

print('ocr: Korean + Latin on-device models, cloud Lens reachable, switch in card 1')
