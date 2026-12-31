#!/usr/bin/env python3
"""Pure r38: repair the files the manga-only merge left as hybrids against 2.8.4.

The merge takes the fork's side on conflicting hunks. Where 2.8.4 rewrote a body and the fork
had changed the signature around it, the merged file calls 2.8.4 helpers whose imports came
from the fork's side and were dropped, or keeps the fork's older signature in front of 2.8.4's
body. Files listed in RESTORE are ones no KoTo Lite patch touches, so upstream's own version is
what compiles; the rest only need the imports 2.8.4 gave them back.
"""
import os
import subprocess
import sys

APP = 'app/src/main/kotlin/org/skepsun/kototoro'

RESTORE = [
    APP + '/reader/domain/DetectReaderModeUseCase.kt',
]

IMPORTS = {
    APP + '/download/ui/dialog/DownloadDialogViewModel.kt': [
        'org.skepsun.kototoro.core.model.isNsfw',
        'org.skepsun.kototoro.sourcescore.SourceProbeGate',
        'org.skepsun.kototoro.sourcescore.withUserProbeOrigin',
    ],
}


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def main():
    sha_file = '/tmp/upstream_sha'
    if os.path.exists(sha_file):
        sha = read(sha_file).strip()
        for path in RESTORE:
            result = subprocess.run(['git', 'checkout', sha, '--', path], capture_output=True, text=True)
            if result.returncode == 0:
                print('restored upstream version of', path)
            else:
                print('could not restore', path, result.stderr.strip()[:200])
    else:
        print('no upstream sha recorded; restores skipped')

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
    return 0


if __name__ == '__main__':
    sys.exit(main())
