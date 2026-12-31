#!/usr/bin/env python3
"""Pure r39: the smart zoom detector 2.8.4 ships, carried into this build, with its switch.

2.8.4 runs the detector on the ONNX runtime in the standard edition and on its own small engine in
the Pure edition. This build is the standard edition, so the code would ask for a runtime and a model
asset it does not carry, and 2.8.4's own packaging rule drops the engine's library while its weights
live in a flavor source set this build removes. Take the engine instead, and put the switch where
this build's reader sheet can show it: the Layout tab, next to the two-page options.
"""
import os
import re
import shutil
import subprocess
import sys

CORE = 'core-ui/src/commonMain/kotlin/org/skepsun/kototoro/reader/ui/compose/ComposeReaderOptions.kt'
SHEET = 'app/src/main/kotlin/org/skepsun/kototoro/reader/ui/compose/ComposeReaderOptionsSheet.kt'
ROOT = 'app/src/main/kotlin/org/skepsun/kototoro/reader/ui/compose/ComposeReaderScreenRoot.kt'
CONTROLLER = 'app/src/main/kotlin/org/skepsun/kototoro/reader/ui/compose/ComposeReaderController.kt'
ACTIVITY = 'app/src/main/kotlin/org/skepsun/kototoro/reader/ui/ReaderActivity.kt'
GRADLE = 'app/build.gradle'
MODEL = 'app/src/main/kotlin/org/skepsun/kototoro/reader/translate/domain/SmartZoomTextModel.kt'
WEIGHTS_SRC = 'app/src/pure/assets/models/smart_zoom.weights'
WEIGHTS_DST = 'app/src/main/assets/models/smart_zoom.weights'

PACKAGING_RULE = (
    "\t\t\t// Pure runs the smart zoom detector with this engine, Standard with the ONNX runtime.\n"
    "\t\t\tif (variant.flavorName == 'standard') {\n"
    "\t\t\t\tvariant.packaging.jniLibs.excludes.add('**/libsmart_zoom.so')\n"
    "\t\t\t}\n"
)
LOAD_OLD = (
    "            (if (EditionProfile.isPure) NativeDetector(read(WEIGHTS_ASSET)) "
    "else OnnxDetector(read(MODEL_ASSET)))\n"
)
LOAD_NEW = "            NativeDetector(read(WEIGHTS_ASSET))\n"

ROW = """        item {
            ReaderOptionGroup {
                ReaderOptionSwitchRow(
                    label = strings.smartZoom,
                    subtitle = strings.smartZoomHint,
                    checked = state.smartZoom,
                    onCheckedChange = callbacks.onSmartZoomChanged,
                    modifier = Modifier.testTag("reader-options-smart-zoom"),
                )
            }
        }
"""


RESTORE = [
    'app/src/pure/assets/models/smart_zoom.weights',
    'core-ui/src/commonMain/kotlin/org/skepsun/kototoro/reader/ui/compose/ComposeReaderTapGrid.kt',
    'app/src/main/kotlin/org/skepsun/kototoro/reader/translate/domain/SmartZoomTextModel.kt',
    'app/src/main/kotlin/org/skepsun/kototoro/reader/translate/domain/SmartZoomNative.kt',
]


FAILED = []


def note(message):
    print('r39: ' + message)
    FAILED.append(message)


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def replace(path, old, new, what, failures, count=1):
    if not os.path.exists(path):
        note('no such file for %s: %s' % (what, path))
        return failures + 1
    text = read(path)
    if old not in text:
        note('anchor missing for %s in %s' % (what, os.path.basename(path)))
        return failures + 1
    write(path, text.replace(old, new, count))
    print('r39: %s' % what)
    return failures


def restore_detector():
    """The translation strip removes reader/translate, and 2.8.4 keeps the detector there."""
    sha_file = '/tmp/upstream_sha'
    if not os.path.exists(sha_file):
        print('r39: no upstream sha recorded')
        return 1
    sha = read(sha_file).strip()
    failures = 0
    for path in RESTORE:
        if os.path.exists(path) and path.endswith('smart_zoom.weights'):
            continue
        result = subprocess.run(['git', 'checkout', sha, '--', path], capture_output=True, text=True)
        if result.returncode == 0:
            print('r39: restored %s' % os.path.basename(path))
        else:
            print('r39: could not restore %s: %s' % (path, result.stderr.strip()[:160]))
            failures += 1
    return failures


