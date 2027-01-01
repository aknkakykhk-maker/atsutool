"""点数が写るガイドの画像を、本体に入っている相性データで撮り直す。

python tests/score_images.py --out 空のフォルダー [--apply v14]

--apply の行き先には未使用の名前を指定する。公開済みの画像は残す。使うのは検査と同じ架空のデータだけ。
撮る操作は既存の検査をそのまま動かすので、画面が正しい事も一緒に確かめられる。
"""
import argparse
import json
import re
from pathlib import Path
import shutil
import subprocess
import sys

from PIL import Image
from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page

sys.path.insert(0, str(ROOT / 'tools'))
import aisho
from replace_files import replace_files

# 検査, 引数, 画面の倍率, {撮れた画像: ガイドの画像}
JOBS = [
    ('compatibility_images.py', ['--guide', '{out}'], 2, {name: 'v7/' + name for name in (
        'guide-plan-candidate', 'guide-plan-search', 'guide-plan-compare', 'guide-plan-bonus',
        'guide-reverse-pick', 'guide-reverse-rank')}),
    ('rank_bonus.py', ['--width', '390', '--out', '{out}'], 2, {
        '390-rank': 'v8/compare-rank', '390-rank-a': 'v8/compare-rank-a', '390-rank-ab': 'v8/compare-rank-ab'}),
    ('effects.py', ['--out', '{out}'], 2, {
        'effect-detail': 'v7/guide-effect-detail', 'effect-result': 'v7/guide-effect-result'}),
    ('combo_list.py', ['--width', '390', '--engine', 'chromium', '--out', '{out}'], 2, {
        'chromium-390-list': 'v12/combo-family'}),
    ('tribe_list.py', ['--engine', 'webkit', '--width', '390', '--out', '{out}'], 2, {
        'webkit-390-list': 'v17/tribe', 'webkit-390-two': 'v17/tribe-pick'}),
    ('tribe_free.py', ['--engine', 'webkit', '--width', '390', '--out', '{out}'], 2, {
        'webkit-390-choose-3': 'v17/tribe-choose', 'webkit-390-list-3': 'v17/tribe-free'}),
    ('held_pairs.py', ['--width', '390', '--out', '{out}'], 2, {'chromium-390-candidates': 'v12/combo-fixed'}),
    ('held_home.py', ['--width', '390', '--out', '{out}'], 2, {
        'chromium-390-child': 'v12/pair-list', 'chromium-390-reverse': 'v12/pair-result'}),
    ('lineage_return.py', ['--out', '{out}'], 2, {
        'chromium-kept': 'v12/kin-kept', 'chromium-result': 'v12/kin-result'}),
    ('lineage_lock.py', ['--out', '{out}'], 2, {'chromium-after': 'v12/kin-pins'}),
    ('lineage_icons.py', ['--out', '{out}'], 2, {'chromium-icons': 'v12/tree-icons'}),
    ('lineage_swipe.py', ['--out', '{out}'], 2, {'chromium-390-second': 'v12/tree-right'}),
    ('review_corrections.py', ['--width', '390', '--engine', 'chromium', '--out', '{out}'], 2, {
        'chromium-390-' + name: 'v12/' + name for name in (
            'changed', 'individual', 'info', 'member', 'overview', 'shared')}),
    # 動画の操作を、今の画面でもう一度たどる。動画そのものは作り直さない。
    ('walkthrough.py', ['--out', '{out}'], 2, {
        'frames/power-reference': 'v12/power-reference',
        **{'frames/' + name: 'v9/' + name for name in (
        'child', 'door', 'groups', 'inventory', 'found', 'ranked', 'amount', 'fill', 'result', 'bonus',
        'resetBonus', 'resetPlan', 'kinChildPick', 'kinDragon', 'kinGari')}}),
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


def extra(pw, out):
    """検査では途中の形しか残らない画面。早引き表と、共通・ノーブルを変える窓。"""
    browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
    page, errors = local_page(browser, ROOT, 390, 844, scale=2)
    loc = page.locator

    def shot(name):
        page.evaluate('document.fonts.ready')
        page.wait_for_timeout(300)
        assert not errors, errors
        page.screenshot(path=out / f'{name}.png', animations='disabled')

    def start(name, **prefs):
        page.goto(URL + '#home')
        page.evaluate('v=>{localStorage.clear();localStorage.lmf_aisho_v1=JSON.stringify(v)}',
                      dict(v3=1, gsame1=1, countMode={'a': 'input', 'b': 'input'}, **prefs))
        page.goto(URL + f'?show={name}#' + prefs['view'])

    start('adjust', view='plan', step=2, c='ドラゴン', lastC='ドラゴン', a3=2, a2=1, an0=2, b3=1, b2=2, bn0=1)
    loc('#pick [data-aff-mode]').tap()
    loc('#l1 [data-n=ユグドラシル]').tap()
    loc('[data-ac-next]').first.tap()
    loc('#l1 [data-n=デュラハン]').tap()
    loc('#affCompareBody [data-ac-adjust]').first.tap()
    expect(loc('.acPreview')).to_have_count(2)
    shot('adjust')
    start('reverse', view='rev', rev=True, step=1, c='', p1='ハム', g1='ガリ', g2='ガリ',
          lk={'p1': True, 'g1': True, 'g2': True}, a3=1, bn1=1)
    loc('#ph .bonusDoor').tap()
    expect(loc('#exAffinityLive .agNowBadge')).to_be_visible()
    shot('reverse')
    start('table', view='ref')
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
    return {'adjust': 'v7/guide-compare-adjust', 'reverse': 'v7/guide-compare-reverse',
            **{name: 'v8/' + name for name in ('table', 'pair', 'q-pick', 'q-swap', 'rank-threshold')}}


def install(root, version, folder, targets):
    """全画像がそろってから新しい場所に置き、参照先とガイドを同時に切り替える。"""
    table = 'data/guide-images.json'
    images = json.loads((ROOT / table).read_text(encoding='utf-8'))
    mapping = {key: f'{folder}/{Path(key).name}' for key in sorted(targets)}
    if set(mapping) != set(images['2026-12-31']) or len(set(mapping.values())) != len(mapping):
        raise ValueError('撮影する画像の一覧を確認してください')
    assert version == aisho.active()
    images[version] = mapping
    head, _, tail = aisho.split((ROOT / 'guide.html').read_text(encoding='utf-8'))
    body = aisho.blocks(aisho.load(version), images=images)['guide.html']
    dest = ROOT / 'guide' / folder
    dest.mkdir(exist_ok=False)
    try:
        for source, target in mapping.items():
            shutil.copyfile(root / 'guide' / f'{source}.webp', ROOT / 'guide' / f'{target}.webp')
        replace_files(ROOT, {table: json.dumps(images, ensure_ascii=False, indent=2) + '\n',
                             'guide.html': head + aisho.START + body + aisho.END + tail})
    except BaseException:
        shutil.rmtree(dest)
        raise


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--apply', metavar='v14', help='guide/ の新しいフォルダー名')
    parser.add_argument('--only', help='この字を含む検査だけ')
    args = parser.parse_args()
    root, failed = args.out.resolve(), []
    if root.is_relative_to((ROOT / 'guide').resolve()) or (root.exists() and any(root.iterdir())):
        parser.error('上書きを防ぐため、guide/ の外の空のフォルダーを指定してください')
    if args.apply:
        if not re.fullmatch(r'v[1-9][0-9]*', args.apply) or (ROOT / 'guide' / args.apply).exists():
            parser.error('上書きを防ぐため、未使用のフォルダー名を指定してください')
        if args.only:
            parser.error('一部だけ撮るときは --apply を使えません')
        version = aisho.active()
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
    if not args.only or args.only == 'extra':
        out = root / 'extra'
        out.mkdir(parents=True, exist_ok=True)
        with sync_playwright() as pw:
            made.update({out / f'{source}.png': target for source, target in extra(pw, out).items()})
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
        art.save(new, 'WEBP', quality=80, method=6)
    if failed or not made:
        raise SystemExit(f'撮れなかった物: {failed or args.only}')
    if args.apply:
        install(root, version, args.apply, made.values())
