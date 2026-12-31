"""Pure: the engine row moves up to second place, and the two rows get his names.

The root list asked for the engine last and the font second; he reads it the other way round.
Rows two and three trade places, the engine keeps its subtitle and the font keeps its own, and
both are renamed to the wording he gave.
"""
import sys

ACTIVITY = ('app/src/main/kotlin/org/skepsun/kototoro/reader/mangatranslate/'
            'TranslateSettingsActivity.kt')

FONT_ROW = '''                    item {
                        SettingsActionPreference(
                            title = "Translation font and size",
                            summary = "Font, size and bold",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_format_size),
                            onClick = { page = TranslateSettingsPage.FONT },
                        )
                    }
'''

ENGINE_ROW = '''                    item {
                        SettingsActionPreference(
                            title = "Translation engine and key",
                            summary = "Engine, key and test",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_bolt),
                            onClick = { page = TranslateSettingsPage.ENGINE },
                        )
                    }
'''

NEW_ENGINE_ROW = '''                    item {
                        SettingsActionPreference(
                            title = "Ai and engine",
                            summary = "Engine, key and test",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_bolt),
                            onClick = { page = TranslateSettingsPage.ENGINE },
                        )
                    }
'''

NEW_FONT_ROW = '''                    item {
                        SettingsActionPreference(
                            title = "Font and size",
                            summary = "Font, size and bold",
                            icon = androidx.compose.ui.res.painterResource(R.drawable.ic_format_size),
                            onClick = { page = TranslateSettingsPage.FONT },
                        )
                    }
'''


def die(message):
    print('menu: ' + message)
    sys.exit(1)


text = open(ACTIVITY, encoding='utf-8').read()
old = FONT_ROW + ENGINE_ROW
if text.count(old) != 1:
    die('the font and engine rows are not one after the other where they were expected (%d)' % text.count(old))
text = text.replace(old, NEW_ENGINE_ROW + NEW_FONT_ROW, 1)
open(ACTIVITY, 'w', encoding='utf-8').write(text)
print('menu: engine second, font third, "Ai and engine" and "Font and size"')
