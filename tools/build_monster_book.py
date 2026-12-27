"""Build atsutool's local monster index from an offline copy of the strategy site.

Input: monsters.html, its monster/*.jpg and monsters/*/*/*.html files.
The smaller flat mirror {id}.jpg and pages/{id}.html is supported too.
Usage: python tools/build_monster_book.py /path/to/mirror [--check]
Dependencies: Pillow and numpy, plus ImageMagick montage for a new build.
No network or user data involved.
"""
import argparse
import hashlib
import html
import json
import re
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
APTITUDES = ('砂漠', '森林', '海岸', '雪山', '火山', '遠', '中', '近', '零')
OTHER = ('レアモン', 'ロード種', 'ノーブル')


def face_signature(file):
    """Local luminance and two signed colour differences on a circular 9x9 grid."""
    with Image.open(file) as im:
        rgb = np.array(im.convert('RGB').resize((64, 64), Image.Resampling.LANCZOS), np.float32)
    uv = np.array([(x, y) for y in range(-4, 5) for x in range(-4, 5)
                   if x*x + y*y <= 20], np.float32)
    centers = np.rint(32 + uv * 5.5).astype(int)
    g = np.arange(-4, 4)
    samples = centers[:, None, :] + np.stack(np.meshgrid(g, g), -1).reshape(1, -1, 2)
    blocks = rgb[samples[:, :, 1], samples[:, :, 0]].mean(1)
    red, green, blue = blocks.T
    lum = blocks @ np.array([.299, .587, .114], np.float32)
    values = np.stack([lum, 128+(red-green).clip(-115, 115), 128+(blue-green).clip(-115, 115)], -1)
    return values.round().astype(np.uint8).tobytes()


def build(mirror, main):
    page = (mirror/'monsters.html').read_text()
    blood = dict(re.findall(r'class="blood-picker-icon" src="img/blood/128/(\w+)\.jpg" alt="([^"]+)"', page))
    if len(blood) != len(main) or set(blood.values()) != set(main):
        raise ValueError('Check the main bloodline table before updating the index')
    labels, images = [], []
    descriptors = bytearray()
    ids, names = set(), set()
    entries = re.findall(r'<a class="mon-card monster-card" (.*?)</a>', page, re.S)
    if not entries or len(entries) != page.count('class="mon-card-img"'):
        raise ValueError('Unexpected card layout')
    for entry in entries:
        path, branch, slug, key = re.search(
            r'href="(monsters/([a-z]+)/([a-z]+)/([0-9]{4})\.html)"', entry).groups()
        image, name = re.search(r'class="mon-card-img" src="(monster/[\w-]+\.jpg)" alt="([^"]+)"', entry).groups()
        name = html.unescape(name)
        aura = re.search('data-aura="([赤青黄緑白黒])"', entry)[1]
        family = re.search('data-mon="([^"]+)"', entry)[1]
        limited = re.findall('class="mon-card-limited">([^<]+)', entry)
        sub = re.search('副血統：([^<]+)', entry)[1]
        if key in ids or name in names or sub not in (*main, *OTHER):
            raise ValueError(f'{key}: duplicate or unknown bloodline')
        ids.add(key)
        names.add(name)
        profile = mirror/path
        source = mirror/image
        if not profile.is_file():
            profile = mirror/'pages'/(key+'.html')
        if not source.is_file():
            source = mirror/(key+'.jpg')
        doc = profile.read_text()
        title = html.unescape(re.search('<h1[^>]*>([^<]+)</h1>', doc)[1])
        pair = re.findall(r'<span class="bloodline-value">([^<]+)</span>', doc)
        if name != title or pair[:2] != [blood[slug], sub]:
            raise ValueError(f'{key}: main page and detail page disagree')
        cells = dict(re.findall(r'<span class="basics-cell-label">([^<]+)</span><b [^>]*>([^<]*)</b>', doc))
        ranks = ''.join(cells.get(k, '?') for k in APTITUDES)
        if not re.fullmatch('[A-G?]{9}', ranks):
            raise ValueError(f'{key}: unrecognized aptitude data')
        labels.append([key, name, blood[slug], sub, family, aura, limited[0] if limited else '', ranks, branch+'/'+slug])
        descriptors.extend(face_signature(source))
        images.append(source)
    return labels, descriptors, images


