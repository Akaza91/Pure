"""Pure: the source language becomes a setting, and the translated text can be bold.

The translator was written for English pages into Arabic. The source is now a choice
(Korean, English, French), stored like the other settings and defaulting to English, so a
fresh install behaves exactly as before. Arabic stays the target.

Bold is a new switch next to the font: the bundled faces are already bold, so it mostly
matters for the system font, and it is applied where the typeface is built so every draw
path (reader, chapter run, preview) picks it up.
"""
import sys

KOTLIN = 'app/src/main/kotlin/org/skepsun/kototoro'
SETTINGS = KOTLIN + '/reader/mangatranslate/TranslateSettings.kt'
RUNNER = KOTLIN + '/reader/mangatranslate/TranslateRunner.kt'
CACHE = KOTLIN + '/reader/mangatranslate/TranslateCache.kt'
AI = KOTLIN + '/reader/mangatranslate/AiTranslator.kt'
SCREEN = KOTLIN + '/settings/compose/ReaderSettingsScreen.kt'
ACTIVITY = KOTLIN + '/reader/mangatranslate/TranslateSettingsActivity.kt'


def die(message):
    print('language: ' + message)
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


# --- 1. the setting -------------------------------------------------------
rep(SETTINGS,
    '    const val SOURCE_LANGUAGE = "en"\n    const val TARGET_LANGUAGE = "ar"',
    '''    /** Kept for callers that still want the old default; the live value is [sourceCode]. */
    const val SOURCE_LANGUAGE = "en"
    const val TARGET_LANGUAGE = "ar"

    /** The languages a page can be written in. The translation always comes out in Arabic. */
    enum class SourceLanguage(val code: String, val arabicName: String, val englishName: String) {
        KOREAN("ko", "الكورية", "Korean"),
        ENGLISH("en", "الإنجليزية", "English"),
        FRENCH("fr", "الفرنسية", "French"),
        ;

        companion object {
            fun of(code: String?): SourceLanguage =
                entries.firstOrNull { it.code == code } ?: ENGLISH
        }
    }''')

rep(SETTINGS,
    '    private const val KEY_STORAGE = "translate_storage_path"',
    '    private const val KEY_STORAGE = "translate_storage_path"\n'
    '    private const val KEY_SOURCE_LANG = "translate_source_lang"\n'
    '    private const val KEY_BOLD = "translate_bold"')

rep(SETTINGS,
    '    /** The typeface for the chosen font, loaded once per process. */',
    '''    /** The language the page is written in; English until he picks another one. */
    fun sourceLanguage(context: Context): SourceLanguage =
        SourceLanguage.of(init(context).getString(KEY_SOURCE_LANG, SourceLanguage.ENGLISH.code))

    fun setSourceLanguage(context: Context, language: SourceLanguage) {
        init(context).edit().putString(KEY_SOURCE_LANG, language.code).apply()
    }

    /** The bare code the translator and the OCR engine take. */
    fun sourceCode(context: Context): String = sourceLanguage(context).code

    /** Draw the translated text bold. */
    fun isBold(context: Context): Boolean = init(context).getBoolean(KEY_BOLD, false)

    fun setBold(context: Context, bold: Boolean) {
        init(context).edit().putBoolean(KEY_BOLD, bold).apply()
        invalidateTypeface()
    }

    /** The typeface for the chosen font, loaded once per process. */''')

# bold is applied where the typeface is built, so every draw path follows it
rep(SETTINGS,
    '        val loaded = when (chosen) {',
    '        var loaded = when (chosen) {')

rep(SETTINGS,
    '        cachedTypeface?.let { if (cachedFont == chosen) return it }',
    '        val wantBold = isBold(context)\n'
    '        cachedTypeface?.let { if (cachedFont == chosen && cachedBold == wantBold) return it }')

rep(SETTINGS,
    '        cachedFont = chosen\n        cachedTypeface = loaded',
    '        cachedFont = chosen\n'
    '        if (wantBold) {\n'
    '            loaded = android.graphics.Typeface.create(loaded, android.graphics.Typeface.BOLD)\n'
    '        }\n'
    '        cachedBold = wantBold\n'
    '        cachedTypeface = loaded')

# --- 2. every place that used the constant -------------------------------
rep(RUNNER,
    'val read = engine.read(page_, TranslateSettings.SOURCE_LANGUAGE, priority = !queued)',
    'val read = engine.read(page_, TranslateSettings.sourceCode(context), priority = !queued)')

rep(RUNNER,
    '''                        val translatedBlocks = engine.translateBlocks(
                            blocks,
                            TranslateSettings.SOURCE_LANGUAGE,
                            TranslateSettings.TARGET_LANGUAGE,
                        )''',
    '''                        val translatedBlocks = engine.translateBlocks(
                            blocks,
                            TranslateSettings.sourceCode(context),
                            TranslateSettings.TARGET_LANGUAGE,
                        )''')

rep(RUNNER,
    'ai.translate(config, blocks.map { it.original }).also {',
    'ai.translate(config, blocks.map { it.original }, TranslateSettings.sourceLanguage(context).englishName).also {')

rep(CACHE,
    'val raw = "$VERSION|$pageId|${TranslateSettings.SOURCE_LANGUAGE}|${TranslateSettings.TARGET_LANGUAGE}|$overlay|$engine"',
    'val raw = "$VERSION|$pageId|${TranslateSettings.sourceCode(appContext)}|'
    '${TranslateSettings.TARGET_LANGUAGE}|$overlay|$engine"')

# --- 3. the AI prompt names the language he actually picked ---------------
rep(AI,
    '    suspend fun translate(config: AiConfig, texts: List<String>): List<String> = withContext(Dispatchers.IO) {',
    '    suspend fun translate(\n'
    '        config: AiConfig,\n'
    '        texts: List<String>,\n'
    '        sourceName: String = "English",\n'
    '    ): List<String> = withContext(Dispatchers.IO) {')

rep(AI, 'val prompt = buildPrompt(unique)', 'val prompt = buildPrompt(unique, sourceName)')

rep(AI,
    '    private fun buildPrompt(texts: List<String>): String {',
    '    private fun buildPrompt(texts: List<String>, sourceName: String = "English"): String {')

rep(AI,
    'return "You translate a manga page from English into Arabic. Each numbered line is one " +',
    'return "You translate a manga page from $sourceName into Arabic. Each numbered line is one " +')

# --- 4. the two sentences that said "English to Arabic" -------------------
rep(SCREEN,
    'summary = "Translate pages from English to Arabic",',
    'summary = "Translate pages from the language you pick to Arabic",')

rep(SETTINGS,
    '    private var cachedTypeface: android.graphics.Typeface? = null',
    '    private var cachedBold = false\n'
    '    private var cachedTypeface: android.graphics.Typeface? = null')

need_activity = read(ACTIVITY)
if 'English to Arabic' in need_activity:
    die('the settings screen still says English to Arabic')

print('language: source language (ko/en/fr) stored and used, bold switch wired, prompt follows the choice')
