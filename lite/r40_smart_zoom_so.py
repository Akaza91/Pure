#!/usr/bin/env python3
"""Pure r40: the engine library smart zoom needs, built into the APK.

2.8.4 builds cpp/smartzoom with CMake through the externalNativeBuild block of its own
app/build.gradle. The manga-only fork's build.gradle replaces that file in the merge and has no
externalNativeBuild block at all, so the target never runs and libsmart_zoom.so never reaches the
APK: SmartZoomNative cannot load and the lens does nothing. Compile that one library with the NDK's
clang and put it where the APK picks native libraries up, src/main/jniLibs.
"""
import glob
import os
import subprocess
import sys

CPP = 'app/src/main/cpp/smartzoom'
SOURCES = ('smart_zoom.cpp', 'smart_zoom_jni.cpp')
HEADER = 'smart_zoom.h'
OUT = 'app/src/main/jniLibs/arm64-v8a/libsmart_zoom.so'
GRADLE = 'app/build.gradle'
FAILED = []


def note(message):
    print('r40: ' + message)
    FAILED.append(message)


def restore_sources():
    sha_file = '/tmp/upstream_sha'
    if not os.path.exists(sha_file):
        note('no upstream sha recorded')
        return
    sha = open(sha_file, encoding='utf-8').read().strip()
    for name in SOURCES + (HEADER,):
        path = os.path.join(CPP, name)
        if os.path.exists(path):
            continue
        subprocess.run(['git', 'checkout', sha, '--', path], capture_output=True, text=True)
        print('r40: %s %s' % ('restored' if os.path.exists(path) else 'MISSING', path))


def ndk_root():
    candidates = []
    for name in ('ANDROID_NDK_HOME', 'ANDROID_NDK_ROOT', 'ANDROID_NDK'):
        value = os.environ.get(name)
        if value:
            candidates.append(value)
    for base in (os.environ.get('ANDROID_HOME'), os.environ.get('ANDROID_SDK_ROOT'),
                 '/usr/local/lib/android/sdk'):
        if base:
            candidates += sorted(glob.glob(os.path.join(base, 'ndk', '*')), reverse=True)
    for candidate in candidates:
        if os.path.isdir(os.path.join(candidate, 'toolchains', 'llvm', 'prebuilt', 'linux-x86_64', 'bin')):
            return candidate
    return None


def install_ndk():
    sdk = os.environ.get('ANDROID_HOME') or os.environ.get('ANDROID_SDK_ROOT') or '/usr/local/lib/android/sdk'
    managers = glob.glob(os.path.join(sdk, 'cmdline-tools', '*', 'bin', 'sdkmanager'))
    if not managers:
        return
    print('r40: installing an NDK with %s' % managers[0])
    subprocess.run([managers[0], '--install', 'ndk;27.0.12077973'], check=False,
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def compiler(root):
    bindir = os.path.join(root, 'toolchains', 'llvm', 'prebuilt', 'linux-x86_64', 'bin')
    for api in (21, 23, 24, 26, 28, 30):
        path = os.path.join(bindir, 'aarch64-linux-android%d-clang++' % api)
        if os.path.exists(path):
            return path
    path = os.path.join(bindir, 'clang++')
    return path if os.path.exists(path) else None


def main():
    if not os.path.exists(GRADLE):
        note('no ' + GRADLE)
        return 1
    text = open(GRADLE, encoding='utf-8').read()
    if 'externalNativeBuild' in text:
        print('r40: the gradle build runs CMake, which builds libsmart_zoom.so itself')
        return 0

    restore_sources()
    for name in SOURCES + (HEADER,):
        if not os.path.exists(os.path.join(CPP, name)):
            note('no source at %s/%s' % (CPP, name))
    if FAILED:
        return 1

    root = ndk_root() or (install_ndk() or ndk_root())
    if root is None:
        note('no NDK on the runner')
        return 1
    clang = compiler(root)
    if clang is None:
        note('no clang++ in %s' % root)
        return 1

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    command = [clang, '-shared', '-fPIC', '-O3', '-std=c++17', '-Wl,--gc-sections',
               '-Wl,--exclude-libs,ALL', '-o', OUT,
               os.path.join(CPP, 'smart_zoom.cpp'), os.path.join(CPP, 'smart_zoom_jni.cpp'), '-llog']
    print('r40: ' + ' '.join(command))
    result = subprocess.run(command, capture_output=True, text=True)
    if result.stdout.strip():
        print(result.stdout[-2000:])
    if result.stderr.strip():
        print(result.stderr[-3000:])
    if result.returncode != 0 or not os.path.exists(OUT):
        note('clang could not build libsmart_zoom.so')
        return 1

    print('r40: libsmart_zoom.so %d bytes' % os.path.getsize(OUT))
    print(subprocess.run(['file', OUT], capture_output=True, text=True).stdout.strip())
    print('r40: NDK %s' % root)
    if FAILED:
        print('r40 failed: ' + ' | '.join(FAILED))
    return 0


if __name__ == '__main__':
    sys.exit(main())
