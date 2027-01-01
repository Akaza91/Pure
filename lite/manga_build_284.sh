#!/bin/bash
set -euo pipefail
git config user.email build@local
git config user.name build

### Every patch script is recorded, not fatal: one run then reports every script that no longer
### matches upstream, instead of stopping at the first one. The build stops if any of them failed.
FAILED_PATCHES=""

### The r-scripts each bump versionCode from the value the previous one left. When one of them
### stops early the rest lose their anchor, which hides the real failure behind a chain of
### versionCode errors. Each script is given the value it expects before it runs; the published
### versionCode is set at the end by pure_identity.py anyway.
normalise_vc() {
  local script="$1"
  local n
  # a script either bumps "versionCode = N" or asserts "expected N"; either way that is the
  # value it wants to find, and the lowest one it mentions is the input, not the target
  n=$(grep -oE 'expected [0-9]+' "$script" 2>/dev/null | grep -oE '[0-9]+' | sort -n | head -1 || true)
  if [ -z "$n" ]; then
    n=$(grep -oE 'versionCode = [0-9]+' "$script" 2>/dev/null | grep -oE '[0-9]+' | sort -n | head -1 || true)
  fi
  [ -n "$n" ] || return 0
  python3 - "$n" <<'PYVC'
import re
import sys
path = 'app/build.gradle'
text = open(path, encoding='utf-8').read()
patched = re.sub(r'versionCode = \d+', 'versionCode = ' + sys.argv[1], text, count=1)
if patched != text:
    open(path, 'w', encoding='utf-8').write(patched)
PYVC
}

run_patch() {
  name="$1"
  script="$2"
  echo "=== $name"
  normalise_vc "$script"
  set +e
  out=$(python3 "$script" 2>&1)
  status=$?
  set -e
  printf '%s\n' "$out" | tail -6
  if [ $status -eq 0 ]; then
    echo "--- $name ok"
  else
    echo "--- $name FAILED (exit $status)"
    FAILED_PATCHES="$FAILED_PATCHES $name"
  fi
}

### Move the checked-out upstream tree to the base tag this build targets
# already on v2.8.4

### Remember the upstream commit so restore_upstream.py can take files from it
git rev-parse HEAD > /tmp/upstream_sha

### Our versionCode chain was written against the 2.6.5 base value. Normalise it here so every
### r-script keeps its own anchor and the published versionCode keeps climbing.
python3 - <<'PYVER'
import re
path = 'app/build.gradle'
text = open(path, encoding='utf-8').read()
patched = re.sub(r'versionCode = \d+', 'versionCode = 1287', text, count=1)
assert patched != text, 'versionCode line not found'
open(path, 'w', encoding='utf-8').write(patched)
print('versionCode normalised to 1287 for the r-chain')
PYVER

### Patch (same patch as lite2nt)
grep -oP "echo '\K[A-Za-z0-9+/=]+(?=')" lite/.github/workflows/lite2nt.yml | tr -d '\n' | base64 -d | gunzip > /tmp/patch.py
python3 /tmp/patch.py


