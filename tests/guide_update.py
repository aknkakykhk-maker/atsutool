"""更新前のガイドを開いたまま配信先を替える。比較元は V12r (5c8d3df)。"""
import argparse
import re
import shutil
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.request import urlopen

from playwright.sync_api import expect, sync_playwright
from guide_cache import Switch, V
from score_rules import Rules
from mobile import ROOT, WIDTHS

OLD = '?v=v12-20261229r'


def check(browser, base, url, width):
    page = browser.new_page(viewport=dict(width=width, height=WIDTHS[width]), is_mobile=True,
                            has_touch=True, reduced_motion='reduce', locale='ja-JP')
    loc = page.locator
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    Switch.current, Switch.requests, Switch.ranges = base, [], False
    old = url + 'guide.html' + OLD
    page.goto(old + '#numbers/2')
    expect(loc('#topic')).to_contain_text('＋12.5')
    assert not any('index.html' in r for r in Switch.requests)
    Switch.current = ROOT
    # 初めて図を開く時点でサーバーだけが更新済み。旧ガイドは読み直しを促す。
    page.goto(old + '#mechanism/5')
    expect(loc('#familyDiagram')).to_contain_text('再読み込み')
    expect(loc('#familyDiagram svg')).to_have_count(0)
    page.goto(old + '#numbers/1')
    img = loc('figure img.capture').first
    img.evaluate('i=>i.decode()')
    path = 'guide/v8/rank-threshold.webp'
    assert img.get_attribute('src') == path + OLD
    assert urlopen(url + path + OLD).read() == (base / path).read_bytes()
    page.goto(old + '#numbers/2')
    expect(loc('#topic')).to_contain_text('＋12.5')

    # 旧ガイド側で既に計算例を読み込んでいた場合。図を閉じてもう一度開く。
    warm = browser.new_page(viewport=dict(width=width, height=WIDTHS[width]), is_mobile=True,
                            has_touch=True, locale='ja-JP')
    try:
        Switch.current = base
        Switch.requests.clear()
        warm.goto(old + '#numbers/2')
        expect(warm.locator('#topic')).to_contain_text('＋12.5')
        warm.goto(old + '#mechanism/6')
        expect(warm.locator('#familyDiagram svg').first).to_have_attribute(
            'aria-label', re.compile('625、判定☆'))
        warm.goto(old + '#numbers/2')
        expect(warm.locator('#topic')).to_contain_text('＋12.5')
        assert Switch.requests.count('/index.html' + OLD) == 1
        Switch.current = ROOT
        warm.goto(old + '#mechanism/5')
        expect(warm.locator('#familyDiagram')).to_contain_text('12.5 × 4 ＝ ＋50')
        assert Switch.requests.count('/index.html' + OLD) == 1
    finally:
        warm.close()

    # 新ガイドは本体への通信なしで、文・図・計算例を表示できる。
    version = Rules.of(ROOT).version
    common, gain, total, folder = {
        '2026-12-27': ('12.5', 50, '625', 'v8'),
        '2026-12-31': ('10', 40, '603.5', 'v13'),
    }[version]
    Switch.requests.clear()
    current = url + 'guide.html' + V
    page.goto(current + '#numbers/2')
    expect(loc('#topic')).to_contain_text(f'3体なら合計で＋{common}')
    page.goto(current + '#mechanism/5')
    expect(loc('#familyDiagram')).to_contain_text(f'{common} × 4 ＝ ＋{gain}')
    page.goto(current + '#mechanism/6')
    expect(loc('#familyDiagram svg').first).to_have_attribute('aria-label', re.compile(re.escape(total) + '、判定☆'))
    assert not any('index.html' in r for r in Switch.requests)
    page.goto(current + '#numbers/1')
    img.evaluate('i=>i.decode()')
    assert img.get_attribute('src') == f'guide/{folder}/rank-threshold.webp' + V
    page.goto(current + '#watch')
    expect(loc('#filmPoints')).to_be_visible()
    assert page.evaluate('''() => {
        const box = selector => document.querySelector(selector).getBoundingClientRect();
        return box('#filmPoints').bottom <= box('#film').top &&
            box('.filmParts button').bottom <= box('#guideTabs').top &&
            document.documentElement.scrollWidth <= innerWidth + 1;
    }''')
    assert not errors, errors
    print('PASS', browser.browser_type.name, width, 'open guide, warm and cold cache, old and new photos, video', flush=True)
    page.close()


def published_images(base):
    for path in (base / 'guide').rglob('*.webp'):
        name = path.relative_to(base)
        assert (ROOT / name).read_bytes() == path.read_bytes(), name


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('base', type=Path)
    parser.add_argument('--engine', choices=['chromium','webkit'])
    args = parser.parse_args()
    server = ThreadingHTTPServer(('127.0.0.1', 0), Switch)
    Thread(target=server.serve_forever, daemon=True).start()
    try:
        with sync_playwright() as pw:
            for name in [args.engine] if args.engine else ['chromium', 'webkit']:
                browser = pw[name].launch(executable_path=shutil.which(name) if name == 'chromium' else None)
                for width in WIDTHS:
                    check(browser, args.base.resolve(), 'http://127.0.0.1:%d/' % server.server_port, width)
                browser.close()
        published_images(args.base)
    finally:
        server.shutdown()
        server.server_close()
