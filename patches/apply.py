#!/usr/bin/env python3
"""Pure patch set.

Usage: python3 patches/apply.py <repo-root> <upstream-src>

Turns a clean Kototoro v2.8.2 checkout into the Pure build:
manga-only, Arabic/English, arm64 only, Ahmed's icon, no upscaling, no torrent.
Every step asserts, so a drifted upstream fails loudly instead of shipping a
half-patched tree.
"""
import os
import re
import shutil
import sys

REPO = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else '.')
SRC = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else 'src')
FILES = os.path.join(REPO, 'patches', 'files')


def rd(p):
    with open(p, encoding='utf-8') as f:
        return f.read()


def wr(p, s):
    with open(p, 'w', encoding='utf-8') as f:
        f.write(s)


def rep(path, old, new, count=1):
    s = rd(path)
    assert old in s, '%s: pattern not found: %r' % (path, old[:80])
    s = s.replace(old, new, count)
    wr(path, s)


def step(msg):
    print('[pure] ' + msg)


# ---------------------------------------------------------------- build config
bg = os.path.join(SRC, 'app/build.gradle')
rep(bg,
    "requestedTaskNames.any { it.contains('debug') } &&",
    "requestedTaskNames.any { it.contains('debug') || it.contains('benchmark') } &&")

rep(bg, """		benchmark {
			initWith release
			buildConfigField 'boolean', 'LAN_SYNC_AVAILABLE', 'false'
			signingConfig = signingConfigs.debug
""", """		benchmark {
			initWith release
			applicationIdSuffix = '.pure'
			buildConfigField 'boolean', 'LAN_SYNC_AVAILABLE', 'false'
			signingConfig = project.hasProperty('RELEASE_STORE_FILE') ? signingConfigs.release : null
""")

rep(bg, """		androidResources {
			// https://issuetracker.google.com/issues/408030127
			generateLocaleConfig = false
		}""", """		androidResources {
			// https://issuetracker.google.com/issues/408030127
			generateLocaleConfig = false
			// Pure ships Arabic and English only; the full locale table is ~18 MB on its own.
			localeFilters += ['ar', 'en']
		}""")

s = rd(bg)
n0 = len(s)
s = re.sub(r'\n[ \t]*externalNativeBuild \{\s*cmake \{[^{}]*\}\s*\}', '', s)
assert len(s) < n0, 'externalNativeBuild block not found'
lines = [l for l in s.split('\n') if 'jlibtorrent' not in l or l.lstrip().startswith('//')]
s = '\n'.join(l for l in lines if 'RealCUGAN-ncnn-Android' not in l)
wr(bg, s)
step('build.gradle: arm64 benchmark, .pure id, ar/en only, no upscaler/torrent deps')

# The app module is big enough that the stock 6 GB Kotlin daemon runs out of heap on a hosted
# runner (the first Pure build died with OutOfMemoryError in the back end).
gp = os.path.join(SRC, 'gradle.properties')
rep(gp, 'org.gradle.jvmargs=-Xmx6144M', 'org.gradle.jvmargs=-Xmx8192M -XX:MaxMetaspaceSize=2g')
rep(gp, 'kotlin.daemon.jvmargs=-Xmx6144M', 'kotlin.daemon.jvmargs=-Xmx8192M -XX:MaxMetaspaceSize=2g')
step('gradle.properties: 8 GB for the Kotlin daemon')

# ------------------------------------------------------------- app identity
for f in ('app/src/main/res/values/strings.xml',):
    p = os.path.join(SRC, f)
    s = rd(p)
    s2 = re.sub(r'(<string name="app_name"[^>]*>)[^<]*(</string>)', r'\1Pure\2', s, count=1)
    assert s2 != s, 'app_name not found in ' + f
    wr(p, s2)

# sync authorities are generated from the application id (variant.makeResValueKey),
# so the .pure applicationId already gives Pure its own authorities.
step('app name Pure')

# ------------------------------------------------------------------- stripping
K = os.path.join(SRC, 'app/src/main/kotlin/org/skepsun/kototoro')
for rel in ('org/skepsun/kototoro/reader/translate/data/RealEsrganNcnnEngine.kt',
            'org/skepsun/kototoro/reader/translate/data/RealCuganNcnnEngine.kt',
            'org/skepsun/kototoro/video/data/TorrentStreamService.kt',
            'eu/kanade/tachiyomi/torrentutils/TorrentUtils.kt'):
    dst = os.path.join(SRC, 'app/src/main/kotlin', rel)
    src = os.path.join(FILES, os.path.basename(rel))
    assert os.path.exists(src), 'missing stub ' + src
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)
step('upscalers and torrent stubbed out')

# ----------------------------------------------------------------------- icons
try:
    from PIL import Image, ImageDraw
except ImportError:
    os.system(sys.executable + ' -m pip install --quiet pillow')
    from PIL import Image, ImageDraw