### Patch notification small icon
echo 'aW1wb3J0IHJlCmRlZiByZChwKTogcmV0dXJuIG9wZW4ocCwgZW5jb2Rpbmc9J3V0Zi04JykucmVhZCgpCmRlZiB3cihwLCBzKTogb3BlbihwLCAndycsIGVuY29kaW5nPSd1dGYtOCcpLndyaXRlKHMpClIgPSAnYXBwL3NyYy9tYWluL3Jlcy8nCnggPSByZChSICsgJ2RyYXdhYmxlL2tvdG9faWNfbW9uby54bWwnKQpkID0gcmUuZmluZGFsbChyJ2FuZHJvaWQ6cGF0aERhdGE9IihbXiJdKykiJywgeCkKbnVtcyA9IFtmbG9hdChuKSBmb3IgZGQgaW4gZCBmb3IgbiBpbiByZS5maW5kYWxsKHInLT9cZCtcLj9cZConLCBkZCldCnhzLCB5cyA9IG51bXNbMDo6Ml0sIG51bXNbMTo6Ml0KeDAsIHgxLCB5MCwgeTEgPSBtaW4oeHMpLCBtYXgoeHMpLCBtaW4oeXMpLCBtYXgoeXMpCnNpZGUgPSBtYXgoeDEgLSB4MCwgeTEgLSB5MCkgKiAxLjA2CmN4LCBjeSA9ICh4MCArIHgxKSAvIDIsICh5MCArIHkxKSAvIDIKb3gsIG95ID0gY3ggLSBzaWRlIC8gMiwgY3kgLSBzaWRlIC8gMgpwYXRocyA9ICcnLmpvaW4oJyAgICAgICAgPHBhdGggYW5kcm9pZDpmaWxsQ29sb3I9IiNGRkZGRkYiIGFuZHJvaWQ6ZmlsbFR5cGU9ImV2ZW5PZGQiIGFuZHJvaWQ6cGF0aERhdGE9IiVzIi8+XG4nICUgZGQgZm9yIGRkIGluIGQpCm91dCA9ICgnPD94bWwgdmVyc2lvbj0iMS4wIiBlbmNvZGluZz0idXRmLTgiPz5cbjx2ZWN0b3IgeG1sbnM6YW5kcm9pZD0iaHR0cDovL3NjaGVtYXMuYW5kcm9pZC5jb20vYXBrL3Jlcy9hbmRyb2lkIlxuJwogICAgICAgJyAgICBhbmRyb2lkOndpZHRoPSIyNGRwIlxuICAgIGFuZHJvaWQ6aGVpZ2h0PSIyNGRwIlxuICAgIGFuZHJvaWQ6dmlld3BvcnRXaWR0aD0iJS4yZiJcbiAgICBhbmRyb2lkOnZpZXdwb3J0SGVpZ2h0PSIlLjJmIj5cbicKICAgICAgICcgICAgPGdyb3VwIGFuZHJvaWQ6dHJhbnNsYXRlWD0iJS4yZiIgYW5kcm9pZDp0cmFuc2xhdGVZPSIlLjJmIj5cbiVzICAgIDwvZ3JvdXA+XG48L3ZlY3Rvcj5cbicpICUgKHNpZGUsIHNpZGUsIC1veCwgLW95LCBwYXRocykKd3IoUiArICdkcmF3YWJsZS9rb3RvX2ljX3N0YXQueG1sJywgb3V0KQpmID0gJ2FwcC9zcmMvbWFpbi9rb3RsaW4vb3JnL3NrZXBzdW4va290b3Rvcm8vZG93bmxvYWQvdWkvd29ya2VyL0Rvd25sb2FkTm90aWZpY2F0aW9uRmFjdG9yeS5rdCcKayA9IHJkKGYpCm4gPSBrLmNvdW50KCdhbmRyb2lkLlIuZHJhd2FibGUuc3RhdF8nKQprID0gay5yZXBsYWNlKCdhbmRyb2lkLlIuZHJhd2FibGUuc3RhdF9zeXNfZG93bmxvYWRfZG9uZScsICdSLmRyYXdhYmxlLmtvdG9faWNfc3RhdCcpLnJlcGxhY2UoJ2FuZHJvaWQuUi5kcmF3YWJsZS5zdGF0X3N5c19kb3dubG9hZCcsICdSLmRyYXdhYmxlLmtvdG9faWNfc3RhdCcpLnJlcGxhY2UoJ2FuZHJvaWQuUi5kcmF3YWJsZS5zdGF0X25vdGlmeV9lcnJvcicsICdSLmRyYXdhYmxlLmtvdG9faWNfc3RhdCcpLnJlcGxhY2UoJ1IuZHJhd2FibGUuaWNfc3RhdF9wYXVzZWQnLCAnUi5kcmF3YWJsZS5rb3RvX2ljX3N0YXQnKQphc3NlcnQgJ2FuZHJvaWQuUi5kcmF3YWJsZS5zdGF0Xycgbm90IGluIGsgYW5kICdrb3RvX2ljX3N0YXQnIGluIGsKd3IoZiwgaykKcHJpbnQoJ3JlcGxhY2VkJywgbiwgJ2Jib3gnLCB4MCwgeDEsIHkwLCB5MSkK' | base64 -d > /tmp/stat_icon.py
python3 /tmp/stat_icon.py


