"""Offline touch regression for Zan in the quick comparison and reference table.

python tests/zan_labels.py [--baseline /path/to/old/site] [--engine webkit]
"""
import argparse
import json
import re
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright
from compatibility import ROOT, URL, local_page, source_data


def reference(root):
    html = (root / 'index.html').read_text()
    names, table, _ = source_data(html)  # Checks hashes and the directional midpoints.
    ranges = json.loads(re.search(r'const ZR=(.*?);', html, re.S)[1])
    rows = {}
    for i, name in enumerate(names[:-1]):
        rows[name] = [f'{lo:g}〜{hi:g}（{value:g}）' for (lo, hi), value in
                      zip(ranges[name], [table[-1][i], table[i][-1]])]
    rows['ザン'] = ['20（確定）', '20（確定）']
    return rows


def exercise(browser, root, width, height, before, expected):
    page, errors = local_page(browser, root, width, height, scale=2)
    loc = page.locator
    page.goto(URL + '#ref')
    loc('[data-rt=all]').tap()
    loc('#qOpen').tap()
    observed = []
    for i, role in enumerate(('子', '親①', '親②')):
        slot = loc(f'#qTop [data-qslot="{i}"]')
        slot.tap()
        loc('#qGrid [data-qname="ザン"]').tap()
        assert slot.locator('.zan').is_visible() and slot.locator('span:last-child').inner_text() == 'ザン'
        label = slot.locator('small')
        assert label.is_visible() and label.inner_text() == role
        # CSS content does not appear in textContent or innerText.
        suffix = label.evaluate("e => getComputedStyle(e, '::after').content")
        observed.append(suffix)
        assert ('・仮' in suffix if before else suffix in ('none', 'normal', '""')), (width, role, suffix)
    scores = loc('#qTop [data-qswap] b')
    assert scores.all_text_contents() == ['20', '20', '20'] and loc('#qSum').inner_text() == '60'
    loc('#qTop [data-qslot="1"]').tap()
    loc('#qGrid [data-qname="ドラゴン"]').tap()
    assert scores.all_text_contents() == ['38', '20', '34.5'] and loc('#qSum').inner_text() == '92.5'
    loc('#sh_quick .shx').tap()
    loc('[data-rt=how]').tap()
    assert loc('#zan').is_visible()
    actual = loc('#zan tr').evaluate_all('rows => rows.map(r => [...r.cells].map(c => c.innerText))')
    assert len(actual) == 34 and {n: [a, b] for n, a, b in actual} == expected, (width, actual)
    assert not errors, errors
    print('before' if before else 'after', width, '::after', observed,
          'PASS 3 slots, directed totals, 66 ranges and midpoints, Zan pair 20', flush=True)
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine == 'webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        for root, before in ((args.baseline, True), (args.root, False)):
            if root is None:
                continue
            expected = reference(root)
            for width, height in ((320, 568), (390, 844), (430, 932)):
                exercise(browser, root.resolve(), width, height, before, expected)
        browser.close()
