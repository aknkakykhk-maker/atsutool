"""相性データの版の検査。切り替え、戻した時の値、利用者が直したマスを確かめる。

python tests/aisho_data.py [--baseline 版を分ける前のサイト] [--engine webkit]

--baseline には V12r（5c8d3df）以前のチェックアウトを渡す。2026-12-27 の版に戻した画面が、
その頃の画面と同じ点・記号・文になる事を比べる。
"""
import argparse
import json
from pathlib import Path
import random
import shutil
import sys
import tempfile

from playwright.sync_api import sync_playwright

from compatibility import ROOT, URL, local_page, source_data, wait_for_update_check
from lineage_rank import Scores
from score_rules import RULES, SLOTS, Rules, digest

sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'tools'))
import aisho  # noqa: E402

NUMBERS = ['a3', 'a2', 'b3', 'b2', 'an0', 'an1', 'an2', 'bn0', 'bn1', 'bn2', 'x1', 'x2', 'xt']


def files(tmp):
    """どの版も、元の値どおりにそろって入り、行って戻ると1字も変わらない。"""
    now = aisho.active()
    assert set(aisho.versions()) == set(RULES), '版のファイルと、検査の決まりの数が違う'
    before = {name: (ROOT / name).read_bytes() for name in ('index.html', 'guide.html')}
    roots = {}
    for version in aisho.versions():
        data, rule = aisho.load(version), RULES[version]
        table = {'m': data['血統'], 't': [list(row.values()) for row in data['相性値_子から親'].values()]}
        assert digest(table) == rule['table'], version
        assert digest(data['ノーブル☆の合計ごとの加点_0から36'][1:]) == rule['noble'], version
        assert list(data['共通秘伝'].values()) == [rule['three'], rule['two']], version
        for name, kind in (('片親', 'j1'), ('両親', 'j2'), ('親①×親②', 'jp')):
            assert list(data['境目_以上'][name].values()) == rule[kind], (version, name)
        roots[version] = tmp / version
        shutil.copytree(ROOT, roots[version], ignore=shutil.ignore_patterns('.git', 'guide', 'docs', 'ocr', 'tests'))
        aisho.use(version, roots[version])
        assert aisho.active(roots[version]) == version == Rules.of(roots[version]).version
        html, guide = ((roots[version] / name).read_text() for name in ('index.html', 'guide.html'))
        # 切り替えが区切り外のコードや説明を変更しないことを確認する。
        for name, text in (('index.html', html), ('guide.html', guide)):
            assert aisho.split(text)[::2] == aisho.split(before[name].decode())[::2], name
        aisho.use(now, roots[version])
        assert all((roots[version] / name).read_bytes() == raw for name, raw in before.items()), version
        aisho.use(version, roots[version])
    # 片方だけ、または一部だけ別の版になっていたら止める。
    mixed = tmp / 'mixed'
    shutil.copytree(roots[now], mixed)
    other = next(v for v in aisho.versions() if v != now)
    shutil.copy(roots[other] / 'guide.html', mixed)
    for change in (None, ('"three":', '"three":1')):
        if change:
            shutil.copy(roots[now] / 'guide.html', mixed)
            text = (mixed / 'index.html').read_text()
            (mixed / 'index.html').write_text(text.replace(*change))
        try:
            aisho.active(mixed)
        except AssertionError:
            continue
        raise SystemExit('版が混ざったサイトを見つけられない')
    print('PASS', len(roots), 'versions, round trip, mixed site rejected. using', now, flush=True)
    return roots


def visit(page, url):
    # WebKit は更新確認の途中で画面を開き直すと、通信の中断をページエラーとして報告する。
    # 次へ進む前に実際の応答まで確認する。ほかのページエラーも引き続きすべて検査する。
    if page.context.browser.browser_type.name == 'webkit':
        page.bring_to_front()
        with page.expect_response('**/version.json?check=*', timeout=10000) as reply:
            page.goto(url)
            wait_for_update_check(page)
        assert reply.value.ok and reply.value.json()['version']
    else:
        page.goto(url)


