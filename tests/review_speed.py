"""Compare mobile V11f and the candidate offline, using only shipped examples.

Run python tests/review_speed.py ../v11f. Values are elapsed browser time in
milliseconds, not assertions. Each trial uses a fresh browser context.
"""
import argparse
import json
from pathlib import Path
import shutil
from statistics import median

from playwright.sync_api import sync_playwright

from album_overlap import fixture
from mobile import ROOT, serve


def trial(browser, root, url):
    p = browser.new_page(viewport={'width': 390, 'height': 844}, has_touch=True,
                         is_mobile=True, locale='ja-JP', reduced_motion='reduce')
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))

    def now():
        return p.evaluate('performance.now()')

    try:
        home = p.locator('#home [data-photo-start]')
        p.goto(url + '#home')
        home.wait_for()
        load = p.evaluate("performance.getEntriesByType('navigation')[0].loadEventEnd")
        start = now()
        p.locator('#nav [data-tab=plan]').tap()
        p.locator('#lc [data-c=ハム]').wait_for()
        plan = now() - start

        # Same 84%/JPEG/cropped test as the before and after screenshots.
        p.evaluate(fixture(.84, False))
        p.goto(url + '?review=1#list')
        p.locator('[data-hopen="sample-three"]').first.click()
        p.locator('#hsd .trioOpen').wait_for()
        start = now()
        p.locator('#hsd .trioOpen').click()
        p.locator('#trio .trioPart').last.wait_for()
        album = now() - start

        p.goto(url + '?review=2#home')
        p.evaluate('localStorage.clear()')
        p.reload()
        with p.expect_file_chooser() as fc:
            home.tap()
        files = [root/'guide/v9'/f'photo-{n}.webp' for n in ('number', 'a', 'b')]
        start = now()
        fc.value.set_files(files)
        p.locator('[data-intake]').wait_for(timeout=120000)
        read = now() - start
        # V12q と V12r も「秘伝数」表示。V11f と比較する時は従来の表示を確かめる。
        version = json.loads((root / 'version.json').read_text())['version']
        modern = root == ROOT or version in ('v12-20261229q', 'v12-20261229r')
        assert ('秘伝数 39' if modern else '39枚') in p.locator('[data-intake]').inner_text()
        assert not errors, errors
        return [round(n) for n in (load, plan, album, read)]
    finally:
        p.close()


def compare(before):
    roots = [before, ROOT]
    links = [serve(r) for r in roots]
    data = [[], []]
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
            print(browser.version, 'load plan album read (ms)')
            for i in (0, 1, 1, 0, 0, 1):
                values = trial(browser, roots[i], links[i][1])
                data[i].append(values)
                print(roots[i].name, values, flush=True)
            for root, rows in zip(roots, data):
                print(root.name, 'median', list(map(median, zip(*rows))))
            browser.close()
    finally:
        for server, _ in links:
            server.shutdown()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('before', type=Path)
    compare(parser.parse_args().before.resolve())