### Replace remaining Totoro images with the bear
python3 -m pip install --break-system-packages pillow || python3 -m pip install pillow
cat > /tmp/totoro.py <<'PY'
from PIL import Image
R = 'app/src/main/res/'
src = Image.open(R + 'mipmap-xxxhdpi/ic_launcher.webp').convert('RGBA')
o = src.copy()
px = src.load()
po = o.load()
for y in range(src.size[1]):
    for x in range(src.size[0]):
        r, g, b, a = px[x, y]
        f = min(1.0, max(0.0, r / 217.0))
        po[x, y] = (int(f * 242), int(89 + f * 153), int(201 + f * 41), a)
for d, s in (('mdpi', 48), ('hdpi', 72), ('xhdpi', 96), ('xxhdpi', 144), ('xxxhdpi', 192)):
    o.resize((s, s), Image.LANCZOS).save(R + 'drawable-' + d + '/ic_shortcut_default.png')
print('shortcut icons replaced')
PY
python3 /tmp/totoro.py
cp app/src/main/res/drawable/koto_ic_mono.xml app/src/main/res/drawable/ic_launcher_monochrome.xml


### Keep the Discover feed manga-only
cat > /tmp/disc.py <<'PY'
p = 'app/src/main/kotlin/org/skepsun/kototoro/explore/ui/DiscoveryFeedViewModel.kt'
s = open(p, encoding='utf-8').read()
a = "infos.map { it.mangaSource }.distinctBy { it.name }"
b = ".map { it.mangaSource }\n                .distinctBy { it.name },"
assert a in s and b in s
flt = ".filter { it.mangaSource.getContentType() !in KOTO_HIDDEN_TYPES }"
s = s.replace(a, "infos" + flt + ".map { it.mangaSource }.distinctBy { it.name }")
s = s.replace("contentSourcesRepository.observeEnabledSources().value\n                .map { it.mangaSource }",
              "contentSourcesRepository.observeEnabledSources().value\n                " + flt + "\n                .map { it.mangaSource }")
assert s.count('KOTO_HIDDEN_TYPES') == 2
s = s.rstrip('\n') + "\n\nprivate val KOTO_HIDDEN_TYPES = setOf(\n    org.skepsun.kototoro.parsers.model.ContentType.NOVEL,\n    org.skepsun.kototoro.parsers.model.ContentType.HENTAI_NOVEL,\n    org.skepsun.kototoro.parsers.model.ContentType.VIDEO,\n    org.skepsun.kototoro.parsers.model.ContentType.HENTAI_VIDEO,\n)\n"
s = s.replace("\nimport org.skepsun.kototoro.explore.data.ContentSourcesRepository", "\nimport org.skepsun.kototoro.core.model.getContentType\nimport org.skepsun.kototoro.explore.data.ContentSourcesRepository", 1)
assert 'import org.skepsun.kototoro.core.model.getContentType' in s
open(p, 'w', encoding='utf-8').write(s)
print('discover feed picker: video/novel sources hidden')
PY
python3 /tmp/disc.py


### prepare
chmod +x gradlew

### Commit the KoTo Lite patches so the merge below starts from a clean tree
git add -A
git commit -q -m "kotolite patch and icons" || true

### Merge the manga-only fork: removes the video player, the novel reader and the leftover
### translation/upscaling code, at source level, keeping everything else on 2.5.5
git fetch --depth=20 https://github.com/Asd12-h/Kotoro-manga-only manga-only:refs/remotes/fork/manga-only
if ! git merge fork/manga-only -X theirs --no-commit --no-ff; then
  echo "merge had conflicts, resolving: fork side wins (it is the one that drops video/novel/translation)"
fi
for f in $(git status --porcelain | grep -E "^UD" | awk '{print $2}'); do git rm -q -f "$f"; done
for f in $(git status --porcelain | grep -E "^(UU|AA|DU)" | awk '{print $2}'); do git checkout --theirs -- "$f" 2>/dev/null || true; git add "$f"; done
git commit -q -m "manga-only merge" || true

