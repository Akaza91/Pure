import re

p = 'app/build.gradle'
s = open(p, encoding='utf-8').read()
s2 = re.sub(r"applicationId '[^']+'", "applicationId 'org.skepsun.kototoro.pure'", s, count=1)
assert s2 != s, 'applicationId not found'
s = re.sub(r'versionCode = \d+', 'versionCode = 1508', s2, count=1)
s = re.sub(r"versionName = '[^']+'", "versionName = '2.8.4'", s, count=1)
# benchmark: no suffix (the applicationId above is final); sign with the repo keystore in CI
old_bench = """\t\tbenchmark {
\t\t\tinitWith release
\t\t\tapplicationIdSuffix = '.lite'
\t\t\tbuildConfigField 'boolean', 'LAN_SYNC_AVAILABLE', 'false'
\t\t\tsigningConfig = signingConfigs.debug
\t\t\tmatchingFallbacks = ['release']
\t\t}"""
new_bench = """\t\tbenchmark {
\t\t\tinitWith release
\t\t\tbuildConfigField 'boolean', 'LAN_SYNC_AVAILABLE', 'false'
\t\t\tif (project.hasProperty('RELEASE_STORE_FILE')) {
\t\t\t\tsigningConfig = signingConfigs.release
\t\t\t} else {
\t\t\t\tsigningConfig = signingConfigs.debug
\t\t\t}
\t\t\tmatchingFallbacks = ['release']
\t\t}"""
if old_bench in s:
    s = s.replace(old_bench, new_bench)
    print('benchmark: .lite suffix dropped, release signing when the keystore is present')
else:
    print('benchmark: block already adapted')
open(p, 'w', encoding='utf-8').write(s)
print('identity: org.skepsun.kototoro.pure vc1508 2.8.4')

# app name
st = 'app/src/main/res/values/strings.xml'
t = open(st, encoding='utf-8').read()
t2 = re.sub(r'(<string name="app_name"[^>]*>)[^<]*(</string>)', r'\1Pure\2', t, count=1)
assert t2 != t, 'app_name not found'
open(st, 'w', encoding='utf-8').write(t2)
print('app name: Pure')

# CI resource caps
g = 'gradle.properties'
t = open(g, encoding='utf-8').read()
for key, val in [
    ('org.gradle.jvmargs', '-Xmx4g -XX:MaxMetaspaceSize=1g -Dfile.encoding=UTF-8'),
    ('kotlin.daemon.jvmargs', '-Xmx4g'),
    ('org.gradle.parallel', 'false'),
    ('org.gradle.workers.max', '2'),
    ('kotlin.incremental', 'false'),
]:
    if re.search(rf'^{re.escape(key)}=', t, re.M):
        t = re.sub(rf'^{re.escape(key)}=.*$', f'{key}={val}', t, flags=re.M)
    else:
        t += f'\n{key}={val}\n'
open(g, 'w', encoding='utf-8').write(t)
print('gradle caps set')