def thumbnails(files, existing=None):
    """Display-only 6×6 WebP tiles. Do not make a request for each search result."""
    names = []
    for start in range(0, len(files), 36):
        group = files[start:start+36]
        if existing is None:
            # Square tiles, including the last, so CSS can use the same percentages.
            data = subprocess.check_output([
                'montage', *group, '-size', '64x64', *(['xc:#fffdf5']*(36-len(group))),
                '-thumbnail', '64x64!',
                '-tile', '6x6', '-geometry', '+0+0', '-strip', '-quality', '80', 'webp:-'])
            name = 'portraits/' + hashlib.sha256(data).hexdigest()[:12] + '.webp'
            (ROOT/name).parent.mkdir(exist_ok=True)
            (ROOT/name).write_bytes(data)
        else:
            name = existing[start//36]
            checksum = hashlib.sha256((ROOT/name).read_bytes()).hexdigest()[:12]
            if name != f'portraits/{checksum}.webp':
                raise ValueError(f'Wrong thumbnail digest: {name}')
        with Image.open(ROOT/name) as tile:
            if tile.size != (384, 384):
                raise ValueError(f'Unexpected sheet dimensions: {name}')
            sheet = np.array(tile.convert('RGB'), np.float32)
            for i, file in enumerate(group):
                y, x = divmod(i, 6)
                face = sheet[64*y:64*y+64, 64*x:64*x+64]
                with Image.open(file) as im:
                    ref = np.array(im.convert('RGB').resize((64,64), Image.Resampling.LANCZOS))
                if np.mean(np.abs(face-ref)) > 15:
                    raise ValueError(f'Wrong portrait for {file} in {name}')
        names.append(name)
    return names


def emit(rows, data, names):
    # Bind the lookup table and vectors together. Never rely on the order of a previous release.
    payload = b''.join(row[0].encode('ascii') for row in rows) + data
    filename = 'ocr/faces-' + hashlib.sha256(payload).hexdigest()[:12] + '.bin'
    def safe(row):
        return json.dumps(row, ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    lines = '\n'.join(' '+safe(row)+',' for row in rows)
    block = f"// BEGIN MONSTER BOOK\nconst bookFile='{filename}';\nconst bookTiles={safe(names)};\nconst bookRows=[\n{lines}\n];\n// END MONSTER BOOK"
    return block, filename, payload


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('mirror', type=Path)
    ap.add_argument('--check', action='store_true')
    args = ap.parse_args()
    target = ROOT/'index.html'
    before = target.read_text()
    table = json.JSONDecoder().raw_decode(before.split('const D=', 1)[1])[0]
    rows, data, files = build(args.mirror, table['m'])
    old = json.JSONDecoder().raw_decode(before.split('const bookTiles=', 1)[1])[0] if args.check else None
    block, filename, payload = emit(rows, data, thumbnails(files, old))
    after, n = re.subn(r'// BEGIN MONSTER BOOK.*?// END MONSTER BOOK', lambda m: block, before, flags=re.S)
    if n != 1:
        raise ValueError('Expected exactly one table')
    if args.check:
        if before != after or (ROOT/filename).read_bytes() != payload:
            raise ValueError('Catalog drift')
    else:
        (ROOT/filename).write_bytes(payload)
        target.write_text(after)
    print(len(rows), 'monsters,', sum('?' in row[7] for row in rows), 'incomplete aptitude rows,', len(payload), 'bytes', filename)


if __name__ == '__main__':
    main()
