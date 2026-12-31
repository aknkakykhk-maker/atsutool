"""Offline Chromium/WebKit checks for the affinity table, formulas, meter and picker.

Run with Python Playwright. The test exposes scoped functions only in the
intercepted, in-memory document. No hooks or test state are added to the app.
"""
import argparse
from collections import namedtuple
import math
import re
import shutil
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright
from score_rules import RANKS, Rules

ROOT = Path(__file__).resolve().parents[1]
URL = "http://localhost/index.html"


class Source(namedtuple('Source', 'names table stars')):
    """The table and noble values. `rules` holds the other fixed values of the same version."""


def source_data(html):
    """Read the values after Rules has compared them with reviewed digests."""
    rules = Rules(html)
    names, table = rules.names, rules.table
    assert len(set(names)) == len(table) == 34 and names[-1] == 'ザン'
    assert all(len(row) == 34 for row in table) and table[-1][-1] == 20
    assert all(value * 2 % 1 == 0 for row in table for value in row)
    if rules.zan:
        assert set(rules.zan) == set(names[:-1])
        for i, name in enumerate(names[:-1]):
            for j, value in enumerate((table[-1][i], table[i][-1])):
                assert value == math.floor(sum(rules.zan[name][j])) / 2, (name, j, value)
    data = Source(names, table, rules.stars)
    data.rules = rules
    return data


def local_page(browser, root, width=390, height=844, scale=1, instrument=False):
    html = (root / 'index.html').read_text()
    if instrument:
        # Keep this in the script's lexical scope, without altering its functions.
        pos = html.rindex('\n}\n</script>')
        html = html[:pos] + """
 window.testAffinity={M,S,w,w0,j1,j2,jp,nv,side,solve,lockF,scoreTable,
  parentPair,rankScore,scoreGap,affinityGraph,render,bonusParts,acCandidate};
""" + html[pos:]
    page = browser.new_page(viewport={"width": width, "height": height}, is_mobile=width < 700,
                            device_scale_factor=scale, has_touch=True, locale="ja-JP", reduced_motion="reduce")
    errors = []
    page.set_default_timeout(4000)
    page.on('pageerror', lambda error: errors.append(str(error)))

    def serve(route):
        url = urlparse(route.request.url)
        if url.netloc != 'localhost':
            return route.abort()
        if url.path == '/index.html':
            return route.fulfill(body=html, content_type='text/html; charset=utf-8')
        file = (root / url.path.lstrip('/')).resolve()
        if file.is_relative_to(root) and file.is_file():
            return route.fulfill(path=file)
        return route.fulfill(status=404, body="missing")

    page.route("**/*", serve)
    return page, errors


def wait_for_update_check(page):
    """WebKit で次の検査画面を開く前に、更新確認の通信と画面への反映を待つ。"""
    if page.context.browser.browser_type.name == 'webkit':
        # Playwright で応答を取得した時点では、ブラウザーはまだ受信中のことがある。
        page.wait_for_function("""performance.getEntriesByType('resource').some(
            r => r.name.includes('/version.json?check=') && r.responseEnd > 0)""")
        page.evaluate("new Promise(done => requestAnimationFrame(() => requestAnimationFrame(() => done(true))))")


