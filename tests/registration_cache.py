"""Check actual cached guide images and saved inventory across an app update.

python tests/registration_cache.py ../v11f --out /tmp/registration-cache
No interception, cache clearing or CDP calls. Video seeking has its own tests.
"""
import argparse
import re
import shutil
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright

from guide_cache import Switch, V, photo
from score_rules import Rules
from mobile import ROOT, WIDTHS, sample


def verify(browser, before, url, width, out):
    engine = browser.browser_type.name
    page = browser.new_page(viewport={'width': width, 'height': WIDTHS[width]}, locale='ja-JP',
                            is_mobile=True, has_touch=True, reduced_motion='reduce')
    page.set_default_timeout(12000)
    loc = page.locator
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.on('response', lambda r: errors.append((r.status, r.url)) if r.status >= 400 else None)
    Switch.current = before
    Switch.requests = []
    Switch.ranges = False
    prev = re.search(r'guide\.html(\?v=[\w-]+)', (before/'index.html').read_text())[1]
    assert prev != V
    try:
        page.goto(url)
        page.evaluate('r=>localStorage.lmf_hiden_v1=JSON.stringify(r)', sample())
        raw = page.evaluate('localStorage.lmf_hiden_v1')
        page.goto(url + prev + '#home')
        page.goto(url + 'guide.html' + prev + '#start/2')
        loc('figure img.capture').first.evaluate('i=>i.decode()')
        old_home = '/guide/v9/start.webp' + prev
        assert old_home in Switch.requests
        # Establish a cache hit for a real image at the old URL before switching roots.
        page.goto(url + 'guide.html' + prev + '#start/3')
        loc('figure img.capture').first.evaluate('i=>i.decode()')
        page.goto(url + 'guide.html' + prev + '#start/2')
        loc('figure img.capture').first.evaluate('i=>i.decode()')
        assert Switch.requests.count(old_home) == 1, Switch.requests
        Switch.current = ROOT
        Switch.requests.clear()
        response = page.goto(url + V + '#home')
        assert response.body() == (ROOT/'index.html').read_bytes(), 'unexpected app response'
        expect(loc('#home .hpLearn')).to_have_attribute('href', 'guide.html' + V + '#shot')
        loc('#home .hpLearn').tap()
        expect(loc('#topic')).to_have_attribute('data-page', 'shot')
        assert '?' + urlsplit(page.url).query == V, (page.url, page.evaluate('location.href'), Switch.requests[:14])
        # v12 の画像は登録の6項目以外にもある。相性・早引き表などの画面も実際に開く。
        keys = ['start', 'shot', 'detail', 'fix', 'extra', 'look', 'conditions', 'update', 'match', 'plan', 'table']
        steps = page.evaluate('keys=>keys.map(k=>[k,topics[k].steps.length])', keys)
        visits = 0
        for key, count in steps:
            for step in range(1, count + 1):
                page.goto(url + 'guide.html' + V + f'#{key}/{step}')
                page.wait_for_function("""a=>document.querySelector('#topic').dataset.page===a[0] &&
                    document.querySelector('#title').dataset.num==a[1] &&
                    !document.querySelector('[aria-busy=true]')""", arg=[key, step])
                imgs = loc('figure img.capture').evaluate_all("""async list=>Promise.all(list.map(async i=>{
                    await i.decode();
                    return [i.naturalWidth, new URL(i.src).search];
                }))""")
                assert all(w > 0 and v == V for w, v in imgs), (key, step, imgs)
                assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (key, step)
                assert not errors, (key, step, errors)
                visits += 1
                if out and (key, step) in [('start', 2), ('fix', 4), ('fix', 11), ('look', 4), ('extra', 7)]:
                    page.screenshot(path=out/f'{engine}-{width}-{key}-{step}.png', animations='disabled')
        requests = [r for r in Switch.requests if r.startswith('/guide/') and r.endswith(('.webp'+V, '.png'+V))]
        assert '/guide/v9/start.webp' + V in requests
        # 旧ガイドだけで使う10枚も残す。現行の全画像は上の操作で取得した履歴と照合する。
        archived = {'held-candidates', 'held-home-filter', 'held-home-pairs', 'held-home-reverse',
                    'held-home-secrets', 'held-pairs', 'held-reverse', 'kin-icons', 'kin-lock', 'kin-right'}
        version = Rules.of(ROOT).version
        names = {p.stem for p in (ROOT / 'guide/v12').glob('*.webp')}
        assert len(names) >= 48 and archived <= names
        # 比較の画面の写真は v14 に分けた。compare-before は説明の文書だけで使う。
        added = {p.stem for p in (ROOT / 'guide/v14').glob('*.webp')} - {'compare-before'}
        assert added == {'compare', 'reread', 'reread-result', 'hand-add'}
        expected = {photo(key, version) for key in (names | added) - archived}
        assert not expected.difference(requests), expected.difference(requests)
        for name in names:
            path = Path('guide/v12') / f'{name}.webp'
            if (before / path).is_file():
                assert (before / path).read_bytes() == (ROOT / path).read_bytes(), path
        # 現行ガイドから外れた旧URLでも画像を読み込めるか、旧版のクエリで確かめる。
        legacy = {f'/guide/v12/{key}.webp' for key in names if f'/guide/v12/{key}.webp{V}' not in expected}
        assert not [r for r in Switch.requests if prev in r], Switch.requests
        await_images = '''async paths => Promise.all(paths.map(async src => {
            const img = new Image(); img.src = src; await img.decode(); return img.naturalWidth;
        }))'''
        assert all(page.evaluate(await_images, [path + prev for path in sorted(legacy)]))
        assert all(path + prev in Switch.requests for path in legacy)
        back = loc('#guideTabs [data-tab=hold]')
        expect(back).to_have_attribute('href', './' + V + '#list')
        back.tap()
        loc('#hl [data-hopen]').first.wait_for()
        # The app consumes the guide's #list route with replaceState.
        assert page.url == url + V, page.url
        assert raw == page.evaluate('localStorage.lmf_hiden_v1')
        assert not errors, errors
        print(engine, width, prev, visits, 'steps,', len(expected), 'new images, warm cache OK', flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('--engine', choices=['chromium', 'webkit'])
    parser.add_argument('--width', type=int, choices=WIDTHS)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(exist_ok=True, parents=True)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Switch)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            for name in [args.engine] if args.engine else ['chromium', 'webkit']:
                browser = pw[name].launch(**({'executable_path': shutil.which(name)} if name == 'chromium' else {}))
                for width in [args.width] if args.width else WIDTHS:
                    verify(browser, args.before.resolve(), f'http://127.0.0.1:{server.server_port}/', width, args.out)
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
