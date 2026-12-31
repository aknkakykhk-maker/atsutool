"""Offline UI checks for the lineage tab with existing inventory, filters and bonuses."""
import argparse
import math
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page, source_data
from inventory_rank import sets
from lineage_rank import CHILD, COLUMNS, EXAMPLES, FAMILY, SIZES, Scores, four, pick_face

PREFS = (*FAMILY, 'lk', 'unit', 'hd', 'countMode', 'sub', 'subMode', 'ov', 'diff', 'diff2',
         'own', 'ownOn', 'ownScope', 'ex', 'exs', 'mk1', 'mk2', 'gmin',
         'gm2', 'rev', 'x1', 'x2', 'xt', 'a3', 'a2', 'b3', 'b2',
         'an0', 'an1', 'an2', 'bn0', 'bn1', 'bn2')


def check(browser, root, width):
    data = source_data((root / 'index.html').read_text())
    page, errors = local_page(browser, root, width, SIZES[width])
    rows = sets()
    plain = Scores(data, {})
    loc = page.locator
    # Wait for the startup request before replacing a routed WebKit document.
    def visit(url=None):
        with page.expect_response('**/version.json?check=*',timeout=10000) as reply:
            if url:
                page.goto(url)
            else:
                page.reload()
        assert reply.value.ok and reply.value.json()['version']

    visit(URL + '#home')

    def tap(sel):
        loc(sel).tap()

    def saved():
        return page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')

    def start(label, **config):
        page.evaluate("""([prefs,rows])=>{
          localStorage.clear();
          localStorage.lmf_aisho_v1=JSON.stringify(prefs);
          localStorage.lmf_hiden_v1=JSON.stringify(rows)
        }""", [dict(v3=1, view='home', gsame1=1, **config), rows])
        visit(URL + '?' + label + '#home')
        tap('#nav [data-tab=ref]')
        expect(loc('#kinRank')).to_be_visible()
        assert not errors, errors

    def verify_storage(original=None):
        assert not errors, errors
        assert page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)') == rows
        if original:
            now = saved()
            changed = {k: (original.get(k), now.get(k)) for k in PREFS if original.get(k) != now.get(k)}
            assert not changed, changed

    def pick(slot, name):
        tap(f'[data-kin-slot="{slot}"][data-kin-name="{name}"]')

    def preview():
        assert loc('[data-kin-free]:visible').bounding_box()['height'] >= 44
        tap('[data-kin-free]:visible')

    def restore():
        visit()
        expect(loc('#kinRank')).to_be_visible()
        assert not errors, errors

    def check_current(names=None):
        family = {k: loc(f'[data-kin-slot={k}][aria-pressed=true]').get_attribute('data-kin-name')
                  for k in COLUMNS}
        family['c'] = loc(CHILD).get_attribute('value')
        # These buttons are updated when the detail panel is first opened.
        closed = not loc('[data-kin-sync]').is_visible()
        if closed:
            tap('[data-kin-detail]')
        for slot in ('g3', 'g4'):
            family[slot] = loc(f'[data-kin-alt={slot}]').get_attribute('value')
        if closed:
            tap('[data-kin-detail]')
        if names:
            # Several families can share the highest total. Any one of them is right.
            allowed = names if isinstance(names, list) else [names]
            assert any(all(family[k] == v for k, v in row.items()) for row in allowed), (family, names)
        cfg = saved()
        # Counts in localStorage may be JSON numbers or text, never trust derived totals.
        for k in ['a3', 'a2', 'b3', 'b2', 'x1', 'x2', 'xt', 'an0', 'an1', 'an2', 'bn0', 'bn1', 'bn2']:
            cfg[k] = float(cfg.get(k, 0))
            if k[1] == 'n':
                cfg[k] = int(cfg[k])
        scores = Scores(data, cfg)
        expected = scores.family(family)
        assert math.isclose(float(loc('#kinSum strong').inner_text()), expected[3], abs_tol=.05)
        for k in COLUMNS:
            selected = loc(f'[data-kin-slot={k}][aria-pressed=true]')
            actual = float(selected.get_attribute('data-kin-value'))
            assert actual == scores.column(family, k)[family[k]], (k, family, actual, expected)
        verify_storage()
        return family, expected[3]

    # Long, separate grandparents and an active filter share the same line.
    page.set_viewport_size({'width':320, 'height':436})
    start('short-filter', ex=['ガリ'], kin={
        'c':'ケンタウロス', 'g1':'ゴーレム', 'g2':'ゴーレム',
        'g3':'ケンタウロス', 'g4':'ユグドラシル', 'link':True, 'sync':False
    })
    for _ in range(2):
        expect(loc('#kinHint')).to_contain_text('祖父 ケンタウロス')
        expect(loc('#kinHint')).to_contain_text('祖母 ユグドラシル')
        expect(loc('#kinHint b>span>span')).to_have_count(2)
        assert page.evaluate("""()=>{
            const root=document.documentElement, q=s=>document.querySelector(s).getBoundingClientRect();
            return root.scrollHeight<=innerHeight+1 && root.scrollWidth<=innerWidth
                && q('#kinHint b').right<=q('[data-kin-free]').left
                && q('[data-kin-apply]').bottom<q('#nav').top
                && [...document.querySelectorAll('#kinHint b>span>span')].every(
                    label=>label.offsetHeight<22 && label.scrollWidth<=label.clientWidth+1);
        }""")
        preview()
    verify_storage()
    page.set_viewport_size({'width':width, 'height':SIZES[width]})
    print('PASS long names, filter toggle and apply fit at 320×436')

    # Parent-only ownership, grandparent-only exclusion and the reverse scope.
    for scope, other in [('parent', 'gp'), ('gp', 'parent')]:
        own = ['ピクシー', 'ハム', 'ザン']
        start(scope, c='ドラゴン', ownOn=True, own=own, ownScope=scope, ex=['ゴーレム'], exs=other)
        for k in COLUMNS:
            allowed = set(own) if k.startswith('p') == (scope == 'parent') else set(data[0]) - {'ゴーレム'}
            names = loc(f'[data-kin-slot={k}]').evaluate_all('rows=>rows.map(e=>e.dataset.kinName)')
            assert set(names) == allowed, (scope, k, names)
        check_current()
    start('old-selection', rm='不明')
    check_current({'c': data[0][0]})
    start('empty', c='ドラゴン', kin={'c':'ドラゴン'}, ex=data[0])
    before = saved()
    assert loc(CHILD).get_attribute('value') == 'ドラゴン'
    expect(loc('[data-kin-apply]')).to_be_disabled()
    expect(loc('[data-kin-detail]')).to_be_disabled()
    expect(loc('[data-kin-link]')).to_be_disabled()
    preview()
    expect(loc('[data-kin-apply]')).to_be_enabled()
    best = plain.optimum('ドラゴン')
    assert check_current(best[1])[1] == best[0]
    for k,n in [('g1','ゴーレム'),('p1','ナーガ'),('p2','アーク')]:
        pick(k,n)
    chosen, total = check_current({'g1': 'ゴーレム', 'p1': 'ナーガ', 'p2': 'アーク'})
    assert total == EXAMPLES[data.rules.version]['golem'][3]
    preview()
    expect(loc('#kinEmpty')).to_be_visible()
    preview()
    restore()
    verify_storage(before)
    assert check_current() == (chosen, total)
    tap('[data-kin-apply]')
    assert float(loc('#res .agNowBadge strong').inner_text()) == total
    assert set(saved()['ex']) == set(data[0]) - {'ゴーレム', 'ナーガ', 'アーク'}
    tap('#affResultUndo button')
    verify_storage(before)
    print('PASS old invalid child, ownership, exclusions, zero candidates and recovery')

    # Previewing all bloodlines cannot discard a manual choice hidden by filters,
    # or edit the existing plan. Apply lifts just the restrictions for these roles.
    start('scope', c='ドラゴン', p1='ピクシー', g1='ジョーカー',
          lk={'p1': True, 'g1': True}, ownOn=True, own=['ピクシー', 'ハム'], ownScope='parent',
          ex=['ゴーレム', 'ガリ', 'キジン'], exs='gp',
          kin=dict(c='ドラゴン', g1='ガリ', p1='ユグドラシル', p2='キジン', link=True, sync=True))
    before = saved()
    expect(loc('#king1 button').first).to_have_attribute('data-kin-name','ジョーカー')
    limited = plain.optimum('ドラゴン', [g for g in data[0] if g not in before['ex']], before['own'])
    filtered = check_current(limited[1])
    assert filtered[1] == limited[0]
    assert filtered[0]['p1'] in before['own'] and filtered[0]['p2'] in before['own']
    preview()
    all_rows = check_current({'g1': 'ガリ', 'p1': 'ユグドラシル', 'p2': 'キジン'})
    assert all_rows[1] == plain.family(dict(c='ドラゴン', p1='ユグドラシル', p2='キジン', **four('ガリ')))[3]
    for expected in [filtered, all_rows]:
        preview()
        restore()
        assert check_current() == expected
        verify_storage(before)
    tap('[data-kin-apply]')
    assert not saved()['ownOn'] and saved()['own'] == before['own']
    # キジン is a parent here, so its grandparent-only exclusion must remain.
    assert set(saved()['ex']) == {'ゴーレム', 'キジン'}
    assert saved()['gm2'] == 'auto'
    tap('#affResultUndo button')
    verify_storage(before)
    assert check_current() == all_rows
    print('PASS scope-specific filter release, hidden selections, existing locks, reload and undo')

    # A saved reverse search may have acquired a stricter filter after pinning
    # its parents. Entering the reference tab must not optimize/unlock that plan.
    old = dict(c='', rev=True, lastC='ドラゴン', step=1, p1='ナーガ', g1='ゴーレム',
               p2='アーク', g3='モノリス', lk={'p1': True, 'p2': True, 'g1': True, 'g3': True},
               ex=['ナーガ', 'ゴーレム', 'キジン'], exs='all', mk1='◎', mk2='☆', gmin='35')
    start('older-pins', kin={'c':'ドラゴン'}, **old)
    verify_storage()
    before = saved()
    assert all(before[k] == v for k, v in old.items()), (old, before)
    check_current({'c': 'ドラゴン'})
    tap('[data-kin-detail]')
    tap('#kinMore [data-sheet=ex]')
    tap('#sh_ex .shx')
    tap('[data-kin-detail]')
    verify_storage(before)
    preview()
    pick('g1', 'ゴーレム')
    pick('p1', 'ナーガ')
    pick('p2', 'アーク')
    verify_storage(before)
    _, total = check_current()
    tap('[data-kin-apply]')
    assert saved()['ex'] == ['キジン']
    assert float(loc('#res .agNowBadge strong').inner_text()) == total
    tap('#affResultUndo button')
    restore()
    verify_storage(before)
    print('PASS earlier out-of-scope pins unaffected by previews, settings, apply/undo and reload')

    # The detailed bonus dialog previews the quick reference, not the current plan.
    start('bonus', c='ザン', kin={'c':'ザン'})
    pick_face(page, CHILD, 'ドラゴン')
    pick('g1', 'ガリ')
    tap('[data-kin-detail]')
    tap('#kinMore [data-sheet=ex]')
    base, pairs = plain.pairs('ドラゴン', **four('ガリ'))
    for css, counts in [('[data-st=a3][data-d="1"]', (1, 0, 0)), ('[data-st=an1][data-d="1"]', (1, 0, 1)),
                        ('[data-st=bn1][data-d="1"]', (1, 0, 2)), ('[data-st=b2][data-d="1"]', (1, 1, 2))]:
        expected = base + data.rules.gain(*counts)
        tap('#sh_ex ' + css)
        assert float(loc('#exAffinityLive .agNowBadge strong').inner_text()) == expected
        assert float(loc('#kinSum strong').inner_text()) == expected
    tap('#sh_ex .shx')
    assert saved()['c'] == 'ザン'
    check_current([dict(c='ドラゴン', p1=a, p2=b, **four('ガリ')) for a, b in pairs])
    tap('[data-kin-reset]')
    assert loc('[data-kin-link]').get_attribute('aria-pressed') == 'true'
    assert loc('[data-kin-sync]').get_attribute('aria-pressed') == 'true'
    expect(loc('#kinMini [data-fixed=true]')).to_have_count(0)
    # The parents are free again, while the counts set above stay.
    assert check_current(best[1])[1] == best[0] + data.rules.gain(1, 1, 2)
    for k,n in [('g1','ゴーレム'),('p1','ナーガ'),('p2','アーク')]:
        pick(k,n)
    check_current({'c': 'ドラゴン', 'g1': 'ゴーレム', 'g2': 'ゴーレム', 'p1': 'ナーガ', 'p2': 'アーク'})
    print('PASS bonus sheet, per-side stars, reset, existing child unchanged')

    # Start from a real two-set plan assembled via the inventory picker.
    start('linked', kin={'c':'ドラゴン'}, c='ドラゴン', step=2, diff2=True)
    tap('#nav [data-tab=plan]')
    for side, number in [('a', '1'), ('b', '7')]:
        if side == 'b':
            tap('#plan [data-act=p2]')
        tap(f'#ph [data-hpick={side}]')
        tap(f'[data-inv-ref="{number}"] [data-hput]')
    original = saved()
    assert original['unit'] == {'a': '1', 'b': '7'}
    tap('#nav [data-tab=ref]')
    tap('[data-kin-detail]')
    tap('#kinMore [data-copy-plan]')
    tap('[data-kin-detail]')
    # Reusing the first set unchanged keeps its link; replacing only the second
    # detaches that side's label while retaining the effective counts and subs.
    pick('g1', 'ピクシー')
    pick('g2', 'ゲル')
    pick('p1', 'ライガー')
    _, total = check_current()
    tap('[data-kin-apply]')
    now = saved()
    assert now['unit'] == {'a': '1', 'b': ''}, now['unit']
    assert now['sub'] == original['sub'] and now['hd'] == original['hd']
    assert float(loc('#res .agNowBadge strong').inner_text()) == total
    tap('#affResultUndo button')
    verify_storage(original)
    tap('[data-kin-detail]')
    tap('[data-kin-reset]')
    pick_face(page, CHILD, 'ゴーレム')
    pick('g1', 'モノリス')
    pick('g2', 'ガリ')
    assert loc('[data-kin-link]').get_attribute('aria-pressed') == 'false'
    pick('p1', 'キジン')
    pick('p2', 'デュラハン')
    names, total = check_current(dict(g1='モノリス', g2='ガリ', g3='モノリス', g4='ガリ'))
    verify_storage(original)
    for tab in ('mon', 'all', 'conv', 'how'):
        tap(f'[data-rt={tab}]')
        tap('[data-rt=family]')
        assert check_current() == (names, total)
    verify_storage(original)
    restore()
    assert check_current() == (names, total)
    verify_storage(original)

    # Adoption is repeatable, and an undo must restore both linked sets and their data.
    for _ in range(2):
        tap('[data-kin-apply]')
        assert float(loc('#res .agNowBadge strong').inner_text()) == total
        assert {k: saved()[k] for k in FAMILY} == names
        assert saved()['unit'] == {'a': '', 'b': ''}
        verify_storage()
        tap('#affResultUndo button')
        expect(loc('#kinRank')).to_be_visible()
        verify_storage(original)
        assert check_current() == (names, total)
    tap('[data-kin-apply]')
    tap('#res [data-hpick=a]')
    if loc('[data-inv-unlink]').is_visible():
        tap('[data-inv-unlink]')
    tap('[data-inv-ref="2"] [data-hput]')
    assert saved()['unit']['a'] == '2'
    assert saved()['p1'] == 'ハム'
    verify_storage()
    print('PASS linked inventory, tab returns, reload, repeated apply and undo, replacing parent from inventory')
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--width', type=int, default=390, choices=SIZES)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine == 'webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        check(browser, args.root.resolve(), args.width)
        browser.close()
