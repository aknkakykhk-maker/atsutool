"""Capture the public example only, using a fresh mobile browser for each workflow.

python tests/guide_intake.py --out /tmp/intake-guide
Use with tests/review_corrections.py --engine chromium --width 390 for the album/editor.
"""
import argparse
import json
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from mobile import ROOT, WIDTHS, serve


def record(browser, url, out, mode):
    page = browser.new_page(viewport={'width': 390, 'height': WIDTHS[390]},
                            is_mobile=True, has_touch=True, locale='ja-JP', reduced_motion='reduce')
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(
        (url, 'blob:', 'data:')) else r.abort())
    loc = page.locator
    page.set_default_timeout(15000)

    def tap(q):
        loc(q).first.tap()

    def picture(stem):
        page.wait_for_timeout(350)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), stem
        assert not errors, (stem, errors)
        if out:
            page.screenshot(path=out / (stem + '.png'), animations='disabled')
        print(stem, 'OK', flush=True)

    page.goto(url + '#home')
    if mode == 'review':
        picture('home')
    files = {'auto': ('a', 'b'), 'review': ('number', 'a', 'b'), 'partial': ('b',)}
    with page.expect_file_chooser() as handler:
        tap('#home [data-photo-start]')
    handler.value.set_files([ROOT / 'guide' / 'v9' / ('photo-' + s + '.webp') for s in files[mode]])
    if mode == 'auto':
        loc('#recentRead').wait_for(timeout=120000)
        expect(loc('#recentRead')).to_contain_text('自動で登録しました')
        expect(loc('#recentRead [data-view-role]')).to_have_count(3)
        picture('auto')
    else:
        loc('#hrev .qiTitle').wait_for(timeout=120000)
        assert not page.evaluate('localStorage.lmf_hiden_v1 && JSON.parse(localStorage.lmf_hiden_v1).length')
        if mode == 'partial':
            expect(loc('#hrev .qiTitle h2')).to_have_text('上の画像を足す')
            expect(loc('#hrev .qiAdd')).to_contain_text('スクショを足す')
            picture('partial')
            page.close()
            return
        expect(loc('.qiTitle strong')).to_have_text('秘伝数 39')
        picture('read')
        tap('[data-qi-name="0"]')
        expect(loc('[data-qinput="0"]')).to_have_value('さくら')
        picture('name')
        tap('[data-qclose]')
        tap('[data-qtype="0"]')
        expect(loc('.qiTypeEdit [data-type-verified]')).to_be_visible()
        picture('species')
        tap('[data-qtype="0"]')
        tap('[data-quick-full="power"]')
        expect(loc('#rvp0')).to_have_value('12345')
        picture('power')
        tap('[data-quick-back]')
        tap('[data-qcards="2"]')
        expect(loc('[data-rgcard]')).to_have_count(12)
        picture('cards')
        tap('[data-rgmode="0|source"]')
        expect(loc('[data-dsource] img').first).to_be_visible()
        picture('source')
        tap('[data-rgmode="0|result"]')
        tap('[data-quick-save]')
        loc('#recentRead').wait_for(timeout=20000)
        picture('saved')
        # The example images are generated from public guide data. Follow the
        # same route as a user opening the freshly saved parent's photo.
        tap('#recentRead [data-view-role="0"]')
        expect(loc('#hsd .hmx').first.locator('.albumImage').first).to_be_visible()
        picture('whole')
        tap('#hsd [data-hlight="cards"]')
        expect(loc('#hsd .hmx')).to_have_count(3)
        for role, count in enumerate([15, 12, 12]):
            expect(loc('#hsd .hmx').nth(role).locator('.allCuts canvas')).to_have_count(count)
        picture('individual')
        tap('#hsd [data-hlight="common"]')
        expect(loc('#hsd [data-hlight="III"]').first).to_be_enabled()
        picture('shared')
        tap('#hsd [data-hlight="all"]')
        tap('#hsd [data-hsv=p]')
        expect(loc('#hsd .hmx').first.locator('.albumImage').first).to_be_visible()
    saved = json.loads(page.evaluate('localStorage.lmf_hiden_v1'))
    assert len(saved) == 1 and saved[0]['n'] == 'さくら'
    assert saved[0]['sp'] == ['ピクシー', 'ライガー', 'モッチー']
    if mode == 'review':
        assert saved[0]['pw'] == '12345'
    else:
        assert not saved[0].get('pw')
    page.close()


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--out', type=Path)
    cli.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = cli.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    server, url = serve(ROOT)
    try:
        with sync_playwright() as pw:
            br = pw[args.engine].launch(**({'executable_path': shutil.which('chromium')}
                                           if args.engine == 'chromium' else {}))
            for flow in ('review', 'auto', 'partial'):
                record(br, url, args.out, flow)
            br.close()
    finally:
        server.shutdown()
        server.server_close()
