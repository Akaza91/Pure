"""Pure: the translation settings screen becomes six cards.

One flat scrolling column of headers became a card per group of settings, in the order he asked
for: page translation, font and size, engine and key, whole chapter, storage, log. Nothing in the
screen was dropped: every switch, field, button, the font import, the licences dialog and the
diagnostics line are inside the card they belong to.
"""
import os
import shutil
import sys

TARGET = 'app/src/main/kotlin/org/skepsun/kototoro/reader/mangatranslate/TranslateSettingsActivity.kt'
SOURCE = 'lite/files/TranslateSettingsActivity.kt'

if not os.path.isfile(SOURCE):
    print('cards: %s is missing from the chain checkout' % SOURCE)
    sys.exit(1)

text = open(SOURCE, encoding='utf-8').read()
for title in ('ترجمة الصفحات', 'خط الترجمة وحجمها', 'محرك الترجمة ومفتاحه',
              'ترجمة الفصل كله', 'مكان ملفات الترجمة', 'سجل الترجمة'):
    if title not in text:
        print('cards: %s has no page titled %s' % (SOURCE, title))
        sys.exit(1)
if 'SettingsSectionScaffold(' not in text or 'SettingsPreferenceGroup(' not in text:
    print('cards: %s does not use the app settings scaffolding' % SOURCE)
    sys.exit(1)

shutil.copyfile(SOURCE, TARGET)
print('cards: six settings cards in place')
