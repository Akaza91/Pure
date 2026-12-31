#!/bin/bash
# Pure: the changes on top of the r35 chain. Each script is independent; a failure is printed
# and the rest still run, so one CI run reports every script that needs adapting.
set -u
cd "$(dirname "$0")/.."
FAILED=""
run() {
  name="$1"
  script="$2"
  echo "=== $name"
  out=$(python3 "$script" 2>&1)
  status=$?
  printf '%s\n' "$out" | tail -8
  if [ $status -eq 0 ]; then
    echo "--- $name ok"
  else
    echo "--- $name FAILED (exit $status)"
    FAILED="$FAILED $name"
  fi
}

# The r-chain scripts each expect the versionCode the previous r left behind. The r35 chain
# ends at 1321; the ones we add come from later r's, so their anchors are restored here.
python3 lite/pure_vc.py 1322 >/dev/null
run r37-reader-never-waits lite/features/r37_translation_fix.py
python3 lite/pure_vc.py 1324 >/dev/null
run r39-loading-from-first-frame lite/features/r39_translation_fix.py
run r40-archive-per-chapter lite/features/r40_translation_fix.py
run r41-archive-one-archive lite/features/r41_translation_fix.py
run r42-cbz-per-chapter lite/features/r42_translation_fix.py
python3 lite/pure_vc.py 1329 >/dev/null
run r44-settings-cleanup lite/features/r44_translation_settings_cleanup.py
run r45-bubble-colour lite/features/r45_bubble_colour_and_chapter_marks.py
run r65-instant-delete lite/features/r65_instant_delete.py
run navy-frame lite/features/pure_navy_frame.py
run translation-off-until-tap lite/pure_translation_off.py
run settings-cards lite/pure_settings_cards.py
run source-language lite/pure_source_language.py
run ocr-choice lite/pure_ocr_choice.py
run text-colour lite/pure_text_colour.py
run lens-and-english lite/r36_lens_english.py
run menu-order lite/r37_menu_order.py
run icon lite/pure_icon.py
if [ -n "$FAILED" ]; then
  echo "FAILED SCRIPTS:$FAILED"
  exit 1
fi
echo "all feature scripts applied"
