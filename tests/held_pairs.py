"""Isolated held-pair calculator and locked-slot candidate list on mobile."""
import argparse
from collections import Counter
from itertools import permutations
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from compatibility import source_data
from inventory_rank import RARE, sets
from lineage_rank import Scores
from mobile import ROOT, WIDTHS, serve


def ranked(data, children, sub=RARE):
    """Best (score, child) of the complete sets, from their species, tournaments and ★ alone."""
    usable = [u for u in sets() if all(name in data[0] for name in u['sp'])]
    rows = []
    for pair in permutations(usable, 2):
        cfg, family = dict(sub={'c': sub}), {}
        for side, u, slots in zip('ab', pair, (('p1', 'g1', 'g2'), ('p2', 'g3', 'g4'))):
            held = list(Counter(title for member in u['m'] for title in member['t']).values())
            cfg.update({side+'3': held.count(3), side+'2': held.count(2)},
                       **{f'{side}n{i}': member['nb'] for i, member in enumerate(u['m'])})
            cfg['sub'].update(zip(slots, u.get('sub', [RARE]*3)))
            family.update(zip(slots, u['sp']))
        scores = Scores(data, cfg)
        rows += [(scores.family(dict(family, c=c))[3], c) for c in children]
    return max(rows, key=lambda row: row[0])


