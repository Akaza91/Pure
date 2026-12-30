"""Pure: the translated text takes the colour of the original lettering.

Ahmed's page had orange lettering in a black bubble and the Arabic came out plain white. The
colour is now a setting (white / black / same as the original, the last one by default), and in
that mode the renderer reads the lettering colour from each block: the bubble is the dominant
colour inside the block's box, and the text is the dominant colour of the pixels that are not
bubble. When that sample is not trustworthy -- too few pixels, no clear text mass, or too little
contrast against the bubble -- the old black-or-white choice stands, so a page can never end up
with unreadable text.

RENDER_VERSION moves so a cached page drawn in the old colour is drawn again.
"""
import sys

KOTLIN = 'app/src/main/kotlin/org/skepsun/kototoro'
SETTINGS = KOTLIN + '/reader/mangatranslate/TranslateSettings.kt'
RENDERER = KOTLIN + '/reader/mangatranslate/TranslateRenderer.kt'
RUNNER = KOTLIN + '/reader/mangatranslate/TranslateRunner.kt'
CACHE = KOTLIN + '/reader/mangatranslate/TranslateCache.kt'
ACTIVITY = KOTLIN + '/reader/mangatranslate/TranslateSettingsActivity.kt'


def die(message):
    print('text-colour: ' + message)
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
    '    /** The languages a page can be written in. The translation always comes out in Arabic. */',
    '''    /** What colour the translated text is drawn in. */
    enum class TextColor {
        WHITE,
        BLACK,

        /** Read the lettering colour off each bubble and draw the translation in it. */
        ORIGINAL,
    }

    /** The languages a page can be written in. The translation always comes out in Arabic. */''')

rep(SETTINGS,
    '    private const val KEY_CLOUD_OCR = "translate_cloud_ocr"',
    '    private const val KEY_CLOUD_OCR = "translate_cloud_ocr"\n'
    '    private const val KEY_TEXT_COLOR = "translate_text_color"')

rep(SETTINGS,
    '    /** Draw the translated text bold. */',
    '''    /** The colour of the translated text; by default the colour the page already used. */
    fun textColor(context: Context): TextColor = runCatching {
        TextColor.valueOf(
            init(context).getString(KEY_TEXT_COLOR, TextColor.ORIGINAL.name) ?: TextColor.ORIGINAL.name,
        )
    }.getOrDefault(TextColor.ORIGINAL)

    fun setTextColor(context: Context, mode: TextColor) {
        init(context).edit().putString(KEY_TEXT_COLOR, mode.name).apply()
    }

    /** Draw the translated text bold. */''')

# --- 2. the renderer ------------------------------------------------------
rep(RENDERER,
    '''        typeface: Typeface = Typeface.create("sans-serif", Typeface.NORMAL),
        scale: Float = 1f,
    ): Pair<Bitmap, Report> {''',
    '''        typeface: Typeface = Typeface.create("sans-serif", Typeface.NORMAL),
        scale: Float = 1f,
        textColorMode: TranslateSettings.TextColor = TranslateSettings.TextColor.ORIGINAL,
    ): Pair<Bitmap, Report> {''')

rep(RENDERER,
    '            val item = layoutBlock(group.text, group.rect, pad, typeface, scale, fillColor) ?: continue',
    '            // The lettering colour this bubble already used, when he asked for it.\n'
    '            val inkColor = resolveInkColor(source, group.rect, fillColor, textColorMode)\n'
    '            val item = layoutBlock(group.text, group.rect, pad, typeface, scale, fillColor, inkColor)\n'
    '                ?: continue')

rep(RENDERER,
    '''        typeface: Typeface,
        scale: Float,
        fillColor: Int,
    ): Placed? {''',
    '''        typeface: Typeface,
        scale: Float,
        fillColor: Int,
        inkColor: Int,
    ): Placed? {''')

rep(RENDERER,
    '''            // White Arabic on a dark bubble, black on a light one.
            color = textColorFor(fillColor)''',
    '''            // White, black, or the colour the original lettering used in this bubble.
            color = inkColor''')

