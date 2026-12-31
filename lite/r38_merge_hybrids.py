#!/usr/bin/env python3
"""Pure r38: repair the files the manga-only merge left as hybrids against 2.8.4.

The merge takes the fork's side on conflicting hunks. Where 2.8.4 rewrote a body and the fork
had changed the code around it, the merged file calls 2.8.4 helpers whose imports came from the
fork's side and were dropped, keeps the fork's older signature in front of 2.8.4's body, or
calls a 2.8.4 function without the argument it now needs. Each entry below repairs one of those
without touching anything KoTo Lite added.
"""
import os
import subprocess
import sys

APP = 'app/src/main/kotlin/org/skepsun/kototoro'
DDM = APP + '/download/ui/dialog/DownloadDialogViewModel.kt'
SETTINGS = APP + '/settings/SettingsActivity.kt'
RVM = APP + '/reader/ui/ReaderViewModel.kt'

RESTORE = [
    APP + '/reader/domain/DetectReaderModeUseCase.kt',
]

IMPORTS = {
    DDM: [
        'org.skepsun.kototoro.core.model.isNsfw',
        'org.skepsun.kototoro.sourcescore.SourceProbeGate',
        'org.skepsun.kototoro.sourcescore.withUserProbeOrigin',
    ],
    RVM: [
        'org.skepsun.kototoro.core.prefs.ReaderMode',
        'org.skepsun.kototoro.core.prefs.ReaderModeOrigin',
        'org.skepsun.kototoro.reader.domain.DetectReaderModeUseCase',
    ],
}

# 2.8.4 hands the install session back with the activity's task id; the fork's call sites
# predate that argument. Activity.getTaskId() is what the argument is.
INSTALL_RETURN_OLD = 'onInstallerActivityReturned()'
INSTALL_RETURN_NEW = 'onInstallerActivityReturned(taskId)'

# 2.8.4's use case answers with a verdict about the pages, not with a mode; the reader maps it.
SAVE_MODE_OLD = (
    '            dataRepository.saveReaderMode(\n'
    '                manga = manga,\n'
    '                mode = newMode,\n'
    '            )\n'
)
SAVE_MODE_NEW = (
    '            dataRepository.saveReaderMode(\n'
    '                manga = manga,\n'
    '                mode = newMode,\n'
    '                origin = ReaderModeOrigin.MANUAL,\n'
    '            )\n'
)

DETECT_OLD = '                                detectReaderModeUseCase(manga, newState)\n'
DETECT_NEW = (
    '                                when (detectReaderModeUseCase(manga, newState.chapterId)) {\n'
    '                                    DetectReaderModeUseCase.Verdict.WEBTOON -> ReaderMode.WEBTOON\n'
    '                                    DetectReaderModeUseCase.Verdict.PAGED -> settings.defaultReaderMode\n'
    '                                    DetectReaderModeUseCase.Verdict.UNKNOWN -> settings.defaultReaderMode\n'
    '                                }\n'
)


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def main():
    failures = 0

    sha_file = '/tmp/upstream_sha'
    if os.path.exists(sha_file):
        sha = read(sha_file).strip()
        for path in RESTORE:
            result = subprocess.run(['git', 'checkout', sha, '--', path], capture_output=True, text=True)
            if result.returncode == 0:
                print('restored upstream version of', path)
            else:
                print('could not restore', path, result.stderr.strip()[:200])
                failures += 1
    else:
        print('no upstream sha recorded; restores skipped')
        failures += 1

    for path, names in IMPORTS.items():
        text = read(path)
        missing = [name for name in names if ('import ' + name + '\n') not in text]
        if not missing:
            print('imports already present in', os.path.basename(path))
            continue
        at = text.index('\n', text.index('package ')) + 1
        block = ''.join('\nimport ' + name for name in missing)
        write(path, text[:at] + block + text[at:])
        print('added %d imports to %s' % (len(missing), os.path.basename(path)))

    text = read(SETTINGS)
    count = text.count(INSTALL_RETURN_OLD)
    if count == 0:
        print('r38: no installer-return call left in SettingsActivity.kt')
        failures += 1
    else:
        write(SETTINGS, text.replace(INSTALL_RETURN_OLD, INSTALL_RETURN_NEW))
        print('gave the installer-return call its task id in %d places' % count)

    text = read(RVM)
    if SAVE_MODE_OLD not in text:
        print('r38: saveReaderMode call not found in ReaderViewModel.kt')
        failures += 1
    else:
        write(RVM, text.replace(SAVE_MODE_OLD, SAVE_MODE_NEW, 1))
        print('told saveReaderMode the switch was manual in ReaderViewModel.kt')
        text = read(RVM)

    if DETECT_OLD not in text:
        print('r38: reader mode detection call not found in ReaderViewModel.kt')
        failures += 1
    else:
        write(RVM, text.replace(DETECT_OLD, DETECT_NEW, 1))
        print('mapped the reader-mode verdict back to a mode in ReaderViewModel.kt')

    return 1 if failures else 0


if __name__ == '__main__':
    sys.exit(main())