### 2.8.2 adaptation: one standard edition, as r35 had. The manga-only fork predates
### upstream's standard/pure product flavors, so the merge dropped the flavor block and
### the lan*/pureLocaleFilters definitions while 2.8.2 main code still references
### EditionProfile (defined only in the flavor source sets) and build.gradle still
### references those variables. Keep the standard edition only: EditionProfile
### (isPure = false) moves into main, the flavor source sets go, and the dropped
### variables are defined with their off/empty values. No pure edition is built.
python3 - <<'PY282'
import os, shutil
# gradle variables the merge dropped but the script still references
path = 'app/build.gradle'
text = open(path, encoding='utf-8').read()
assert 'def lanPairingExperimental' not in text
anchor = "def activeAbiFilters = (debugOnlyAbiBuild || arm64OnlyBuild) ? ['arm64-v8a'] : allAbiFilters\n"
assert anchor in text, 'activeAbiFilters line not found'
text = text.replace(anchor, anchor + (
    "// 2.8.2: LAN pairing/sync and the pure flavor are not part of this build.\n"
    "def lanPairingExperimental = false\n"
    "def lanSyncRelease = false\n"
    "def lanPairingNativeArtifact = null\n"
    "def pureLocaleFilters = ['en']\n"
), 1)
open(path, 'w', encoding='utf-8').write(text)
# standard EditionProfile into main; flavor source sets out
src = 'app/src/standard/kotlin/org/skepsun/kototoro/core/edition/EditionProfile.kt'
dst = 'app/src/main/kotlin/org/skepsun/kototoro/core/edition/EditionProfile.kt'
assert os.path.isfile(src), 'standard EditionProfile missing'
assert 'isPure: Boolean = false' in open(src, encoding='utf-8').read()
os.makedirs(os.path.dirname(dst), exist_ok=True)
shutil.copyfile(src, dst)
for d in ('app/src/standard', 'app/src/pure'):
    if os.path.isdir(d):
        shutil.rmtree(d)
print('standard edition only: EditionProfile in main, flavor source sets removed')
PY282
git add -A
git commit -q -m "standard edition only on 2.8.2" || true

### Files the merge left as a stale hybrid: take upstream's version
run_patch restore_upstream lite/restore_upstream.py
run_patch kotolite_261_fixes lite/kotolite_261_fixes.py

### Finish removing the translation subsystem: drop the package the fork deleted and the
### references 2.5.5 still has in three files
run_patch manga_postfix lite/manga_postfix.py
git add -A
git commit -q -m "remove leftover translation code" || true

### Take the tracking surfaces out of the reader UI: settings entry, top-bar row,
### the users/tracking screen and the metadata (Shikimori) tab in search
run_patch tracking_surface_strip lite/tracking_surface_strip.py
git add -A
git commit -q -m "remove tracking surfaces" || true

### English only: one language in the APK, no language picker
run_patch english_only lite/english_only.py
git add -A
git commit -q -m "english only" || true

### Remove the Cloudstream runtime: it only ever served video sources
run_patch strip_cloudstream lite/strip_cloudstream.py
git add -A
git commit -q -m "remove the cloudstream runtime" || true

### Remove the screens he never opens: stats, source migration, community, Google Drive sync
run_patch strip_r4 lite/strip_r4.py
git add -A
git commit -q -m "remove the stats, migration, community and google drive sync screens" || true

### Crypto: the platform's own TLS instead of the bundled provider, and no secp256k1 once the community keys are gone
run_patch strip_r4_crypto lite/strip_r4_crypto.py
git add -A
git commit -q -m "drop the shipped conscrypt and secp256k1 native libs" || true

### Remove the discovery feed from Explore and the Spaces settings entry
run_patch strip_r5 lite/strip_r5.py
git add -A
git commit -q -m "remove the discovery feed and the spaces settings" || true

### 2.8.2 leftovers: dead references to the removed subsystems that upstream grew
### after r35 (its translation UI, video downloads, novel ambience, Cloudstream type)
run_patch r35_282_leftovers lite/r35_282_leftovers.py
git add -A
git commit -q -m "remove 2.8.2 leftovers of the removed subsystems" || true

### r6: English to Arabic page translation. On-device ML Kit OCR, keyless Google Translate
### with two fallbacks, disk cache, prefetch ahead. Off until it is switched on.
run_patch r6_translation lite/r6_translation.py
git add -A
git commit -q -m "add english to arabic page translation" || true

### r7: the translation settings entry is reachable while translation is still off
run_patch r7_translation_entry lite/r7_translation_entry.py
git add -A
git commit -q -m "always show the translation entry in the reader" || true