def read(page, prefs):
    """保存した選択を開いて、点・記号・内訳・説明の文を読む。"""
    page.evaluate('v=>localStorage.lmf_aisho_v1=JSON.stringify(v)', prefs)
    visit(page, URL + '?at=' + str(random.random()) + '#plan')
    page.locator('#res .affGraph').wait_for(state='attached')
    return page.evaluate("""()=>{
      testAffinity.S.od.calc=testAffinity.S.od.judge=true;testAffinity.render();
      const text=q=>[...document.querySelectorAll(q)].map(e=>e.textContent.replace(/\\s+/g,' ').trim());
      return {gauge:document.querySelector('#res .affGraph').getAttribute('aria-label'),
        stage:[...document.querySelectorAll('#res .rankStage')].map(e=>e.title),
        res:text('#res'),calc:text('#rcalc'),judge:text('#rjudge')}
    }""")


def family(rng, names):
    main = dict(zip(('c', *SLOTS), (rng.choice(names) for _ in range(7))))
    prefs = dict(v3=1, gsame1=1, view='plan', step=3, lastC=main['c'], lk={k: True for k in SLOTS},
                 countMode={'a': 'input', 'b': 'input'}, subMode=rng.choice(['レア等', 'same']), **main)
    prefs.update({k: rng.randrange(7) for k in NUMBERS[:10]}, x1=rng.choice([0, 3.46]), x2=0, xt=rng.choice([0, -3.5]))
    return prefs


def screens(browser, roots, baseline):
    """どの版も画面の点が別計算と同じ。古い版は、分ける前の画面とも同じ。"""
    for version, root in roots.items():
        rules, rng = Rules.of(root), random.Random(20261231)
        data = source_data((root / 'index.html').read_text())
        page, errors = local_page(browser, root, instrument=True)
        visit(page, URL + '#plan')
        cells = page.evaluate('testAffinity.M.map(a=>testAffinity.M.map(b=>testAffinity.w0(a,b)))')
        assert cells == rules.table, version
        old = None
        if baseline and version == '2026-12-27':
            old, old_errors = local_page(browser, baseline, instrument=True)
            visit(old, URL + '#plan')
            assert cells == old.evaluate('testAffinity.M.map(a=>testAffinity.M.map(b=>testAffinity.w0(a,b)))')
        for _ in range(12):
            prefs = family(rng, rules.names)
            got = read(page, prefs)
            # サブ・補正も含め全12組を元の入力だけで別計算。表示は小数1桁、判定は丸める前。
            total = Scores(data, prefs).family(prefs)[3]
            gain = rules.gain(prefs['a3'] + prefs['b3'], prefs['a2'] + prefs['b2'],
                              sum(prefs[k] for k in NUMBERS[4:10]))
            if prefs['subMode'] == 'レア等' and not prefs['x1'] and not prefs['xt']:
                assert total - gain == rules.total(prefs['c'], [prefs[k] for k in SLOTS])
            def shown(value):
                mark = rules.mark('j2', value).replace('王冠', '👑')
                return f'{round(value, 1):g}{mark}'
            expected = f'元の相性 {shown(total - gain)}、共通秘伝とノーブルで ＋{gain:g}、今の相性 {shown(total)}'
            assert got['gauge'] == expected, (version, prefs, got['gauge'], expected)
            if old:
                assert got == read(old, prefs), prefs
        texts = {}
        for name, target in ((version, page), ('old', old)):
            if not target:
                continue
            target.locator('#nav [data-tab=ref]').tap()
            for tab in ('all', 'conv', 'how'):
                target.locator(f'#hd [data-rt={tab}]').tap()
                texts[name, tab] = target.locator(f'[data-rs={tab}]').inner_text()
        assert all(f'{v:g}〜' in texts[version, 'how'] for v in rules.marks['j1'] + rules.marks['j2'])
        if old:
            assert all(texts[version, tab] == texts['old', tab] for tab in ('all', 'conv', 'how'))
            assert not old_errors, old_errors
            old.close()
        assert not errors, errors
        page.close()
        print('PASS', version, '1156 cells, 12 families', '= the site before versions' if old else '', flush=True)