def main():
    failures = restore_detector()

    for path in (CORE, SHEET, ROOT, CONTROLLER, ACTIVITY, GRADLE, MODEL):
        print('r39: %s %s' % ('found' if os.path.exists(path) else 'MISSING', path))

    # --- the detector itself -------------------------------------------------
    if os.path.exists(WEIGHTS_SRC):
        os.makedirs(os.path.dirname(WEIGHTS_DST), exist_ok=True)
        shutil.copyfile(WEIGHTS_SRC, WEIGHTS_DST)
        print('r39: kept the smart zoom weights in main assets (%d bytes)' % os.path.getsize(WEIGHTS_DST))
    else:
        note('no weights at ' + WEIGHTS_SRC)
        failures += 1

    text = read(GRADLE) if os.path.exists(GRADLE) else ''
    if PACKAGING_RULE in text:
        write(GRADLE, text.replace(PACKAGING_RULE, '', 1))
        print('r39: kept libsmart_zoom.so in the APK')
    elif "'**/libsmart_zoom.so'" in text:
        note('the smart zoom packaging rule is not the shape expected')
        failures += 1

    text = read(MODEL) if os.path.exists(MODEL) else ''
    if LOAD_OLD in text:
        write(MODEL, text.replace(LOAD_OLD, LOAD_NEW, 1))
        print('r39: the model loads the weights with its own engine')
        text = read(MODEL)
    elif LOAD_NEW not in text:
        note('the detector selection in SmartZoomTextModel was not found')
        failures += 1

    # This build carries no ONNX runtime, so the detector's ONNX half has nothing to compile against.
    if 'private class OnnxDetector' in text:
        start = text.index('    private class OnnxDetector(model: ByteArray) : Detector {')
        end = text.index('    private companion object {', start)
        text = text[:start] + text[end:]
        for line in ('import ai.onnxruntime.OnnxTensor\n',
                     'import ai.onnxruntime.OrtEnvironment\n',
                     'import ai.onnxruntime.OrtSession\n',
                     'import java.nio.FloatBuffer\n'):
            text = text.replace(line, '')
        write(MODEL, text)
        print('r39: dropped the ONNX half of the detector')

    # --- the option, its callback and its labels -----------------------------
    failures = replace(
        CORE,
        "    val doublePageFoldable: Boolean = false,\n    val doublePageCover: Boolean = false,\n",
        "    val doublePageFoldable: Boolean = false,\n    val smartZoom: Boolean = false,\n"
        "    val doublePageCover: Boolean = false,\n",
        'smart zoom in the options state', failures)

    failures = replace(
        CORE,
        "    val onCropPagesChanged: (Boolean) -> Unit = {},\n",
        "    val onCropPagesChanged: (Boolean) -> Unit = {},\n"
        "    val onSmartZoomChanged: (Boolean) -> Unit = {},\n",
        'smart zoom callback', failures)

    failures = replace(
        CORE,
        '    val chaptersReversed: String = "",\n',
        '    val smartZoom: String = "",\n    val smartZoomHint: String = "",\n'
        '    val chaptersReversed: String = "",\n',
        'smart zoom labels in the strings', failures)

    text = read(CORE)
    anchor = None
    for candidate in (
        "        item {\n            ReaderOptionGroup(title = strings.sectionTwoPages) {\n",
        "        item {\n            ReaderOptionGroup {\n                ReaderOptionSwitchRow(\n"
        "                    label = strings.panBeforePageTurn,\n",
    ):
        if candidate in text:
            anchor = candidate
            break
    if anchor is None:
        print('r39: no anchor for the layout page row')
        failures += 1
    else:
        write(CORE, text.replace(anchor, ROW + anchor, 1))
        print('r39: smart zoom row in the layout page')

    failures = replace(
        SHEET,
        "    modeStandard = stringResource(R.string.standard),\n",
        "    smartZoom = stringResource(R.string.reader_smart_zoom),\n"
        "    smartZoomHint = stringResource(R.string.reader_smart_zoom_model_hint),\n"
        "    modeStandard = stringResource(R.string.standard),\n",
        'smart zoom labels from resources', failures)

    # --- the switch reaches the page gestures --------------------------------
    failures = replace(
        ROOT,
        "    isDoublePage: Boolean = false,\n",
        "    isDoublePage: Boolean = false,\n    smartZoom: Boolean = false,\n"
        "    smartZoomModel: SmartZoomModel? = null,\n",
        'smart zoom parameters on the reader root', failures)

    # 2.8.4's gesture layer reports the same interaction through onInteraction, so the fork's extra
    # callback has nothing left to do.
    text = read(ROOT) if os.path.exists(ROOT) else ''
    if '        onMovedInteraction = onMovedInteraction,\n' in text:
        write(ROOT, text.replace('        onMovedInteraction = onMovedInteraction,\n', '', 1))
        print('r39: dropped the fork-only moved-interaction argument')

    failures = replace(
        ROOT,
        "        onLongTap = onGridLongTap,\n        doubleTapSlop = doubleTapSlop,\n",
        "        onLongTap = onGridLongTap,\n        doubleTapSlop = doubleTapSlop,\n"
        "        smartZoom = smartZoom,\n        smartZoomModel = smartZoomModel,\n",
        'smart zoom handed to the tap gestures', failures)

    text = read(CONTROLLER) if os.path.exists(CONTROLLER) else ''
    if 'smartZoomModel: SmartZoomModel?' in text:
        print('r39: the controller already takes the model')
    elif re.search(r'^\s*(private val )?initialEInkModeEnabled:', text, re.M):
        text = re.sub(
            r'^(\s*)((?:private val )?initialEInkModeEnabled:)',
            r'\1private val smartZoomModel: SmartZoomModel? = null,\n\1\2',
            text, count=1, flags=re.M)
        write(CONTROLLER, text)
        print('r39: smart zoom model on the controller')
    else:
        note('no anchor for the controller constructor in ComposeReaderController.kt')
        failures += 1

    failures = replace(
        CONTROLLER,
        "                    layoutGeneration = readerLayoutGeneration,\n",
        "                    layoutGeneration = readerLayoutGeneration,\n"
        "                    smartZoomModel = smartZoomModel,\n",
        'smart zoom model passed to the reader root', failures)

    text = read(ACTIVITY) if os.path.exists(ACTIVITY) else ''
    if 'lateinit var smartZoomModel' in text:
        print('r39: the reader activity already holds the model')
    elif re.search(r'^\s*(private )?lateinit var composeReaderController: ComposeReaderController',
                   text, re.M):
        text = re.sub(
            r'^(\s*)((?:private )?lateinit var composeReaderController: ComposeReaderController)',
            r'\1@Inject\n\1lateinit var smartZoomModel: SmartZoomTextModel\n\n\1\2',
            text, count=1, flags=re.M)
        write(ACTIVITY, text)
        print('r39: smart zoom model injected in the reader activity')
    else:
        print('r39: no anchor for the controller field in ReaderActivity.kt')
        failures += 1

    failures = replace(
        ACTIVITY,
        "import org.skepsun.kototoro.reader.ui.compose.ComposeReaderController\n",
        "import org.skepsun.kototoro.reader.translate.domain.SmartZoomTextModel\n"
        "import org.skepsun.kototoro.reader.ui.compose.ComposeReaderController\n",
        'smart zoom model import', failures)

    failures = replace(
        ACTIVITY,
        "            initialEInkModeEnabled = settings.isEInkModeEnabled,\n",
        "            initialEInkModeEnabled = settings.isEInkModeEnabled,\n"
        "            smartZoomModel = smartZoomModel,\n",
        'smart zoom model handed to the controller', failures)

    failures = replace(
        ACTIVITY,
        "                zoomMode = settings.zoomMode,\n",
        "                zoomMode = settings.zoomMode,\n"
        "                smartZoom = settings.isReaderSmartZoomEnabled,\n",
        'smart zoom in the options state', failures)

    core = read(CORE)
    if core.count("    val smartZoom: Boolean = false,\n") >= 2:
        callback = (
            "                    onSmartZoomChanged = { enabled ->\n"
            "                        settings.isReaderSmartZoomEnabled = enabled\n"
            "                        composeReaderController.updateOptions { copy(smartZoom = enabled) }\n"
            "                    },\n"
        )
    else:
        callback = (
            "                    onSmartZoomChanged = { enabled ->\n"
            "                        settings.isReaderSmartZoomEnabled = enabled\n"
            "                    },\n"
        )
    failures = replace(
        ACTIVITY,
        "                    onAnimationChanged = { animation ->\n",
        callback + "                    onAnimationChanged = { animation ->\n",
        'smart zoom callback in the reader activity', failures)

    if FAILED:
        print('r39 failed: ' + ' | '.join(FAILED))
    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