RES = os.path.join(SRC, 'app/src/main/res')
icon = Image.open(os.path.join(REPO, 'assets/pure-icon-1024.png')).convert('RGBA')
bgc = icon.getpixel((512, 60))
bg_hex = '#%02X%02X%02X' % bgc[:3]
densities = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
fg_sizes = {'mdpi': 108, 'hdpi': 162, 'xhdpi': 216, 'xxhdpi': 324, 'xxxhdpi': 432}
for d, size in densities.items():
    dpath = os.path.join(RES, 'mipmap-' + d)
    os.makedirs(dpath, exist_ok=True)
    icon.resize((size, size), Image.LANCZOS).convert('RGB').save(
        os.path.join(dpath, 'ic_launcher.webp'), 'WEBP', quality=95, method=6)
    big = icon.resize((size * 4, size * 4), Image.LANCZOS)
    mask = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    rnd = Image.new('RGBA', (size * 4, size * 4), (0, 0, 0, 0))
    rnd.paste(big, (0, 0), mask)
    rnd.resize((size, size), Image.LANCZOS).save(
        os.path.join(dpath, 'ic_launcher_round.webp'), 'WEBP', quality=95, method=6)
    fsize = fg_sizes[d]
    fg = Image.new('RGBA', (fsize, fsize), (0, 0, 0, 0))
    inner = int(fsize * 0.66)
    art = icon.resize((inner, inner), Image.LANCZOS)
    # Drop the icon's own blue plate from the foreground layer: the adaptive background paints it,
    # and keeping it would leave the plate's rounded corners visible inside the mask.
    px = art.load()
    for yy in range(art.size[1]):
        for xx in range(art.size[0]):
            r, g, b, a = px[xx, yy]
            if a and abs(r - bgc[0]) < 34 and abs(g - bgc[1]) < 34 and abs(b - bgc[2]) < 34:
                px[xx, yy] = (r, g, b, 0)
    off = (fsize - inner) // 2
    fg.paste(art, (off, off), art)
    fg.save(os.path.join(dpath, 'ic_launcher_foreground.webp'), 'WEBP', quality=95, method=6)

wr(os.path.join(RES, 'values/ic_launcher_background.xml'),
   '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
   '    <color name="ic_launcher_background">%s</color>\n</resources>\n' % bg_hex)
for name in ('ic_launcher.xml', 'ic_launcher_round.xml'):
    wr(os.path.join(RES, 'mipmap-anydpi-v26', name),
       '<?xml version="1.0" encoding="utf-8"?>\n'
       '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
       '    <background android:drawable="@color/ic_launcher_background"/>\n'
       '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
       '</adaptive-icon>\n')
step('launcher icons from assets/pure-icon-1024.png (background %s)' % bg_hex)

# ------------------------------------------- translation bubble keeps its colour
PROC = os.path.join(SRC, 'app/src/main/kotlin/org/skepsun/kototoro/reader/translate/domain/ReaderPageTranslationProcessor.kt')
shutil.copyfile(os.path.join(FILES, 'KotoBubbleFill.kt'),
                os.path.join(SRC, 'app/src/main/kotlin/org/skepsun/kototoro/reader/translate/domain/KotoBubbleFill.kt'))
rep(PROC,
    '    private var lastResolvedOcrPipelineStrategy: String = OCR_STRATEGY_PAGE_DET_REC',
    '''    private var lastResolvedOcrPipelineStrategy: String = OCR_STRATEGY_PAGE_DET_REC
    /** Colour sampled from the page under the bubble being drawn (Pure). */
    private var currentFill: Int = Color.WHITE
    /** Fill sampled for each bubble, keyed by input index, so the text pass picks matching ink. */
    private val bubbleFill = HashMap<Int, Int>()''')
rep(PROC,
    '        color = style.ink.color(readerTranslationRenderStyle() == ReaderTranslationRenderStyle.COMPACT_OVERLAY)',
    '''        color = if (readerTranslationRenderStyle() == ReaderTranslationRenderStyle.COMPACT_OVERLAY) {
            style.ink.color(true)
        } else {
            KotoBubbleFill.textColorFor(currentFill)
        }''')
rep(PROC, '                drawBubbleBackground(canvas, bubble)',
          '                drawBubbleBackground(canvas, bubble, target)')
rep(PROC,
    '''    private fun drawBubbleBackground(canvas: Canvas, bubble: PreparedBubble) {
        val roundRadius = dp(6f).toFloat()
        val paint = when (readerTranslationRenderStyle()) {
            ReaderTranslationRenderStyle.REPLACE -> bubblePaint
            ReaderTranslationRenderStyle.COMPACT_OVERLAY -> compactOverlayPaint
        }''',
    '''    private fun drawBubbleBackground(canvas: Canvas, bubble: PreparedBubble, source: Bitmap) {
        val roundRadius = dp(6f).toFloat()
        val paint = when (readerTranslationRenderStyle()) {
            ReaderTranslationRenderStyle.REPLACE -> bubblePaint
            ReaderTranslationRenderStyle.COMPACT_OVERLAY -> compactOverlayPaint
        }
        if (readerTranslationRenderStyle() == ReaderTranslationRenderStyle.REPLACE) {
            // Pure: the bubble keeps the colour of the art it covers.
            val sampled = KotoBubbleFill.sample(source, bubble.rect)
            bubbleFill[bubble.inputIndex] = sampled
            paint.color = sampled
            paint.alpha = 242
        }''')