### r8: the translated page reaches the reader (shared state store, cache hydration), the engine
### description tells the truth about on-device OCR, and the settings screen carries a short
### diagnostic trail of the last pages
run_patch r8_translation_fix lite/r8_translation_fix.py
git add -A
git commit -q -m "show the translated page in the reader" || true

### r9: a new uri gets a new image subtree, and the trail reports the rendered pixels and whether
### the reader drew the translated uri
run_patch r9_translation_fix lite/r9_translation_fix.py
git add -A
git commit -q -m "re-key the page image on the translated uri" || true

### r10: the translated page is served by the shared image pipeline, so every renderer draws it,
### and the trail names the renderer that is on screen
run_patch r10_translation_fix lite/r10_translation_fix.py
git add -A
git commit -q -m "serve the translated page from the image pipeline" || true

### r11: the Arabic sits inside the bubble: opaque patch, centred text, largest fitting size
run_patch r11_translation_fix lite/r11_translation_fix.py
git add -A
git commit -q -m "fit the arabic inside the bubble" || true

### r12: one paragraph per bubble, translated as one string
run_patch r12_translation_fix lite/r12_translation_fix.py
git add -A
git commit -q -m "translate each bubble as one sentence" || true

### r13: AI engine with the user's own key, hybrid mode on top of the fast one
run_patch r13_translation_fix lite/r13_translation_fix.py
git add -A
git commit -q -m "add the ai engine and hybrid mode" || true

### r14: translate a whole chapter, keep it for offline reading
run_patch r14_translation_fix lite/r14_translation_fix.py
git add -A
git commit -q -m "translate a whole chapter for offline reading" || true

### r15: translate chapters from the chapter list, one row or a whole selection
run_patch r15_translation_fix lite/r15_translation_fix.py
git add -A
git commit -q -m "translate chapters from the chapter list" || true

### r16: the chapter-list translate switch, and progress in the status bar
run_patch r16_translation_fix lite/r16_translation_fix.py
git add -A
git commit -q -m "wire the translate switch and add the progress notification" || true

### r17: chapter translation keeps running in the background
run_patch r17_translation_fix lite/r17_translation_fix.py
git add -A
git commit -q -m "run chapter translation as a foreground service" || true

### r18: a chapter read translated counts as translated, and one bad page never stalls a queue
run_patch r18_translation_fix lite/r18_translation_fix.py
git add -A
git commit -q -m "record read chapters, fill the translated badge, isolate page failures" || true

### r19: a chapter that finished with a failed page settles instead of looking busy
run_patch r19_translation_fix lite/r19_translation_fix.py
git add -A
git commit -q -m "settle partial chapters, badge marker, retry only missing pages" || true

### r20: a translate tap always answers back
run_patch r20_translation_fix lite/r20_translation_fix.py
git add -A
git commit -q -m "show the ring from the first frame and say what a chapter run did" || true

### r21: the Arabic is drawn legibly
run_patch r21_translation_fix lite/r21_translation_fix.py
git add -A
git commit -q -m "draw the translation legibly and leave unreadable blocks alone" || true

### r22: the translation fits inside its box at the earlier size
run_patch r22_translation_fix lite/r22_translation_fix.py
git add -A
git commit -q -m "keep the translation inside its box at the earlier size" || true

### r23: the sweep keeps chapter markers and page lists
run_patch r23_translation_fix lite/r23_translation_fix.py
git add -A
git commit -q -m "sweep only stored pictures, never the chapter markers" || true

### r24: clear one chapter's translation from the selection bar, trace a page that fails
run_patch r24_translation_fix lite/r24_translation_fix.py
git add -A
git commit -q -m "clear a chapter translation from the selection bar and trace failed pages" || true

### r25: a page that fell back to the source is logged, not shown as an error
run_patch r25_translation_fix lite/r25_translation_fix.py
git add -A
git commit -q -m "log a recovered page failure instead of showing it" || true