rep(RENDERER,
    '    /** Black or white text, whichever contrasts more with [fillColor]. */',
    '''    /** The ink for one block: his choice, or the page's own lettering colour when it can be read. */
    private fun resolveInkColor(
        source: Bitmap,
        rect: RectF,
        fillColor: Int,
        mode: TranslateSettings.TextColor,
    ): Int = when (mode) {
        TranslateSettings.TextColor.WHITE -> Color.WHITE
        TranslateSettings.TextColor.BLACK -> Color.BLACK
        TranslateSettings.TextColor.ORIGINAL -> sampleTextColor(source, rect, fillColor) ?: textColorFor(fillColor)
    }

    /**
     * The colour of the lettering inside [rect]: the dominant colour among the pixels that are not
     * the bubble itself. The bubble colour was already sampled, so anything far enough from it is
     * lettering. Strokes are a minority and anti-aliasing spreads them over neighbouring shades, so
     * a single exact bucket never holds them: the strongest shade is taken as a seed and every
     * shade within reach is merged into it, and the merged mass has to be a real share of the
     * lettering before it counts. Returns null when the sample cannot be trusted -- too few pixels
     * looked at, almost nothing that is not bubble, no shade holding enough of it, or too little
     * contrast against the bubble to read -- and the caller then falls back to black or white.
     */
    private fun sampleTextColor(source: Bitmap, rect: RectF, fillColor: Int): Int? = runCatching {
        val left = rect.left.toInt().coerceIn(0, source.width - 1)
        val top = rect.top.toInt().coerceIn(0, source.height - 1)
        val right = rect.right.toInt().coerceIn(left + 1, source.width)
        val bottom = rect.bottom.toInt().coerceIn(top + 1, source.height)
        val stepX = max(1, (right - left) / 48)
        val stepY = max(1, (bottom - top) / 48)
        // bucket -> [count, red sum, green sum, blue sum]
        val buckets = HashMap<Int, LongArray>()
        var looked = 0
        var lettering = 0
        var y = top
        while (y < bottom) {
            var x = left
            while (x < right) {
                val pixel = source.getPixel(x, y)
                if (Color.alpha(pixel) >= 128) {
                    looked++
                    if (farFrom(pixel, fillColor)) {
                        lettering++
                        val red = Color.red(pixel)
                        val green = Color.green(pixel)
                        val blue = Color.blue(pixel)
                        val key = ((red shr 3) shl 10) or ((green shr 3) shl 5) or (blue shr 3)
                        val bucket = buckets.getOrPut(key) { LongArray(4) }
                        bucket[0]++
                        bucket[1] += red
                        bucket[2] += green
                        bucket[3] += blue
                    }
                }
                x += stepX
            }
            y += stepY
        }
        if (looked < 400) return@runCatching null
        if (lettering < 24 || lettering < looked / 50) return@runCatching null
        val ranked = buckets.entries.sortedByDescending { it.value[0] }
        val merged = HashSet<Int>()
        for (seedEntry in ranked.take(6)) {
            val seed = bucketColor(seedEntry.key)
            var mass = 0L
            var reds = 0L
            var greens = 0L
            var blues = 0L
            for (entry in ranked) {
                if (entry.key in merged) continue
                if (colorDistance(bucketColor(entry.key), seed) <= 64) {
                    mass += entry.value[0]
                    reds += entry.value[1]
                    greens += entry.value[2]
                    blues += entry.value[3]
                    merged += entry.key
                }
            }
            if (mass < lettering * 0.2) continue
            val ink = Color.rgb((reds / mass).toInt(), (greens / mass).toInt(), (blues / mass).toInt())
            if (contrastRatio(ink, fillColor) < 2.5) continue
            return@runCatching ink
        }
        null
    }.getOrNull()

    /** A bucket key packs three five-bit channels back into a colour. */
    private fun bucketColor(key: Int): Int = Color.rgb(
        ((key shr 10) and 31) shl 3,
        ((key shr 5) and 31) shl 3,
        (key and 31) shl 3,
    )

    private fun colorDistance(first: Int, second: Int): Int = max(
        Math.abs(Color.red(first) - Color.red(second)),
        max(
            Math.abs(Color.green(first) - Color.green(second)),
            Math.abs(Color.blue(first) - Color.blue(second)),
        ),
    )

    /** True when [pixel] is clearly not [fillColor], so it can be lettering. */
    private fun farFrom(pixel: Int, fillColor: Int): Boolean {
        val dr = Math.abs(Color.red(pixel) - Color.red(fillColor))
        val dg = Math.abs(Color.green(pixel) - Color.green(fillColor))
        val db = Math.abs(Color.blue(pixel) - Color.blue(fillColor))
        return max(dr, max(dg, db)) > 56
    }

    /** WCAG contrast ratio between two colours, 1 (identical) to 21 (black on white). */
    private fun contrastRatio(first: Int, second: Int): Double {
        fun linear(channel: Int): Double {
            val srgb = channel / 255.0
            return if (srgb <= 0.03928) srgb / 12.92 else Math.pow((srgb + 0.055) / 1.055, 2.4)
        }
        fun luminance(color: Int): Double = 0.2126 * linear(Color.red(color)) +
            0.7152 * linear(Color.green(color)) +
            0.0722 * linear(Color.blue(color))
        val a = luminance(first)
        val b = luminance(second)
        val lighter = max(a, b)
        val darker = min(a, b)
        return (lighter + 0.05) / (darker + 0.05)
    }

    /** Black or white text, whichever contrasts more with [fillColor]. */''')

