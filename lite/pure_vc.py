"""Set app/build.gradle versionCode to a given value (the r-chain scripts each expect one)."""
import re
import sys

value = sys.argv[1]
path = 'app/build.gradle'
s = open(path, encoding='utf-8').read()
match = re.search(r'versionCode = \d+', s)
if match is None:
    raise SystemExit('versionCode line not found')
if match.group(0) == 'versionCode = %s' % value:
    print('versionCode already %s' % value)
    raise SystemExit(0)
open(path, 'w', encoding='utf-8').write(s.replace(match.group(0), 'versionCode = %s' % value, 1))
print('versionCode -> %s' % value)
