"""点数が写るガイドの画像を、本体に入っている相性データで撮り直す。

python tests/score_images.py --out 空のフォルダー [--apply]

--apply を付けると guide/ の画像を置き換える。使うのは検査と同じ架空のデータだけ。
撮る操作は既存の検査をそのまま動かすので、画面が正しい事も一緒に確かめられる。
"""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image
from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page

# 検査, 引数, 画面の倍率, {撮れた画像: ガイドの画像}
JOBS = [
    ('compatibility_images.py', ['--guide', '{out}'], 2, {name: 'v7/' + name for name in (
        'guide-plan-candidate', 'guide-plan-search', 'guide-plan-compare', 'guide-plan-bonus',
        'guide-reverse-pick', 'guide-reverse-rank')}),
    ('rank_bonus.py', ['--width', '390', '--out', '{out}'], 2, {
        '390-adjust': 'v7/guide-compare-adjust', '390-reverse': 'v7/guide-compare-reverse',
        '390-rank': 'v8/compare-rank', '390-rank-a': 'v8/compare-rank-a', '390-rank-ab': 'v8/compare-rank-ab'}),
    ('effects.py', ['--out', '{out}'], 2, {
        'effect-detail': 'v7/guide-effect-detail', 'effect-result': 'v7/guide-effect-result'}),
    ('combo_list.py', ['--width', '390', '--engine', 'chromium', '--out', '{out}'], 2, {
        'chromium-390-list': 'v12/combo-family'}),
    ('held_pairs.py', ['--width', '390', '--out', '{out}'], 2, {'chromium-390-candidates': 'v12/combo-fixed'}),
    ('held_home.py', ['--width', '390', '--out', '{out}'], 2, {
        'chromium-390-child-limited': 'v12/pair-list', 'chromium-390-reverse': 'v12/pair-result'}),
    ('lineage_return.py', ['--out', '{out}'], 2, {
        'chromium-kept': 'v12/kin-kept', 'chromium-result': 'v12/kin-result'}),
    ('lineage_lock.py', ['--out', '{out}'], 2, {'chromium-after': 'v12/kin-pins'}),
    ('lineage_icons.py', ['--out', '{out}'], 2, {'chromium-icons': 'v12/tree-icons'}),
    ('lineage_swipe.py', ['--out', '{out}'], 2, {'chromium-390-second': 'v12/tree-right'}),
    ('review_corrections.py', ['--width', '390', '--engine', 'chromium', '--out', '{out}'], 2, {
        'chromium-390-' + name: 'v12/' + name for name in (
            'changed', 'individual', 'info', 'member', 'overview', 'shared')}),
]
# 画面の倍率だけを変えて、検査をそのまま動かす。
RUN = '''
import runpy,sys
from playwright.sync_api import Browser
def scaled(make):
    return lambda self,**options: make(self,**{**options,'device_scale_factor':%d})
Browser.new_page,Browser.new_context=scaled(Browser.new_page),scaled(Browser.new_context)
script=sys.argv[1];sys.argv=sys.argv[1:];sys.path.insert(0,'tests');runpy.run_path(script,run_name='__main__')
'''


def table(pw, out):
    """早引き表の「全表」「3体の相性」「判定と★」。"""
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    page, errors = local_page(browser, ROOT, 390, 844, scale=2)
    loc = page.locator

    def shot(name):
        page.evaluate('document.fonts.ready')
        page.wait_for_timeout(300)
        assert not errors, errors
        page.screenshot(path=out / f'{name}.png', animations='disabled')

    page.goto(URL + '#ref')
    loc('#hd [data-rt=all]').tap()
    shot('table')
    loc('#mx td[data-pa="ドラゴン"][data-pb="ケンタウロス"]').tap()
    shot('pair')
    loc('#actb [data-qopen]').first.tap()
    expect(loc('#sh_quick')).to_be_visible()
    shot('q-pick')
    loc('#qGrid [data-qname="ピクシー"]').tap()
    shot('q-swap')
    loc('#sh_quick .shx').tap()
    loc('#hd [data-rt=conv]').tap()
    shot('rank-threshold')
    browser.close()
    return {name: 'v8/' + name for name in ('table', 'pair', 'q-pick', 'q-swap', 'rank-threshold')}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--only', help='この字を含む検査だけ')
    args = parser.parse_args()
    root, failed = args.out.resolve(), []
    made = {}
    for script, options, scale, images in JOBS:
        if args.only and args.only not in script:
            continue
        out = root / script.removesuffix('.py')
        out.mkdir(parents=True, exist_ok=True)
        done = subprocess.run([sys.executable, '-c', RUN % scale, 'tests/' + script,
                               *(o.format(out=out) for o in options)], cwd=ROOT, capture_output=True, text=True)
        if done.returncode:
            failed.append(script)
            print('NG', script, (done.stdout + done.stderr)[-1500:], flush=True)
        made.update({out / f'{source}.png': target for source, target in images.items()})
    if not args.only or args.only in 'table':
        (root / 'table').mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            made.update({root / 'table' / f'{s}.png': t for s, t in table(pw, root / 'table').items()})
    for source, target in made.items():
        if not source.is_file():
            failed.append(target)
            print('ない', source, flush=True)
            continue
        old = ROOT / 'guide' / f'{target}.webp'
        art = Image.open(source).convert('RGB')
        print(target, art.size, 'was', Image.open(old).size, flush=True)
        new = root / 'guide' / f'{target}.webp'
        new.parent.mkdir(parents=True, exist_ok=True)
        art.save(new, 'WEBP', quality=88, method=6)
        if args.apply:
            shutil.copy(new, old)
    raise SystemExit(f'撮れなかった物: {failed}' if failed else 0)
