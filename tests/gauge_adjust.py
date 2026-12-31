"""Adjust one bonus item from the three buttons under the gauge.

python tests/gauge_adjust.py [--engine webkit] [--width 320]

Runs offline with made-up numbers. Checks the result page, the reverse lookup sheet,
the two-candidate comparison and the family table: live totals against the documented
formula, cancel and decide, tournament counts, filters, back, reload and layout.
"""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright
from compatibility import ROOT, URL, local_page, source_data, wait_for_update_check

SIZES = {320: 568, 390: 844, 430: 932}
FIELDS = ['a3', 'a2', 'b3', 'b2', 'an0', 'an1', 'an2', 'bn0', 'bn1', 'bn2']
ITEMS = {'iii': ['a3', 'b3'], 'ii': ['a2', 'b2'], 'nb': FIELDS[4:]}
HOSTS = {'result': '#res', 'reverse': '#exAffinityLive', 'compare': '#affCompareBody', 'table': '#exAffinityLive'}


def gain(v, rules):
    return rules.gain(v['a3'] + v['b3'], v['a2'] + v['b2'], sum(v[k] for k in ITEMS['nb']))


def exercise(browser, root, width, rules):
    p, errors = local_page(browser, root, width, SIZES[width], scale=2)
    p.set_default_timeout(12000)  # WebKit decodes the portraits on its first load.
    l = p.locator
    zero = dict.fromkeys(FIELDS, 0)

    def tap(css, n=0):
        q = l(css).nth(n)
        q.evaluate("e=>e.scrollIntoView({block:'nearest',behavior:'instant'})")
        q.tap()

    def saved():
        return p.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')

    def values():
        s = saved()
        return {k: int(s[k]) for k in FIELDS}

    def totals():
        return [float(x) for x in l('#beLive .agEnd.added b').evaluate_all('a=>a.map(e=>parseFloat(e.textContent))')]

    def shown(host):
        css = '#affCompareBody .acTotal b' if host == 'compare' else HOSTS[host] + ' .agNowBadge strong'
        return [float(x) for x in l(css).all_text_contents()]

    def start(tab, **state):
        p.goto(URL + f'?clear={tab}#{tab}')
        wait_for_update_check(p)
        p.evaluate('v=>{localStorage.clear();if(v)localStorage.lmf_aisho_v1=JSON.stringify(v)}', state or None)
        p.goto(URL + f'?run={tab}#{tab}')
        wait_for_update_check(p)

    def layout(label):
        assert not errors, (label, errors)
        assert l('dialog[open]').count() == 1, label
        bad = p.evaluate("""()=>{
          const d=document.getElementById('bonusDialog'),box=d.getBoundingClientRect(),out=[];
          if(box.top<0||box.bottom>innerHeight+1||box.left<0||box.right>innerWidth)out.push(['dialog',box.top,box.bottom]);
          for(const e of d.querySelectorAll('*')){
            const r=e.getBoundingClientRect();if(!r.width)continue;
            if(e.closest('svg')||getComputedStyle(e).clipPath!=='none'||e.closest('.agSr,.agEnergy'))continue;
            if(r.left<-.5||r.right>innerWidth+.5)out.push([e.className||e.tagName,r.left,r.right]);
          }
          for(const e of d.querySelectorAll('.beNum,.beWho,.beWay button,.bePad button,.bePad b,.beFoot button,.agNowBadge,.agEnd,#beSum'))
            if(e.getClientRects().length&&e.scrollWidth>e.clientWidth+1)out.push(['clipped',e.className,e.textContent,e.scrollWidth,e.clientWidth]);
          for(const e of d.querySelectorAll('.beStep button:not(.beNum),.bePad div button,.beFoot button')){
            const r=e.getBoundingClientRect();if(r.width<36||r.height<36)out.push(['small',e.textContent,r.width,r.height]);
          }
          const [no,ok]=[...d.querySelectorAll('.beFoot button')].map(e=>e.getBoundingClientRect());
          if(Math.abs(no.width-ok.width)>1||Math.abs(no.height-ok.height)>1)out.push(['unequal',no.width,ok.width]);
          return out}""")
        assert not bad, (width, label, bad)
        # The gauge and the controls are on screen together, before any scrolling.
        over = p.evaluate("""()=>{const b=document.getElementById('beBody'),g=document.querySelector('#beLive .agTrack').getBoundingClientRect();
          return [b.scrollHeight-b.clientHeight,g.top>=0&&g.bottom<b.getBoundingClientRect().top+1]}""")
        assert over[1], (width, label, over)
        return over[0]

    def drive(host, base, now):
        """Every field of every item, with the buttons and the number pad."""
        css = HOSTS[host]
        scroll = {}
        for item, ids in ITEMS.items():
            before, page = saved(), l(css).inner_html()
            tap(f'{css} [data-part={item}]')
            scroll[item] = layout((host, item))
            draft = dict(now)
            for i, key in enumerate(ids):
                target = 2 + i % 4
                if i % 2:
                    l(f'#beBody .beWho[data-be-at={key}], #beBody .beNum[data-be-at={key}]').first.tap()
                    tap(f'#beBody [data-be-set="{target}"]')
                else:
                    for _ in range(target - draft[key]):
                        l(f'#beBody [data-be-step="1"][data-id={key}]').tap()
                    for _ in range(draft[key] - target):
                        l(f'#beBody [data-be-step="-1"][data-id={key}]').tap()
                draft[key] = target
                assert totals() == [b + gain(draft, rules) for b in base], (width, host, item, key, totals())
                assert l(f'#beBody [data-tile={key}] .beNum b').inner_text().lstrip('★') == str(target)
                assert l('#beBody .bePad [aria-pressed=true]').inner_text().lstrip('★') == str(target)
            # Nothing outside the window moved while adjusting.
            assert saved() == before and l(css).inner_html() == page, (width, host, item)
            tap('[data-be-cancel]')
            assert not l('dialog[open]').count() and saved() == before and l(css).inner_html() == page
            # The same change again, this time decided with one press.
            tap(f'{css} [data-part={item}]')
            for key in ids:
                l(f'#beBody .beNum[data-be-at={key}]').tap()
                tap(f'#beBody [data-be-set="{draft[key]}"]')
            result = totals()
            tap('[data-be-ok]')
            now = draft
            assert values() == now, (width, host, item, values(), now)
            assert shown(host) == result == [b + gain(now, rules) for b in base], (width, host, shown(host), result)
            assert p.evaluate('document.activeElement.dataset.part') == item
        # Item reset is a draft too.
        tap(f'{css} [data-part=iii]')
        tap('[data-be-zero]')
        assert totals() == [b + gain({**now, 'a3': 0, 'b3': 0}, rules) for b in base]
        assert l('[data-be-zero]').is_disabled() and values() == now
        tap('[data-be-ok]')
        now = {**now, 'a3': 0, 'b3': 0}
        assert values() == now
        return now, scroll

    # 1. Result page
    start('plan')
    tap('#lc [data-c=ドラゴン]')
    tap('[data-opt]')
    tap('[data-combo-pick="0"]')
    base = shown('result')
    now, scroll = drive('result', base, zero)
    # Limits, two quick taps and outside taps
    tap('#res [data-part=iii]')
    tap('#beBody [data-be-set="12"]')
    assert l('#beBody [data-be-step="1"][data-id=a3]').is_disabled()
    q = l('#beBody [data-be-step="1"][data-id=b3]')
    q.tap(); q.tap()
    assert l('#beBody [data-tile=b3] .beNum b').inner_text() == '2' and p.evaluate('visualViewport.scale') == 1
    p.touchscreen.tap(width / 2, 4)
    assert l('dialog[open]').count() == 1, 'a changed draft stays open on an outside tap'
    p.keyboard.press('Escape')
    assert not l('dialog[open]').count() and values() == now
    tap('#res [data-part=nb]')
    p.touchscreen.tap(width / 2, 4)
    assert not l('dialog[open]').count(), 'an untouched window closes on an outside tap'
    # The browser's back closes only the window.
    tap('#res [data-part=ii]')
    tap('#beBody [data-be-set="9"]')
    p.go_back()
    p.wait_for_function('!document.querySelector("dialog[open]")')
    assert l('#res').is_visible() and values() == now
    # Closing the page half-way leaves the previous numbers.
    tap('#res [data-part=ii]')
    tap('#beBody [data-be-set="9"]')
    p.reload()
    wait_for_update_check(p)
    assert not l('dialog[open]').count() and values() == now

    # 2. Reverse lookup, with a tournament list left open behind the window
    start('rev')
    tap('#hd [data-step="2"]')
    tap('#ph .bonusDoor')
    base = shown('reverse')
    now, _ = drive('reverse', base, zero)
    tap('#hsA')
    assert values()['a2'] == 0
    for name, count in [('ウィナーズ杯', 3), ('六英雄杯', 2)]:
        name = l('#hdg [data-hd]').evaluate_all('(a,n)=>[...new Set(a.map(e=>e.dataset.hd))].find(x=>x.startsWith(n))', name)
        for i in range(count):
            tap(f'#hdg [data-hd="{name}"][data-i="{i}"]')
    auto = {**now, 'a3': 1, 'a2': 1}
    assert values() == auto and saved()['countMode']['a'] == 'auto'
    hall = saved()['hd']
    at = l('#sh_ex .shb').evaluate('e=>e.scrollTop')
    l('#exAffinityLive [data-part=iii]').dispatch_event('click')
    layout('tournament')
    assert l('#beBody [data-tile=a3] .beWay').inner_text().strip() == '大会から自動'
    l('#beBody [data-be-step="1"][data-id=a3]').tap()
    assert l('#beBody [data-be-auto=a]').inner_text() == '大会の1個に戻す'
    layout('tournament edited')
    want = {**auto, 'a3': 2}
    assert totals() == [base[0] + gain(want, rules)]
    tap('[data-be-ok]')
    # Ⅱ, the picked tournaments and the scroll position all stay.
    s = saved()
    assert values() == want and s['countMode']['a'] == 'input' and s['hd'] == hall and s['countMode']['b'] == 'input'
    assert not l('#countSuma').is_visible() and l('#a3').input_value() == '2' and l('#a2').input_value() == '1'
    assert abs(l('#sh_ex .shb').evaluate('e=>e.scrollTop') - at) < 500
    l('#exAffinityLive [data-part=ii]').dispatch_event('click')
    l('#beBody [data-be-auto=a]').tap()
    assert totals() == [base[0] + gain(auto, rules)]
    tap('[data-be-ok]')
    s = saved()
    assert values() == auto and s['countMode']['a'] == 'auto' and s['hd'] == hall
    assert {k: int(v) for k, v in s['directCounts']['a'].items()} == {'2': 1, '3': 2}
    tap('#sh_ex .shx')
    assert l('#rvkw .scoreLine').first.inner_text().startswith(f'{base[0] + gain(auto, rules):g}')

    # 3. The preview follows the same filters as the list, even when another child becomes first.
    start('rev', mk1='☆', p1='ハム', lk={'p1': True}, rev=True, step=2, v3=1, view='plan', a3=0, b3=9, an0=0, bn0=6)
    tap('#ph .bonusDoor')
    for item, key, n in [('iii', 'a3', 9), ('iii', 'b3', 2), ('nb', 'an0', 6)]:
        tap(f'#exAffinityLive [data-part={item}]')
        l(f'#beBody .beNum[data-be-at={key}]').tap()
        tap(f'#beBody [data-be-set="{n}"]')
        live, title = totals(), l('#beLive h3').all_inner_texts()
        tap('[data-be-ok]')
        after = l('#exAffinityLive .agNowBadge strong').all_text_contents()
        assert [f'{x:g}' for x in live] == after, (item, key, live, after)
        assert title == [x for x in l('#exAffinityLive h3').all_inner_texts() if '1位' in x], (title, item)

    # 4. Two candidates
    start('plan')
    tap('#lc [data-c=ドラゴン]')
    tap('#pick [data-aff-mode]')
    tap('#l1 [data-n=ユグドラシル]')
    tap('[data-ac-next]')
    tap('#l1 [data-n=デュラハン]')
    base = shown('compare')
    drive('compare', base, zero)
    tap('#affCompareBody [data-ac-adjust]')
    tap('#affCompareBody .acPreviews [data-part=nb]')
    tap('[data-be-cancel]')
    assert l('#acDone').is_visible()

    # 5. Family table
    start('ref')
    tap('#kinRank [data-kin-detail]')
    tap('#kinMore [data-sheet=ex]')
    base = shown('table')
    drive('table', base, zero)
    assert not errors, errors
    print(f'PASS {width}: result, reverse, comparison, table; scroll needed inside the window {scroll}', flush=True)
    p.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    parser.add_argument('--width', type=int, choices=SIZES)
    args = parser.parse_args()
    fixed = source_data((args.root / 'index.html').read_text()).rules
    with sync_playwright() as pw:
        browser = (pw.webkit.launch() if args.engine == 'webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        for size in ([args.width] if args.width else SIZES):
            exercise(browser, args.root.resolve(), size, fixed)
        browser.close()
