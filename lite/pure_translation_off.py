"""Pure item 9: translation is off when a title is opened, and the reader button turns it on.

Same change as KoTo-Lite 41c753ae ("reader: translation off until button tap turns it on"):
the per-title set becomes an allow-list (translate_enabled_manga) instead of a deny-list, and
the first tap on the translate button enables the title and starts the run.
"""
import pathlib
import sys

SETTINGS = 'app/src/main/kotlin/org/skepsun/kototoro/reader/mangatranslate/TranslateSettings.kt'
READER = 'app/src/main/kotlin/org/skepsun/kototoro/reader/ui/ReaderActivity.kt'


def die(msg):
    print('translation-off: ' + msg)
    sys.exit(1)


def rd(p):
    return pathlib.Path(p).read_text(encoding='utf-8')


def wr(p, s):
    pathlib.Path(p).write_text(s, encoding='utf-8')


def rep(path, old, new, count=1):
    s = rd(path)
    found = s.count(old)
    if found != count:
        die('%s: expected %d of %r, found %d' % (path, count, old[:70], found))
    wr(path, s.replace(old, new))


rep(SETTINGS,
    '    private const val KEY_EXCLUDED_MANGA = "translate_excluded_manga"',
    '    private const val KEY_EXCLUDED_MANGA = "translate_excluded_manga"\n'
    '    // Opt-in per title: translation is off when a title is opened until the reader\n'
    '    // button turns it on for that title.\n'
    '    private const val KEY_ENABLED_MANGA = "translate_enabled_manga"')

rep(SETTINGS,
    '    fun isMangaExcluded(context: Context, mangaId: Long): Boolean =\n'
    '        init(context).getStringSet(KEY_EXCLUDED_MANGA, emptySet())?.contains(mangaId.toString()) == true',
    '    fun isMangaExcluded(context: Context, mangaId: Long): Boolean =\n'
    '        init(context).getStringSet(KEY_ENABLED_MANGA, emptySet())?.contains(mangaId.toString()) != true')

rep(SETTINGS,
    '    fun setMangaExcluded(context: Context, mangaId: Long, excluded: Boolean) {\n'
    '        val prefs = init(context)\n'
    '        val current = prefs.getStringSet(KEY_EXCLUDED_MANGA, emptySet())?.toMutableSet() ?: mutableSetOf()\n'
    '        if (excluded) current.add(mangaId.toString()) else current.remove(mangaId.toString())\n'
    '        prefs.edit().putStringSet(KEY_EXCLUDED_MANGA, current).apply()\n'
    '    }',
    '    fun setMangaExcluded(context: Context, mangaId: Long, excluded: Boolean) {\n'
    '        val prefs = init(context)\n'
    '        val current = prefs.getStringSet(KEY_ENABLED_MANGA, emptySet())?.toMutableSet() ?: mutableSetOf()\n'
    '        if (excluded) current.remove(mangaId.toString()) else current.add(mangaId.toString())\n'
    '        prefs.edit().putStringSet(KEY_ENABLED_MANGA, current).apply()\n'
    '    }\n'
    '\n'
    '    fun setEnabledGlobally(context: Context, enabled: Boolean) {\n'
    '        init(context).edit().putBoolean(KEY_ENABLED, enabled).apply()\n'
    '    }')

# The reader's translate button is the opt-in: tapping it enables this title, then runs.
rep(READER,
    '                    onTranslate = {\n'
    '                        if (isTranslationEnabled()) {\n'
    '                            translateViewModel.toggle(viewModel.getCurrentPage())\n'
    '                        } else {\n'
    '                            openTranslationSettings()\n'
    '                        }\n'
    '                    },',
    '                    onTranslate = {\n'
    '                        // Pure: a title translates only after this button is tapped for it.\n'
    '                        org.skepsun.kototoro.reader.mangatranslate.TranslateSettings.setMangaExcluded(\n'
    '                            this,\n'
    '                            org.skepsun.kototoro.reader.mangatranslate.TranslateSettings.currentMangaId(this),\n'
    '                            false,\n'
    '                        )\n'
    '                        if (isTranslationEnabled()) {\n'
    '                            translateViewModel.toggle(viewModel.getCurrentPage())\n'
    '                        } else {\n'
    '                            openTranslationSettings()\n'
    '                        }\n'
    '                    },')

print('translation-off: per-title opt-in, the reader button enables it')