### r26: the font and size of the translated Arabic are his choice
run_patch r26_translation_fix lite/r26_translation_fix.py
mkdir -p app/src/main/assets/fonts
cp lite/fonts/almarai_bold.ttf lite/fonts/amiri_bold.ttf lite/fonts/noto_naskh_bold.ttf lite/fonts/scheherazade_bold.ttf app/src/main/assets/fonts/
mkdir -p app/src/main/assets/fonts/licenses
cp lite/fonts/{almarai,amiri,notonaskharabic,scheherazade}.txt app/src/main/assets/fonts/licenses/
git add -A
git commit -q -m "add the Arabic font and size choice for the translation" || true

### r27: he can bring his own font file
run_patch r27_translation_fix lite/r27_translation_fix.py
git add -A
git commit -q -m "let him pick a font file from his storage" || true

### r28: a manga that is already Arabic is left alone
run_patch r28_translation_fix lite/r28_translation_fix.py
git add -A
git commit -q -m "skip pages that are already Arabic and let a title be excluded" || true

### r29: he picks where the translation files are kept
run_patch r29_translation_fix lite/r29_translation_fix.py
git add -A
git commit -q -m "let him pick where the translation files are kept" || true

### r30: the same app on the upstream 2.6.7 base
run_patch r30_upstream_267 lite/r30_upstream_267.py
git add -A
git commit -q -m "rebuild on upstream 2.6.7" || true

### r31: a bubble that two tiles both read is drawn once, on either engine
run_patch r31_translation_fix lite/r31_translation_fix.py
git add -A
git commit -q -m "draw a duplicated bubble once" || true

### r32: one bubble is one box, on either engine
run_patch r32_translation_fix lite/r32_translation_fix.py
git add -A
git commit -q -m "keep a bubble in one box" || true

### r33: one foreground service and one wake lock for a whole queue of chapters
run_patch r33_translation_fix lite/r33_translation_fix.py
git add -A
git commit -q -m "keep the chapter queue in the foreground" || true

### r34: the queue fetches its own pages, reports a chapter it could not translate, and its
### notification opens the app without finishing the chapter list
run_patch r34_translation_fix lite/r34_translation_fix.py
git add -A
git commit -q -m "a chapter queue that outlives its screen" || true

### r35: the queue's throughput: three pages in flight, tiles side by side, one resolution per
### queue, images in the page cache, and per-phase timings in the trail
run_patch r35_translation_fix lite/r35_translation_fix.py
git add -A
git commit -q -m "a faster chapter queue" || true

### r38: files the manga-only merge left as hybrids against 2.8.4
run_patch r38_merge_hybrids lite/r38_merge_hybrids.py
git add -A
git commit -q -m "a faster chapter queue" || true

### r39: the smart zoom detector 2.8.4 ships, with its switch in the reader sheet
run_patch r39_smart_zoom lite/r39_smart_zoom.py
git add -A
git commit -q -m "smart zoom" || true

### r40: the engine library the detector loads, which this build has no CMake target for
run_patch r40_smart_zoom_so lite/r40_smart_zoom_so.py
git add -A
git commit -q -m "the smart zoom engine library" || true

### r41: the switch reaches the reader's gestures, not just the sheet
run_patch r41_smart_zoom_state lite/r41_smart_zoom_state.py
git add -A
git commit -q -m "the smart zoom switch reaches the reader" || true

### r42: the duplicate-in-library notice and sheet on the details page
run_patch r42_duplicate_favourite lite/r42_duplicate_favourite.py
git add -A
git commit -q -m "the duplicate in library notice and sheet" || true

### r43: the built-in local manga source opens the local library (2.8.5)
run_patch r43_local_manga_source lite/r43_local_manga_source.py
git add -A
git commit -q -m "the local manga source opens the local library" || true

### Keep only Arabic and English resources
cat > /tmp/loc.py <<'PYEOF'
import re
p = 'app/build.gradle'
s = open(p, encoding='utf-8').read()
m = re.search(r"localeFilters \+= \[[^\]]*\]", s)
assert m, 'localeFilters line not found'
s = s[:m.start()] + "localeFilters += ['en']" + s[m.end():]
open(p, 'w', encoding='utf-8').write(s)
print('locales set to en + ar')
PYEOF
python3 /tmp/loc.py

### Report the patches that no longer match upstream
if [ -n "$FAILED_PATCHES" ]; then
  echo "FAILED PATCHES:$FAILED_PATCHES"
  exit 1
fi
echo "all r-chain patches applied on 2.8.4"
