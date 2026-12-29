"""Set app/build.gradle versionCode to a given value (the r-chain scripts each expect one)."""
import re
import sys

value = sys.argv[1]
path = 'app/build.gradle'
s = open(path, encoding='utf-8').read()
s2 = re.sub(r'versionCode = \d+', 'versionCode = %s' % value, s, count=1)
assert s2 != s, 'versionCode line not found'
open(path, 'w', encoding='utf-8').write(s2)
print('versionCode -> %s' % value)