# --- 3. the two places that draw a page ----------------------------------
rep(RUNNER,
    '''            val (image, _) = TranslateRenderer.render(
                source, hit.first, overlay, TranslateSettings.typeface(context), TranslateSettings.size(context).scale,
            )''',
    '''            val (image, _) = TranslateRenderer.render(
                source, hit.first, overlay, TranslateSettings.typeface(context), TranslateSettings.size(context).scale,
                TranslateSettings.textColor(context),
            )''')

rep(RUNNER,
    '''        val (rendered, report) = TranslateRenderer.render(
            source,
            blocks,
            overlay,
            TranslateSettings.typeface(context),
            TranslateSettings.size(context).scale,
        )''',
    '''        val (rendered, report) = TranslateRenderer.render(
            source,
            blocks,
            overlay,
            TranslateSettings.typeface(context),
            TranslateSettings.size(context).scale,
            TranslateSettings.textColor(context),
        )''')

# a cached page drawn in the old ink has to be drawn again
rep(CACHE, 'const val RENDER_VERSION = 6', 'const val RENDER_VERSION = 7')

# --- 4. the row in the font page -----------------------------------------
rep(ACTIVITY,
    '''                    item {
                        SettingsSwitchPreference(
                            title = "خط عريض",''',
    '''                    item {
                        SettingsChoicePreference(
                            title = "لون النص المترجم",
                            value = textColorMode,
                            options = listOf(
                                SettingsChoiceOption(TranslateSettings.TextColor.WHITE, "أبيض"),
                                SettingsChoiceOption(TranslateSettings.TextColor.BLACK, "أسود"),
                                SettingsChoiceOption(TranslateSettings.TextColor.ORIGINAL, "زي الأصل"),
                            ),
                            summary = when (textColorMode) {
                                TranslateSettings.TextColor.WHITE -> "النص المترجم أبيض دايماً."
                                TranslateSettings.TextColor.BLACK -> "النص المترجم أسود دايماً."
                                TranslateSettings.TextColor.ORIGINAL ->
                                    "بياخد لون الكتابة الأصلي من كل بالون، ولو مش واضح بيرجع لأبيض أو أسود."
                            },
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_format_size),
                            onValueChange = { option ->
                                textColorMode = option
                                TranslateSettings.setTextColor(activity, option)
                            },
                        )
                    }
                    item {
                        SettingsSwitchPreference(
                            title = "خط عريض",''')

rep(ACTIVITY,
    '    var bold by remember { mutableStateOf(TranslateSettings.isBold(activity)) }',
    '    var bold by remember { mutableStateOf(TranslateSettings.isBold(activity)) }\n'
    '    var textColorMode by remember { mutableStateOf(TranslateSettings.textColor(activity)) }')

print('text-colour: white / black / same as the original, sampled per bubble')