def calculations(browser, root):
    names, table, stars = source_data((root / 'index.html').read_text())
    rules = Rules.of(root)
    page, errors = local_page(browser, root, instrument=True)
    page.goto(URL + '#plan')
    assert not errors, errors
    page.locator('[data-c="ザン"]').click()
    got = page.evaluate("""() => {
      const {M, w, w0, scoreTable, nv, side, parentPair} = testAffinity;
      const look = scoreTable();
      return {
        table: M.map(a=>M.map(b=>[w0(a,b),w(a,b),look[a][b],parentPair(a,b)])),
        sides: M.map((c,i)=>M.map((p,j)=>{
          const g=M[(i+2*j)%34],h=M[(3*i+j)%34],x=side(c,p,g,h,1,2);
          return [x.a,x.b,x.d,x.sub.total,x.base]
        })),
        stars:Array.from({length:37},(_,i)=>nv(i)),
        rare:M.map(a=>[w0('レア等',a),w0(a,'レア等')])
      }
    }""")
    assert got['stars'] == [0] + stars
    assert got['rare'] == [[32, 32]] * 34
    for i, c in enumerate(names):
        for j, p in enumerate(names):
            value = table[i][j]
            assert got['table'][i][j] == [value, value, value, value + 32], (c, p)
            g, h = (i + 2 * j) % 34, (3 * i + j) % 34
            x, y = min(table[i][g], table[j][g]), min(table[i][h], table[j][h])
            assert got['sides'][i][j] == [value, x, y, 96, value + x + y + 96 + rules.gain(1, 2)], (c, p)

    # Confirm the public table renders every direction, including the intentionally
    # hidden diagonals. A dash in the table must not change a diagonal calculation.
    page.locator('#nav [data-tab=ref]').click()
    page.locator('[data-rt=all]').click()
    cells = page.locator('#mx tbody td').evaluate_all(
        'cells=>cells.map(x=>[x.dataset.pa,x.dataset.pb,x.textContent])')
    assert len(cells) == 1156
    for index, (a, b, text) in enumerate(cells):
        i, j = divmod(index, 34)
        assert (a, b) == (names[i], names[j])
        if i == j and a != 'ザン':
            assert text == '−'
        else:
            assert float(text) == table[i][j], (a, b, text)
    print("PASS 34×34 directed pairs, 1156 public cells, 1156 parent/grandparent sides, Zan values, 0–36 stars")
    # Include tiny user corrections that would otherwise show the next rank.
    checks = [(fn, limit + gap, RANKS[n + (gap >= 0)]) for fn, thresholds in rules.marks.items()
              for n, limit in enumerate(thresholds)
              for gap in (-.5, -.04, -.001, -.00001, 0, .00001, .04, .5)]
    result = page.evaluate("""cases => cases.map(([fn,x])=>{
      const api=testAffinity,s=api.rankScore(x);
      return [api[fn](x),s,api[fn](+s),api.scoreGap(Math.ceil(x*2)/2-x)]
    })""", checks)
    for (fn, x, rank), (mark, display, rounded, gap) in zip(checks, result):
        assert mark == rank, (fn, x, mark, rank)
        if display.startswith('＜'):
            assert x < float(display[1:])
        else:
            assert mark == rounded, (x, mark, display)
        if (x * 2) % 1:
            assert gap != 0
    print(f"PASS {len(checks)} boundary and rounding cases")
    page.locator('#nav [data-tab=plan]').click()
    page.locator('#actb [data-opt]').click()
    page.locator('[data-combo-pick="0"]').click()
    # Exercise the real correction fields. Both detail tables and every visible
    # emblem need to show the same rank as the exact (unrounded) result.
    page.evaluate("""() => {
      const { S, render, M }=testAffinity;
      for(const k of ['p1','p2','g1','g2','g3','g4']){S.lk[k]=true;S[k]='ザン'}
      S.c='ザン'; S.od.calc=S.od.judge=true;render()
    }""")
    # 3 × (20 + 32) = 156 per side. Parent-to-parent = 52.
    assert page.locator('#res .agNowBadge strong').inner_text() == '364'
    low, _, middle, _, crown = rules.marks['j1']
    for correction, expected in [(low - .04 - 156, f'{low - .04:g}'), (middle - .04 - 156, f'{middle - .04:g}'),
                                 (crown - 156, f'{crown:g}')]:
        correction = round(correction, 2)
        page.evaluate("""x=>{document.querySelector('#x1').value=x;testAffinity.render()}""", correction)
        assert page.locator('#rcalc .ct').first.locator('.sum .v').inner_text().split()[0] == expected
        assert page.locator('#rjudge tr').first.locator('.v').inner_text().split()[0] == expected
    page.evaluate("""() => {
      const { S,render }=testAffinity;
      S.sub={c:'ザン',p1:'ドラゴン',g1:'ハム',g2:'アーク',p2:'ピクシー',g3:'ドラゴン',g4:'ハム'};
      document.querySelector('#x1').value='0';render()
    }""")
    at = {n: i for i, n in enumerate(names)}
    def w(a, b):
        return table[at[a]][at[b]]
    def one(parent, father, mother):
        return 60 + w('ザン', parent) + sum(min(w('ザン', g), w(parent, g)) for g in (father, mother))
    expect = one('ドラゴン', 'ハム', 'アーク') + one('ピクシー', 'ドラゴン', 'ハム') + 20 + w('ドラゴン', 'ピクシー')
    assert float(page.locator('#res .agNowBadge strong').inner_text()) == expect
    print("PASS same-species parents and grandparents, nonrare sub-species, side details")
    assert not errors, errors
    page.close()