rep(PROC,
    '''    private fun drawBubbleText(canvas: Canvas, bubble: PreparedBubble): Boolean {
        if (bubble.segments.isNotEmpty()) {''',
    '''    private fun drawBubbleText(canvas: Canvas, bubble: PreparedBubble): Boolean {
        if (readerTranslationRenderStyle() == ReaderTranslationRenderStyle.REPLACE) {
            // Ink has to match the fill this bubble got in the background pass.
            currentFill = bubbleFill[bubble.inputIndex] ?: Color.WHITE
            bubble.layout?.paint?.color = KotoBubbleFill.textColorFor(currentFill)
        }
        if (bubble.segments.isNotEmpty()) {''')
step('translation bubbles keep the page colour, with contrasting ink')

# ---------------------------------------------------------------- manga only
# The app already knows how to present itself as manga-only (the upstream pure edition's
# UiEditionPolicy.mangaOnly drives the source picker, favourites filter, TVBox and schedule).
# Pure keeps the standard edition's runtime (translation stays on) and only flips that policy.
PROFILE = os.path.join(SRC, 'app/src/standard/kotlin/org/skepsun/kototoro/core/edition/EditionProfile.kt')
wr(PROFILE, '''package org.skepsun.kototoro.core.edition

import org.skepsun.kototoro.core.ui.edition.UiEditionPolicy

object EditionProfile {
    const val isPure: Boolean = false

    /**
     * Pure: manga only. The standard runtime is kept (translation stays on), and the UI is told to
     * present manga only, so the video and novel sources are never offered.
     */
    val uiPolicy: UiEditionPolicy = UiEditionPolicy.Standard.copy(mangaOnly = true)
}
''')
step('manga only: video and novel sources hidden from the UI')

# ------------------------------------------------- selected chapter: navy frame
# Ahmed, 2026-12-21: a selected chapter is outlined in a dark navy frame, not tinted.
CARD = os.path.join(SRC, 'core-ui/src/commonMain/kotlin/org/skepsun/kototoro/core/ui/chapters/ChapterItemCard.kt')
rep(CARD, 'import androidx.compose.foundation.background\n',
    'import androidx.compose.foundation.background\nimport androidx.compose.foundation.border\n')
rep(CARD, 'import androidx.compose.ui.draw.clip\n',
    'import androidx.compose.ui.draw.clip\n'
    + ('' if 'import androidx.compose.ui.graphics.Color\n' in rd(CARD) else 'import androidx.compose.ui.graphics.Color\n')
    + 'import androidx.compose.ui.graphics.luminance\n')
rep(CARD,
    '/** Resolved presentation only; chapter identity, resources and persistence stay in each host. */',
    '''/**
 * The frame around a selected chapter: near-black navy on a light surface, a lighter navy on a
 * dark one, because a near-black line disappears into the dark surface.
 */
@Composable
private fun selectionOutline(): Color =
    if (MaterialTheme.colorScheme.surface.luminance() < 0.5f) Color(0xFF8FA9CE) else Color(0xFF0D1B2A)

/** Resolved presentation only; chapter identity, resources and persistence stay in each host. */''')
rep(CARD,
    '''                isSelected -> Modifier.background(
                    MaterialTheme.colorScheme.primaryContainer.copy(alpha = .5f), RoundedCornerShape(8.dp))''',
    '''                // Pure: a deliberate dark navy frame around the row instead of a pale fill.
                isSelected -> Modifier.border(
                    BorderStroke(2.dp, selectionOutline()), RoundedCornerShape(8.dp))''')
rep(CARD,
    '''            containerColor = when {
                isSelected -> MaterialTheme.colorScheme.primaryContainer.copy(alpha = contentAlpha)''',
    '''            containerColor = when {''')
rep(CARD,
    '''            isSelected -> BorderStroke(4.dp, MaterialTheme.colorScheme.primary.copy(alpha = contentAlpha))''',
    '''            // Pure: selection is a deliberate dark frame, not a fill, so the artwork stays readable.
            isSelected -> BorderStroke(3.dp, selectionOutline())''')
rep(CARD,
    '''                if (isSelected) {
                    Box(
                        Modifier.matchParentSize().background(
                            MaterialTheme.colorScheme.primary.copy(alpha = .3f * contentAlpha),
                        ),
                    )
                }
''', '')
step('selected chapter wears a navy frame (list 2dp, grid 3dp)')

print('[pure] done')
