"""Offline touch checks for the rank list, linked grandparents and editable comparison."""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from compatibility import ROOT, URL, local_page, source_data
from score_rules import Rules


def exercise(browser, root, width, height, output):
    page, errors = local_page(browser, root, width, height)
    rules = Rules.of(root)
    best = rules.best('ドラゴン')[0][0]
    first, second = (rules.best('ドラゴン', parent)[0][0] for parent in ('ユグドラシル', 'デュラハン'))
    three, boost = rules.three, rules.gain(9, 6, 6)
    parents, children = rules.ranked('ドラゴン'), rules.ranked('ドラゴン', parent=True)
    loc = page.locator

    def tap(css):
        loc(css).first.tap()

    def start(fragment='home'):
        page.goto(URL + '?view=' + fragment + '#' + fragment)
        page.evaluate('localStorage.clear()')
        page.goto(URL + '?test=' + fragment + '#' + fragment)

    def state():
        return page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')

    def check(name):
        assert not errors, (name, errors)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), (width, name)
        clipped = page.evaluate("""()=>{
         const selectors=['.rankTools','.refDock','#actb .wrap','#rmon .rr','#affCompareBody',
          '.acCompare','.acIntro','.acNumbers','.acKey','.acPreviews','.affQuick','#exAffinityLive',
          '.agPart','.agNowBadge','.agNumbers','.aqCommon','.aqStars','#exRunning','#sh_ex .shf'];
         return [...document.querySelectorAll(selectors.join(','))]
           .filter(e=>e.getClientRects().length && e.scrollWidth>e.clientWidth+2)
           .map(e=>[e.className,e.id,e.scrollWidth,e.clientWidth]);
        }""")
        assert not clipped, (width, name, clipped)
        if output:
            page.screenshot(path=output/f'{width}-{name}.png', animations='disabled')

    def totals():
        return loc('#affCompareBody .acTotal b').all_text_contents()

    def adjust(options):
        tap('#affCompareBody [data-ac-adjust]')
        tap('#affCompareBody .aqAll summary')
        for name, value in options.items():
            loc(f'#affCompareBody [data-affnum="{name}"]').select_option(str(value))
        assert not errors, errors

    def preview():
        return loc('#exAffinityLive .agNowBadge strong').inner_text()

    start('plan')
    tap('#lc [data-c=ドラゴン]')
    tap('#ph .bonusDoor')
    assert preview() == f'{best:g}'
    assert loc('#exRunning b').inner_text() == f'{best:g} → {best:g}'
    check('preview')
    tap('#sh_ex .shx')
    tap('#pick [data-aff-mode]')
    tap('#l1 [data-n=ユグドラシル]')
    tap('[data-ac-next]')
    # Adjusting in the original form retains the first choice.
    tap('#ph .bonusDoor')
    tap('#sh_ex [data-st=a3][data-d="1"]')
    assert loc('#exRunning b').inner_text() == f'{first:g} → {first + three:g}'
    tap('#sh_ex .shx')
    tap('#l1 [data-n=デュラハン]')
    assert totals() == [f'{first + three:g}', f'{second + three:g}']
    check('compare')
    before = state()['lk']
    adjust({'a3': 5, 'a2': 4, 'b3': 4, 'b2': 2, 'an0': 3, 'an1': 2, 'bn0': 1})
    assert state()['lk'] == before
    assert loc('.acPreviews .agPart b').all_text_contents() == [f'＋{x:g}' for x in (rules.gain(three=9), rules.gain(two=6), rules.gain(stars=6))]
    assert loc('.acPreview').count() == 2
    for row, expected in zip(loc('.acPreview').all(), [(f'{x:g}', f'{x + boost:g}') for x in (first, second)]):
        labels = row.locator('.acNumbers b').all_text_contents()
        assert len(labels) == len(expected) and all(x.startswith(y) for x, y in zip(labels, expected)), (labels, expected)
    check('adjust')
    tap('#acDone')
    assert totals() == [f'{first + boost:g}', f'{second + boost:g}']
    check('adjusted')
    tap('[data-ac-use="1"]')
    assert state()['p1'] == 'デュラハン'
    assert loc('#res .agNowBadge strong').inner_text() == f'{second + boost:g}'
    tap('#affResultUndo button')
    assert state()['lk'] == before
    assert loc('#ph .bdTotal').inner_text().startswith(f'相性 ＋{boost:g}')

    start('rev')
    tap('#l1 [data-n=ハム]')
    check('parent')
    tap('#actb [data-act=g1]')
    tap('#lg [data-g=ガリ]')
    assert state()['g1'] == state()['g2'] == 'ガリ'
    tap('#ph .bonusDoor')
    baseline = float(preview())
    tap('#sh_ex [data-st=a3][data-d="1"]')
    tap('#sh_ex [data-st=bn1][data-d="1"]')
    score = preview()
    assert loc('#exRunning b').inner_text().endswith('→ ' + score)
    assert float(score) > baseline + three
    check('reverse')
    tap('#sh_ex .shx')
    tap('#actb [data-step="2"]')
    assert loc('#rvkw .scoreLine').first.inner_text().startswith(score)
    tap('#pick [data-aff-mode]')
    tap('#rvkw [data-rvc]')
    tap('[data-ac-next]')
    loc('#rvkw [data-rvc]').nth(1).tap()
    assert loc('.acRank').all_inner_texts() == ['1位', '2位']
    original = totals()
    adjust({'b2': 1})
    tap('#acDone')
    assert totals() == [f'{float(x)+rules.two:g}' for x in original]
    tap('[data-ac-use="0"]')
    assert state()['p1'] == 'ハム' and state()['g1'] == state()['g2'] == 'ガリ'

    start()
    tap('#home [data-easy-rank]')
    expect(loc('#kinRank')).to_be_visible()
    tap('[data-rt=mon]')
    if not loc('#rpick [data-rm=ドラゴン]').is_visible():
        tap('#rpick [data-rmo]')
    tap('#rpick [data-rm=ドラゴン]')
    left = '#rmon .rm2>div:first-child .rr'
    right = '#rmon .rm2>div:last-child .rr'
    for selector in [left, right]:
        ranks = loc(selector).evaluate_all('rows=>rows.map(r=>+r.dataset.refRank)')
        values = loc(selector+' .v').evaluate_all('rows=>rows.map(e=>parseFloat(e.textContent))')
        assert ranks == list(range(1,34)) and values == sorted(values,reverse=True)
    for slot in ('p1','p2','g1','g2','g3','g4'):
        loc('#refSlot').select_option(slot)
        assert loc('#refSlot').input_value() == slot
    check('rank')
    tap('[data-ref-compare]')
    tap(left)
    assert not loc('#sh_affCompare').is_visible()
    assert loc('#actb [data-ref-open]').is_visible()
    assert loc(left+'[data-choice=A]').count()==1
    marker = loc(left+'[data-choice=A] .rrNo')
    assert marker.get_attribute('data-choice') == 'A'
    assert marker.evaluate('e=>e.getBoundingClientRect().bottom <= document.getElementById("actb").getBoundingClientRect().top')
    check('rank-a')
    loc(left).nth(1).tap()
    assert loc('.acRank').all_inner_texts() == [f'{i}位・相性 {v:g}' for i, (v, _) in enumerate(parents[:2], 1)]
    original=totals()
    check('rank-ab')
    adjust({'a3':1})
    tap('#acDone')
    assert totals() == [f'{float(x)+three:g}' for x in original]
    tap('[data-ac-next]')
    assert loc(left+'[data-choice]').count()==2
    tap('#actb [data-ref-open]')
    tap('[data-ac-use="1"]')
    assert state()['c']=='ドラゴン' and state()['g3']==state()['g4']==parents[1][1]
    assert loc('#res .agNowBadge strong').inner_text() == f'{float(original[1])+three:g}'

    start()
    tap('#home [data-easy-rank]')
    expect(loc('#kinRank')).to_be_visible()
    tap('[data-rt=mon]')
    if not loc('#rpick [data-rm=ドラゴン]').is_visible():
        tap('#rpick [data-rmo]')
    tap('#rpick [data-rm=ドラゴン]')
    loc('#refSlot').select_option('p2')
    tap(right)
    tap('#actb [data-qopen]')
    assert loc('#qTop [data-qslot] span:last-child').all_text_contents() == [children[0][1], '選ぶ', 'ドラゴン']
    tap('#sh_quick .shx')
    loc('#refSlot').select_option('g3')
    tap(right)
    tap('#qOpen')
    assert loc('#qTop [data-qslot] span:last-child').all_text_contents() == [children[0][1], '選ぶ', '選ぶ']
    tap('#sh_quick .shx')
    tap('#actb [data-pin=g3]')
    assert state()['c']==children[0][1] and state()['lk']['g3'] and state()['g3']=='ドラゴン'
    check('pinned')

    if width == 390:
        # Tournament counts stay read-only until switching to manual input.
        start('plan')
        tap('#lc [data-c=ドラゴン]')
        tap('#ph .bonusDoor')
        tap('#hsA')
        for i in range(3):
            tap(f'#hdg [data-hd="ウィナーズ杯"][data-i="{i}"]')
        assert preview() == f'{best + three:g}'
        tap('#sh_ex .shx')
        tap('#pick [data-aff-mode]')
        tap('#l1 [data-n=ユグドラシル]')
        adjust({})
        auto = '#affCompareBody [data-affnum=a3]'
        assert loc(auto).is_disabled() and loc(auto).input_value() == '1'
        tap('[data-ac-count=a]')
        assert loc(auto).is_enabled() and loc(auto).input_value() == '0'
        loc(auto).select_option('3')
        tap('[data-ac-count=a]')
        assert loc(auto).is_disabled() and loc(auto).input_value() == '1'
        assert state()['hd']['a']['ウィナーズ杯'] == [1, 1, 1]
        tap('#acDone')
        assert totals() == [f'{first + three:g}']
        assert not errors, errors
        print('PASS tournament counts and manual override')

    print(f'PASS {width}×{height}: incomplete previews, A/B editing, adoption, undo, reverse, directed ranks, all six slots')
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--out', type=Path)
    parser.add_argument('--width', type=int)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    source_data((args.root / 'index.html').read_text())
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        for width,height in [(320,568),(390,844),(430,932),(960,1080)]:
            if not args.width or args.width==width:
                exercise(browser,args.root.resolve(),width,height,args.out)
        browser.close()