def gauge(page, width, rules):
    # The six segments are proportional to the score intervals on [200,700].
    # Measure the actual CSS geometry and check collisions at the narrow widths.
    edges = rules.marks['j2']
    cases = [0, 200, 231.5, 300, 670, 700, 709, 900, edges[3] - .00001, *edges,
             *(round(edge - .04, 2) for edge in edges if edge != edges[3])]
    gain = rules.gain(9, 6, 6)
    results = page.evaluate("""values=>{
      const {affinityGraph}=testAffinity;
      const host=document.querySelector('#res .hero');
      const rect=x=>x.getBoundingClientRect();
      return values.map(v=>{
        host.querySelector('.affGraph').outerHTML=affinityGraph(v);
        const graph=host.querySelector('.affGraph');
        const pos=rect(graph.querySelector('.agTrack'));
        const point=x=>rect(x).left+rect(x).width/2-pos.left;
        const labels=[...graph.querySelectorAll('.agTick b')].map(rect);
        const collision=labels.some((a,i)=>labels.some((b,j)=>j>i &&
           a.left<b.right && a.right>b.left && a.top<b.bottom && a.bottom>b.top));
        const icon=graph.querySelector('.rankStage.on');
        const current=graph.querySelector('.agNowBadge');
        const box=rect(current), bounds=rect(graph);
        const styles=getComputedStyle(icon.querySelector('svg'));
        return {
          track:pos.width, now:point(graph.querySelector('.agNowPin')),
          base:point(graph.querySelector('.agBasePin')),
          on:+icon.dataset.stage, rank:+graph.dataset.affRank,
          at:[...graph.querySelectorAll('.rankStage')].map(x=>rect(x).left-pos.left),
          same:graph.dataset.samepin, badge:current.querySelector('strong').textContent,
          labelIn:box.left>=bounds.left && box.right<=bounds.right && current.scrollWidth<=current.clientWidth+1,
          collision, thick:parseFloat(styles.strokeWidth), glow:styles.filter,
          ticks:[...graph.querySelectorAll('.agTick b')].map(x=>+x.textContent),
          noMotion:getComputedStyle(graph.querySelector('.agTrack')).animationName==='none',
          gain:[...graph.querySelectorAll('.agPart b')].map(x=>x.textContent),
          outside:!!graph.querySelector('.agEdgeNote')
        }
      })
    }""", cases)
    for score, data in zip(cases, results):
        def axis(x):
            return data['track'] * max(0, min(1, (x - 200) / 500))
        rank = sum(score >= threshold for threshold in edges)
        start = data['ticks'][:-1]
        assert data['ticks'] == [200, *edges, 700]
        assert not data['collision'] and data['labelIn'], (width, score, data)
        assert data['rank'] == data['on'] == rank, data
        assert abs(data['now'] - axis(score)) < .6, data
        assert abs(data['base'] - axis(score - gain)) < .6, data
        assert data['same'] == ('1' if axis(score) == axis(score - gain) else '0')
        assert data['outside'] == (score > 700 or score - gain < 200)
        assert all(abs(data['at'][i] - axis(value)) < .6 for i, value in enumerate(start)), data
        assert data['gain'] == [f'＋{x:g}' for x in (rules.gain(three=9), rules.gain(two=6), rules.gain(stars=6))]
        assert data['thick'] >= 3 and data['noMotion']
        if rank == 5:
            assert 'drop-shadow' in data['glow']
    page.evaluate('testAffinity.render()')


