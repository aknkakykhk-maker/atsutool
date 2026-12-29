"""Register overlapping guide shots. A changing favourite icon is outside the card grid."""
import argparse
import base64
from io import BytesIO
import json
from pathlib import Path
import shutil

from PIL import Image, ImageDraw
from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, WIDTHS, serve
from saved_append import READ


def inputs():
    root = ROOT / 'guide/v9'
    # Reuse the guide's own heart. Only the second photo of the same grandfather changes.
    art = Image.open(root / 'photo-b.webp').convert('RGB')
    heart = Image.open(root / 'photo-a.webp').crop((74, 240, 121, 290))
    art.paste(heart, (139, 157))
    result = BytesIO()
    art.save(result, 'WEBP', lossless=True)
    return [dict(name=p.name, buffer=p.read_bytes(), mimeType='image/webp')
            for p in [root / 'photo-number.webp', root / 'photo-a.webp']] + [
                dict(name='with-heart.webp', buffer=result.getvalue(), mimeType='image/webp')]


def check_conflicts(page, url, saved, photos):
    # Same registered titles/counts as the happy path. Only the pixels in
    # one photo change. Neither the count nor an old decision can hide them.
    key = json.loads(saved)[0]['id'] + ':1'
    original = base64.b64decode(photos[1].split(',')[1])
    for kind in ('title', 'dots', 'star'):
        art = Image.open(BytesIO(original)).convert('RGB')
        assert art.width == 760
        if kind == 'title':
            art.paste(art.crop((310, 110, 483, 146)), (92, 110))
        elif kind == 'dots':
            for x in (202, 207):
                ImageDraw.Draw(art).line((x, 117, x+2, 121), fill='#472d17', width=2)
        else:
            art.paste(art.crop((194, 150, 218, 174)), (167, 150))
        out = BytesIO()
        art.save(out, 'JPEG', quality=96)
        pair = [photos[0], 'data:image/jpeg;base64,' + base64.b64encode(out.getvalue()).decode()]
        page.evaluate("""([key,pair]) => new Promise((ok,fail) => {
          const open=indexedDB.open('lmf_shots',1);
          open.onerror=()=>fail(open.error);
          open.onsuccess=()=>{
            const db=open.result, tx=db.transaction('im','readwrite');
            tx.objectStore('im').put(pair,key);
            tx.oncomplete=()=>{db.close();ok()};
            tx.onabort=()=>fail(tx.error)
          }
        })""", [key, pair])
        page.goto(url + '?case=' + kind + '#list')
        page.locator('#hl [data-hopen]').first.tap()
        page.locator('#hsd .trioOpen').tap()
        expect(page.locator('#trio .trioPart').nth(1).locator('.albumImage')).to_have_count(2)
        expect(page.locator('#trioChoose')).to_be_visible()
        assert page.evaluate(READ)['images'][1] == pair
        assert page.evaluate('localStorage.lmf_hiden_v1') == saved


def check(page, url, out, before=False):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_default_timeout(20000)
    page.goto(url + '#home')
    loc = page.locator
    tag = f'{page.context.browser.browser_type.name}-{page.viewport_size["width"]}'

    def capture(view):
        page.wait_for_timeout(200)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        if out:
            page.screenshot(path=out / f'{tag}-{view}.png', animations='disabled')

    def album():
        people = loc('#trio .trioPart')
        expect(people).to_have_count(3)
        assert people.evaluate_all('a=>a.map(e=>e.querySelectorAll(".albumImage").length)') == [
            1, 2 if before else 1, 1]
        expect(loc('#trioChoose')).to_be_visible(visible=before)
        if not before:
            expect(people.nth(1).locator('.albumImage img')).to_have_count(1)
            assert people.nth(1).locator('.albumImage img').get_attribute('src') == images[1][1]
        loc('#trioClose').tap()

    with page.expect_file_chooser() as fc:
        loc('#home [data-photo-start]').first.tap()
    fc.value.set_files(inputs())
    loc('[data-qcards="1"]').wait_for(timeout=120000)
    loc('[data-qcards="1"]').tap()
    expect(loc('.rgCompare [data-rgcard]')).to_have_count(12)
    expect(loc('.rgCompare [data-dpics] img:visible').first).to_be_visible()
    expect(loc('.rgCompare .rgChoose')).to_have_count(int(before))
    capture('comparison')
    loc('[data-quick-save]').first.tap()
    loc('#recentRead').wait_for()
    saved = page.evaluate('localStorage.lmf_hiden_v1')
    row, = json.loads(saved)
    assert [len(m['cardOrder']) for m in row['m']] == [15, 12, 12]
    images = page.evaluate(READ)['images']
    assert list(map(len, images)) == [1, 2, 1]
    if not before:
        prefs = page.evaluate('JSON.parse(localStorage.getItem("atsutool.albumView.v1"))')
        assert any(key.startswith(row['id'] + '/1/') and hide == [0] and kind == 'auto'
                   for key, hide, kind in prefs)
    loc('[data-read-album]').tap()
    loc('#trio .trioPart').first.wait_for()
    capture('saved')
    album()

    def reopen():
        page.reload()
        page.goto(url + '#list')
        loc('#hl [data-hopen]').first.tap()
        loc('#hsd .trioOpen').tap()
        album()
        assert page.evaluate(READ)['images'] == images
        assert page.evaluate('localStorage.lmf_hiden_v1') == saved

    reopen()
    if not before:
        loc('#hsd [data-scompare="1"]').tap()
        expect(loc('#scBody .scPhoto img')).to_have_count(1)
        expect(loc('#scBody .scResults .rgHCard')).to_have_count(12)
        loc('[data-scclose]').tap()
        loc('#hsd [data-hsv=g]').tap()
        loc('#hsd [data-hsv=p]').tap()
        member = loc('#hsd .hmx').nth(1)
        expect(member.locator('.albumImage')).to_have_count(1)
        member.locator('.albumSources summary').tap()
        expect(member.locator('.albumSources img')).to_have_count(2)
        # A hand saved before this version has no automatic display preference.
        page.evaluate('localStorage.removeItem("atsutool.albumView.v1")')
        reopen()
        assert page.evaluate('localStorage.getItem("atsutool.albumView.v1")') is None
    if not before and page.viewport_size["width"] == 390:
        check_conflicts(page, url, saved, images[1])
    assert not errors, errors
    print(tag, '39 results, 4 originals, display', [1, 2 if before else 1, 1], flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--width', type=int, choices=WIDTHS)
    parser.add_argument('--engine', choices=['chromium', 'webkit'])
    parser.add_argument('--out', type=Path)
    parser.add_argument('--before', type=Path, help='Run the V12g reproducer against this checkout')
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    server, url = serve((args.before or ROOT).resolve())
    try:
        with sync_playwright() as pw:
            for engine in ([args.engine] if args.engine else ('chromium', 'webkit')):
                b = pw[engine].launch(**({'executable_path': shutil.which('chromium')} if engine == 'chromium' else {}))
                for width in ([args.width] if args.width else WIDTHS):
                    page = b.new_page(viewport={'width': width, 'height': WIDTHS[width]},
                                      is_mobile=True, has_touch=True, reduced_motion='reduce')
                    try:
                        check(page, url, args.out, bool(args.before))
                    finally:
                        page.close()
                b.close()
    finally:
        server.shutdown()
        server.server_close()