def check(browser, url, width, out):
    tag = f'{browser.browser_type.name}-{width}'
    p = browser.new_page(viewport={'width':width,'height':WIDTHS[width]}, is_mobile=True,
                         has_touch=True, locale='ja-JP', reduced_motion='reduce')
    p.set_default_timeout(12000)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    loc = p.locator

    def tap(sel):
        loc(sel).first.tap()

    def capture(label):
        if out:
            p.screenshot(path=out/f'{tag}-{label}.png')
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        assert loc('#heldPairs[open],#heldPairs[open] :is(#pairList,#pairDetail):not([hidden]),#comboDialog[open],#comboDialog[open] #comboRows').evaluate_all(
            'els=>els.every(e=>e.scrollWidth<=e.clientWidth+1)'), (tag,label)

    def snapshot():
        return p.evaluate('[localStorage.lmf_aisho_v1,localStorage.lmf_hiden_v1]')

    def state():
        return p.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')

    data = source_data((ROOT/'index.html').read_text())
    p.goto(url+'#list')
    p.evaluate('rows=>localStorage.lmf_hiden_v1=JSON.stringify(rows)', sets())
    p.reload()
    tap('#pairDoor')
    before = snapshot()
    rows = loc('[data-held-row]')
    expect(rows).to_have_count(0)
    loc('#pairChild').tap()
    loc('#speciesGrid [data-kind="ドラゴン"]').tap()
    expect(rows).to_have_count(10)
    expect(rows.first).to_have_attribute('data-score',f"{ranked(data, ['ドラゴン'])[0]:g}")
    capture('pairs')
    loc('#pairLimit').select_option('1')
    expect(rows).to_have_count(1)
    expect(rows.first).to_have_attribute('data-score',f"{ranked(data, ['ドラゴン'])[0]:g}")
    loc('#pairLimit').select_option('5')
    expect(rows).to_have_count(5)
    loc('#pairChild').tap()
    loc('#speciesGrid [data-kind="ザン"]').tap()
    loc('#pairSub').tap()
    loc('#speciesGrid [data-kind="ピクシー"]').tap()
    expect(rows.first).to_have_attribute('data-score',f"{ranked(data, ['ザン'], 'ピクシー')[0]:g}")
    loc('#pairSub').tap()
    loc('#speciesGrid [data-kind="レア等"]').tap()
    tap('[data-pairs-mode=reverse]')
    loc('#pairLimit').select_option('20')
    expect(rows).to_have_count(10)
    score, child = ranked(data, data[0])
    expect(rows.first).to_have_attribute('data-child',child)
    expect(rows.first).to_have_attribute('data-score',f'{score:g}')
    pairs = rows.evaluate_all('rs=>rs.map(r=>[r.dataset.left,r.dataset.right,r.dataset.score])')
    assert len({tuple(sorted((a,b))) for a,b,v in pairs if a!=b}) == 10
    assert [float(v) for _,_,v in pairs] == sorted((float(v) for _,_,v in pairs),reverse=True)
    capture('reverse')
    rows.first.tap()
    expect(loc('#pairDetail .agNowBadge strong')).to_have_text(f'{score:g}')
    kids = loc('[data-pair-child]')
    expect(kids).to_have_count(34)
    capture('pair-detail')
    kids.nth(2).tap()
    expect(loc('#pairDetail .agNowBadge strong')).to_have_text(kids.nth(2).locator('b').inner_text())
    tap('[data-pairs-back]')
    expect(rows.first).to_be_visible()
    tap('[data-pairs-reset]')
    expect(loc('#pairLimit')).to_have_value('10')
    expect(loc('#pairSub')).to_have_attribute('value','レア等')
    tap('[data-pairs-mode=child]')
    expect(loc('#pairChild')).to_have_attribute('value','')
    tap('[data-pairs-close]')
    assert before == snapshot()

    loc('#hq').fill('水の音')
    tap('[data-list-reset]')
    expect(loc('#hq')).to_have_value('')
    capture('list')
    tap('#nav [data-tab=plan]')
    tap('#lc [data-c=ピクシー]')
    tap('#plan [data-act=g4]')
    if loc('[data-same]').get_attribute('aria-pressed')!='true':
        tap('[data-same]')
    tap('[data-gk=g4][data-g=ハム]')
    tap('[data-link-gp]')
    tap('[data-same]')
    linked = state()
    assert linked['g2']==linked['g4']=='ハム' and all(linked['lk'][k] for k in ('g2','g4'))
    tap('[data-gk=g4][data-g=ネンドロ]')
    assert state()['g2']==state()['g4']=='ネンドロ'
    tap('[data-link-gp]')
    tap('[data-gk=g4][data-g=ハム]')
    assert state()['g2']=='ネンドロ' and state()['g4']=='ハム'
    tap('[data-unlock]')
    tap('#plan [data-act=g4]')
    tap('[data-gk=g4][data-g=ハム]')
    capture('fixed')
    old = state()
    tap('#actb [data-opt]')
    candidates = loc('[data-combo-pick]')
    expect(candidates).to_have_count(10)
    assert all('祖母 ハム' in s for s in candidates.locator('.comboSide:nth-child(3)').all_inner_texts())
    capture('candidates')
    loc('#comboCount').select_option('5')
    loc('#comboSort').select_option('left')
    tap('[data-combo-reset]')
    expect(candidates).to_have_count(10)
    expect(loc('#comboSort')).to_have_value('total')
    candidates.nth(2).tap()
    assert state()['g4']=='ハム'
    tap('[data-result-back]')
    expect(candidates).to_have_count(10)
    candidates.first.tap()
    tap('#affResultUndo button')
    assert state()['lk']==old['lk'] and state()['g4']=='ハム'
    tap('#nav [data-tab=ref]')
    tap('[data-kin-slot=g1][data-kin-name=ガリ]')
    expect(loc('[data-ref-reset]')).to_be_visible()
    assert state()['kin']['g1']=='ガリ'
    capture('reference')
    tap('[data-ref-reset]')
    assert not state()['kin']['g1']
    tap('#toast [data-toast]')
    assert state()['kin']['g1']=='ガリ'
    for tab in ('mon','all','conv','how','family'):
        tap(f'#hd [data-rt={tab}]')
        if tab=='mon':
            tap('[data-rm=ネンドロ]')
            assert state()['rm']=='ネンドロ'
        if tab=='all':
            tap('#mxzoom')
        tap('[data-ref-reset]')
        assert state()['rt']==tab and not state()['kin']['g1'] and not state()['rm']
        expect(loc('#mxzoom')).to_have_attribute('aria-pressed','false')
    tap('#nav [data-tab=plan]')
    assert state()['lk']==old['lk'] and state()['g4']=='ハム'
    assert snapshot()[1]==before[1]
    assert not errors, errors
    print(tag, 'PASS pair and child rankings, score, independent storage, linked slots, candidates, undo')
    p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--width',type=int,choices=WIDTHS)
    parser.add_argument('--out',type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    server, url = (None,args.url) if args.url else serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ('chromium','webkit'):
                b = pw[engine].launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
                for w in ([args.width] if args.width else WIDTHS):
                    check(b,url,w,args.out)
                b.close()
    finally:
        if server:
            server.shutdown()
            server.server_close()