def edited(browser, roots):
    """✎で直したマスと手持ちは、版を替えても残る。「戻す」で、その版の値になる。"""
    versions = list(roots)
    context = browser.new_context(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, locale='ja-JP')
    page, errors, current = context.new_page(), [], {}
    page.on('pageerror', lambda e: errors.append(str(e)))

    def serve(route):
        path = current['root'] / route.request.url.split('localhost/')[1].split('?')[0].split('#')[0]
        return route.fulfill(path=path) if path.is_file() else route.fulfill(status=404, body='')

    page.route('**/*', serve)
    cell, kept = 'デュラハン>キジン', 41.5
    prefs = dict(v3=1, gsame1=1, view='plan', step=2, c='デュラハン', lastC='デュラハン', p1='キジン', g1='ガリ',
                 lk={'p1': True}, ed='p1', ov={cell: kept, 'ザン>ピクシー': 30})
    held = [dict(id='u1', n='さくら', pw='12345', sp=['ハム', 'ライガー', 'ドラゴン'],
                 m=[dict(n=n, nb=1, t=['ウィナーズ杯']) for n in ('さくら', '花', '月')])]
    for i, version in enumerate([versions[0], versions[-1], versions[0]]):
        current['root'] = roots[version]
        visit(page, URL + f'?turn={i}#plan')
        if not i:
            page.evaluate("([a,b])=>{localStorage.clear();localStorage.lmf_aisho_v1=JSON.stringify(a);localStorage.lmf_hiden_v1=JSON.stringify(b)}",
                          [prefs, held])
            visit(page, URL + '?seeded=1#plan')
        page.locator('#nav [data-tab=ref]').tap()
        page.locator('#hd [data-rt=all]').tap()
        shown = page.locator('#mx td[data-pa="デュラハン"][data-pb="キジン"]')
        assert shown.inner_text() == f'{kept:g}' and 'ov' in shown.get_attribute('class').split()
        saved = page.evaluate('[JSON.parse(localStorage.lmf_aisho_v1).ov,JSON.parse(localStorage.lmf_hiden_v1)]')
        assert saved == [prefs['ov'], held], (version, saved)
        assert page.evaluate('Object.keys(localStorage).filter(k=>/aisho/.test(k))') == ['lmf_aisho_v1']
    context.close()
    # 今の版で「戻す」を押す。
    now = aisho.active()
    page, more = local_page(browser, roots[now], instrument=True)
    visit(page, URL + '#plan')
    page.evaluate("v=>{const {S,render}=testAffinity;Object.assign(S,v);S.view='plan';S.step=2;S.ed='p1';render()}", prefs)
    page.evaluate("k=>document.querySelector(`#edp [data-ovr=\"${k}\"]`).click()", cell)
    after = page.evaluate("JSON.parse(localStorage.lmf_aisho_v1).ov")
    assert after == {'ザン>ピクシー': 30}, after
    assert page.evaluate("testAffinity.w('デュラハン','キジン')") == Rules.of(roots[now]).w('デュラハン', 'キジン')
    assert not errors and not more, (errors, more)
    print('PASS edited cells and sets survive', ' → '.join([versions[0], versions[-1], versions[0]]), 'and reset to', now, flush=True)
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder, sync_playwright() as pw:
        made = files(Path(folder).resolve())
        browser = (pw.webkit.launch() if args.engine == 'webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        screens(browser, made, args.baseline and args.baseline.resolve())
        edited(browser, made)
        browser.close()
