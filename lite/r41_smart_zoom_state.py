#!/usr/bin/env python3
"""Pure r41: hand the smart zoom switch to the reader's gestures.

The switch, the preference and the detector were all in place, but the reader never saw the
switch: ComposeReaderController builds ComposeReaderScreenRoot without a smartZoom argument, so
the composable kept its own default of false, the tap gesture modifier always took its no-lens
branch, and holding on a page did nothing at all. Pass the live options state through, the same
value the switch writes, so the gesture layer opens the lens.
"""
import os
import re
import sys

CONTROLLER = 'app/src/main/kotlin/org/skepsun/kototoro/reader/ui/compose/ComposeReaderController.kt'
PATTERN = re.compile(r'^([ \t]*)smartZoomModel = smartZoomModel,[ \t]*$', re.M)
FAILED = []


def note(message):
    print('r41: ' + message)
    FAILED.append(message)


def main():
    if not os.path.exists(CONTROLLER):
        note('no controller at ' + CONTROLLER)
        return 1
    text = open(CONTROLLER, encoding='utf-8').read()
    if 'smartZoom = chromeState.options.smartZoom,' in text:
        print('r41: the reader already gets the switch')
        return 0
    if 'chromeState.options.smartZoom' in text and 'smartZoom = ' in text:
        print('r41: a smart zoom argument is already there')
        return 0
    matches = PATTERN.findall(text)
    if len(matches) != 1:
        note('expected one smartZoomModel argument in the controller, found %d' % len(matches))
        return 1
    if 'chromeState' not in text:
        note('the controller has no chromeState to read the switch from')
        return 1
    text = PATTERN.sub(
        lambda m: m.group(0) + '\n' + m.group(1) + 'smartZoom = chromeState.options.smartZoom,', text, count=1)
    open(CONTROLLER, 'w', encoding='utf-8').write(text)
    print('r41: the reader now gets the smart zoom switch')
    return 0


if __name__ == '__main__':
    sys.exit(main())
