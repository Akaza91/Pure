"""Pure item 10: the approved icon, at every density and as the adaptive icon."""
import os
import shutil
import subprocess
import sys

try:
    from PIL import Image, ImageDraw
except ImportError:
    subprocess.check_call([sys.executable, '-m', 'pip', 'install', '--quiet', 'pillow'])
    from PIL import Image, ImageDraw

RES = 'app/src/main/res'
ICON = 'pure/assets/pure-icon-1024.png'

raw = Image.open(ICON).convert('RGBA')
bgc = raw.getpixel((512, 60))
if bgc[3] < 8:
    # the corners of the source are cut away; read the colour from the middle of the top band
    for y in (60, 120, 200):
        for x in (512, 200, 800):
            px = raw.getpixel((x, y))
            if px[3] > 200:
                bgc = px
                break
        if bgc[3] > 200:
            break
bg_hex = '#%02X%02X%02X' % bgc[:3]
# The launcher icon is a square: a transparent corner would come out black once the webp drops
# its alpha, so the artwork is laid on its own background colour first.
icon = Image.new('RGBA', raw.size, bgc[:3] + (255,))
icon.paste(raw, (0, 0), raw)
print('icon source', icon.size, 'background', bg_hex)

densities = {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}
fg_sizes = {'mdpi': 108, 'hdpi': 162, 'xhdpi': 216, 'xxhdpi': 324, 'xxxhdpi': 432}

for d, size in densities.items():
    dpath = os.path.join(RES, 'mipmap-' + d)
    os.makedirs(dpath, exist_ok=True)
    icon.resize((size, size), Image.LANCZOS).convert('RGB').save(
        os.path.join(dpath, 'ic_launcher.webp'), 'WEBP', quality=95, method=6)

    big = icon.resize((size * 4, size * 4), Image.LANCZOS)
    mask = Image.new('L', (size * 4, size * 4), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size * 4 - 1, size * 4 - 1), fill=255)
    rnd = Image.new('RGBA', (size * 4, size * 4), (0, 0, 0, 0))
    rnd.paste(big, (0, 0), mask)
    rnd.resize((size, size), Image.LANCZOS).save(
        os.path.join(dpath, 'ic_launcher_round.webp'), 'WEBP', quality=95, method=6)

    fsize = fg_sizes[d]
    fg = Image.new('RGBA', (fsize, fsize), (0, 0, 0, 0))
    inner = int(fsize * 0.66)
    art = icon.resize((inner, inner), Image.LANCZOS)
    px = art.load()
    for yy in range(art.size[1]):
        for xx in range(art.size[0]):
            r, g, b, a = px[xx, yy]
            if a and abs(r - bgc[0]) < 34 and abs(g - bgc[1]) < 34 and abs(b - bgc[2]) < 34:
                px[xx, yy] = (r, g, b, 0)
    off = (fsize - inner) // 2
    fg.paste(art, (off, off), art)
    fg.save(os.path.join(dpath, 'ic_launcher_foreground.webp'), 'WEBP', quality=95, method=6)

with open(os.path.join(RES, 'values/ic_launcher_background.xml'), 'w', encoding='utf-8') as f:
    f.write('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
            '    <color name="ic_launcher_background">%s</color>\n</resources>\n' % bg_hex)

for name in ('ic_launcher.xml', 'ic_launcher_round.xml'):
    p = os.path.join(RES, 'mipmap-anydpi-v26', name)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        f.write('<?xml version="1.0" encoding="utf-8"?>\n'
                '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
                '    <background android:drawable="@color/ic_launcher_background"/>\n'
                '    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>\n'
                '</adaptive-icon>\n')

print('icon: every density + adaptive icon, background %s' % bg_hex)