def picker(browser, root, width, height):
    page, errors = local_page(browser, root, width, height, instrument=True)
    rules = Rules.of(root)
    (left, one), (right, two) = (rules.best('ドラゴン', parent)[0] for parent in ('ユグドラシル', 'デュラハン'))
    best = rules.best('ドラゴン')[0][0]
    boost = rules.gain(9, 6, 6)
    l = page.locator
    def click(selector):
        l(selector).first.click()
    def check_layout():
        assert not errors, errors
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        for sel in ['.acCompare', '.affGraph', '.affQuick', '#ph', '.agParts',
                    '#res .hero', '#sortRow', '.agNowBadge', '.affFindBar']:
            clipped = l(sel + ':visible').evaluate_all(
                'els=>els.filter(e=>e.scrollWidth>e.clientWidth+2).map(x=>[x.className,x.scrollWidth,x.clientWidth])')
            assert not clipped, (width, sel, clipped)
    def read(selector):
        return l(selector).first.inner_text()
    def input_name(query):
        l('#pick [data-aff-find]').fill(query)
    def state():
        return page.evaluate('JSON.parse(localStorage.getItem("lmf_aisho_v1"))')
    page.goto(URL + '#plan')
    l('#pkid [data-aff-find]').fill('ｻﾞﾝ、どらごん')
    assert l('[data-c]:visible').count() == 2
    click('[data-c="ドラゴン"]')
    check_layout()
    first = l('#l1 button').first.bounding_box()
    assert first['y'] + first['height'] <= l('#actb').bounding_box()['y'] + 2, (width, first)
    before = state()
    ranks = l('#l1 button[data-n]').evaluate_all('rows=>rows.map(x=>x.dataset.n)')
    input_name('ざん')
    found = l('#l1 button[data-n="ザン"]')
    assert found.is_visible() and int(found.get_attribute('data-aff-rank')) == ranks.index('ザン') + 1
    input_name('存在しない血統')
    click('#l1 .affFindEmpty [data-aff-clear]')
    assert l('#l1 button[data-n]:visible').count() == 34
    click('#pick [data-aff-mode]')
    input_name('ゆぐどらしる')
    click('#l1 [data-n="ユグドラシル"]')
    click('[data-ac-next]')
    assert not l('#pick [data-aff-find]').input_value()
    assert l('#l1 [data-aff-choice="A"]').count() == 1
    click('#l1 [data-n="デュラハン"]')
    assert f'{abs(left - right):g}点' in read('.acDiff')
    assert state()['lk'] == before['lk']
    assert l('.acFamily .acChanged').count() == sum(a != b for a, b in zip(one, two))
    check_layout()
    click('[data-ac-use="0"]')
    assert read('#res .agNowBadge strong') == f'{left:g}'
    assert l('#res .affGraph').get_attribute('data-samepin') == '1'
    click('#affResultUndo button')
    assert not state()['lk']
    click('[data-opt]')
    click('[data-combo-pick="0"]')
    assert read('#res .agNowBadge strong') == f'{best:g}'
    click('#res .aqAll summary')
    for key, value in {'a3':5, 'a2':4, 'b3':4, 'b2':2, 'an0':3, 'an1':2, 'bn0':1}.items():
        l(f'#res [data-affnum="{key}"]').select_option(str(value))
    assert read('#res .agNowBadge strong') == f'{best + boost:g}'
    assert read('#res .agEnd.base b').startswith(f'{best:g}')
    assert read('#res .agGain b') == f'＋{boost:g}'
    assert not l('#affResultUndo').is_visible()
    check_layout()
    gauge(page, width, rules)
    click('#res [data-sheet=ex]')
    assert read('#exAffinityLive .agNowBadge strong') == f'{best + boost:g}'
    click('#sh_ex .shx')
    click('#hd [data-step="2"]')
    click('[data-unlock]')
    click('#l1 [data-n="ユグドラシル"]')
    click('#plan [data-act="g1"]')
    click('#ph [data-pickset]')
    click('#ph [data-sheet=flt]')
    click('[data-srt=best]')
    check_layout()
    click('#sh_flt .shx')
    scores = l('#lg .scoreLine').evaluate_all('rows=>rows.map(x=>parseFloat(x.textContent))')
    assert len(scores) == 34 and scores == sorted(scores, reverse=True)
    click('#lg [data-g="ハム"]')
    assert state()['g1'] == state()['g2'] == 'ハム'
    click('#plan [data-act="g2"]')
    expected = read('#lgb [data-g="ザン"] .scoreLine').split()[0]
    click('#lgb [data-g="ザン"]')
    assert state()['g1'] == state()['g2'] == 'ザン'
    click('#actb [data-opt]')
    click('[data-combo-pick="0"]')
    assert read('#res .agNowBadge strong') == re.match(r'[\d.]+', expected)[0]
    click('#hd [data-step="2"]')
    click('#ph [data-same]')
    click('#ph [data-rm0="g2"]')
    assert state()['lk'].get('g1') and not state()['lk'].get('g2')
    click('#lgb [data-g="ザン"]')
    assert state()['lk'].get('g1') and state()['lk'].get('g2')
    click('#ph [data-sheet=flt]')
    click('#sh_flt [data-od=f4] summary')
    l('#gm2').select_option('same')
    click('#sh_flt .shx')
    click('#plan [data-act=g3]')
    click('#lg2 [data-g="ガリ"]')
    assert state()['g1'] == state()['g3'] == 'ガリ'
    click('[data-cols="1"]')
    input_name('ざん')
    assert l('#rail button[data-g="ザン"].affFound').count() == 4
    click('[data-cols="0"]')
    click('#nav [data-tab=rev]')
    click('#ph [data-pickset]')
    click('#ph [data-copy-plan]')
    click('#actb [data-step="2"]')
    ranked = l('#rvkw [data-rvc]')
    assert ranked.count() == 34
    first = re.match(r'[\d.]+', read('#rvkw .scoreLine'))[0]
    ranked.first.click()
    assert read('#res .agNowBadge strong') == first
    check_layout()
    for separate in (True,False):
        # Only the right side is set before the user requests shared grandparents.
        value=page.evaluate('''separate=>{
         const {S,render,solve,lockF}=testAffinity;
         Object.assign(S,{step:2,gm2:'auto',diff:separate,lk:{g3:true},g3:'ガリ'});
         const menu=document.getElementById('gm2');
         menu.value='same';menu.dispatchEvent(new Event('change'));
         const result=solve(lockF());
         return [S.g1,S.g3,result.g1,result.g3]
        }''',separate)
        assert value==['ガリ']*4,value
    check_layout()
    print(f"PASS {width}×{height}: search, compare, undo, 18 gauges, all links, reverse")
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = (pw.chromium.launch(executable_path=args.chromium)
                   if args.engine == 'chromium' else pw.webkit.launch())
        calculations(browser, args.root.resolve())
        for width, height in [(320, 568), (390, 844), (430, 932), (960, 1080)]:
            picker(browser, args.root.resolve(), width, height)
        browser.close()
