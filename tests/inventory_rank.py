"""Check the inventory ranking in isolated mobile Chromium with fictional sets."""
import argparse
import math
import re
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright
from compatibility import ROOT, URL, local_page, source_data

SLOTS = {'a': ('p1', 'g1', 'g2'), 'b': ('p2', 'g3', 'g4')}
TOURS = ['ウィナーズ杯', '四大大会完全制覇', 'グレイテスト4']
RARE = 'レア等'


def sets():
    def row(idx, name, types, subs, stars, counts, group='春'):
        result = dict(id=idx, n=name, pw=str(42000+int(idx)*1051), sp=types, grp=group,
                      m=[dict(n=person, t=TOURS[:counts[i]], nb=stars[i])
                         for i, person in enumerate((name, '星の丘'+idx, '夕暮れ'+idx))])
        if subs:
            result['sub'] = subs
        return result

    return [
        row('1', '水の音', ['ライガー', 'ピクシー', 'ゲル'], ['ハム', 'ドラゴン', 'ゴーレム'],
            [2, 1, 0], [2, 3, 1]),
        row('2', '風の花', ['ハム', 'スエゾー', 'ドラゴン'], [RARE, 'ピクシー', 'ゲル'],
            [1, 2, 4], [1, 3, 2], '秋'),
        row('3', '雨上がり', ['ライガー', 'モッチー', 'ライガー'], None,
            [0, 0, 0], [0, 0, 0]),
        row('4', '空の音', ['ライガー', 'ピクシー', 'ゲル'], ['ハム', 'ドラゴン', 'ゴーレム'],
            [2, 1, 0], [2, 3, 1]),
        row('5', '月の光', ['ハム', '', 'ドラゴン'], None, [6, 6, 6], [3, 3, 3]),
        row('6', '木の葉', ['ハム', 'ドラゴン', RARE], None, [4, 0, 0], [2, 2, 2]),
        row('7', '雪の精', ['ドラゴン', 'ゲル', 'モッチー'], ['ゲル', 'ライガー', 'ピクシー'],
            [2, 0, 1], [0, 3, 3], '秋')
    ]


def visible_rank(page):
    assert page.evaluate('''()=>{
      const top=document.querySelector('#top').getBoundingClientRect().bottom;
      const bottom=document.querySelector('#nav').getBoundingClientRect().top;
      const r=document.querySelector('#ivReport').getBoundingClientRect();
      const first=document.querySelector('#hl .ivHead').getBoundingClientRect();
      return r.top>=top-1&&first.bottom<bottom&&first.top>=r.bottom-1
    }'''), page.viewport_size


def check_points(data, state, k, row, before_total, before_own):
    """Independently evaluate the visible post-use family against the original table."""
    names, table, stars = data
    weights = lambda a, b: 32 if RARE in (a, b) else state['ov'].get(
        a+'>'+b, table[names.index(a)][names.index(b)])
    sub = {s: state['sub'].get(s, RARE if s == 'c' else state['subMode']) for s in ('c', *SLOTS['a'], *SLOTS['b'])}
    sub = {s: state[s] if v == 'same' else v for s, v in sub.items()}
    assert [state[s] for s in SLOTS[k]] == row['sp']
    assert [sub[s] for s in SLOTS[k]] == row.get('sub', [RARE]*3)
    assert state['unit'][k] == row['id'] and state['countMode'][k] == 'auto'
    for n in (2, 3):
        assert int(state[k+str(n)]) == sum(sum(t in member['t'] for member in row['m']) == n for t in TOURS)
    assert int(state[k+'n']) == sum(x['nb'] for x in row['m'])

    def side(which, layer):
        p, g, h = (layer[s] for s in SLOTS[which])
        c = layer['c']
        return weights(c, p) + sum(min(weights(c, gp), weights(p, gp)) for gp in (g, h))

    subtotal = {}
    for i, side_name in enumerate(('a', 'b'), 1):
        subtotal[side_name] = (side(side_name, state) + side(side_name, sub)
                               + 12.5*int(state[side_name+'3']) + 5*int(state[side_name+'2'])
                               + float(state['x'+str(i)]))
    stars = [0] + stars
    total = (sum(subtotal.values()) + weights(state['p1'], state['p2']) + weights(sub['p1'], sub['p2'])
             + stars[int(state['an']) + int(state['bn'])] + float(state['xt']))
    assert math.isclose(total, before_total), (total, before_total, state)
    own = subtotal[k] + stars[int(state[k+'n'])]
    assert math.isclose(own, before_own), (own, before_own, state)


def checks(browser, root, out, scale=1):
    data = source_data((root/'index.html').read_text())
    page, errors = local_page(browser, root, scale=scale)
    loc = page.locator
    tap = lambda s: loc(s).tap()
    state = lambda: page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    stored = lambda: page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)')
    key = lambda idx: f'#hl [data-inv-ref="{idx}"]'
    rows = sets()
    page.goto(URL)

    def start(options=None, inventory=None, fragment='list'):
        prefs = dict(v3=1, c='ピクシー', gsame1=1, diff2=True, step=2, hsrt='pw', hsr=True,
                     countMode={'a': 'input', 'b': 'input'}, a3=4, a2=2, b3=1, b2=3,
                     an0=2, an1=3, an2=4, bn0=1, bn1=0, bn2=5, x1=1.75, x2=-0.125, xt=2.04,
                     subMode='same', sub={'c': 'ゲル', 'p2': 'ハム', 'g2': 'ゲル', 'g3': 'ドラゴン'},
                     ov={'ピクシー>ライガー': 43.25, 'ハム>ゲル': 49.125, 'ゲル>ドラゴン': 41.5})
        prefs.update(options or {})
        page.evaluate("""([preferences, inventory])=>{
            localStorage.clear();
            localStorage.lmf_aisho_v1=JSON.stringify(preferences);
            localStorage.lmf_hiden_v1=JSON.stringify(inventory);
        }""", [prefs, inventory or rows])
        page.goto(URL+'?start='+str(page.evaluate('Date.now()'))+'#'+fragment)
        if out:
            page.add_style_tag(content='*{-webkit-tap-highlight-color:transparent!important}')
        assert not errors, errors

    def capture(label):
        assert not errors, errors
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), label
        wide = page.evaluate("""()=>[...document.querySelectorAll(
          '#ivOpen,#ivReport,.ivHead,.ivReason,.ivRow,.ivPeople,.ivDetail,.ivDetail summary,.ivForecast')]
          .filter(e=>e.getClientRects().length && e.scrollWidth>e.clientWidth+1)
          .map(e=>[e.className,e.scrollWidth,e.clientWidth])""")
        assert not wide, (label, wide)
        if out:
            page.screenshot(path=out / ('inventory-'+label+'.png'), animations='disabled')

    def ids():
        return loc('#hl [data-inv-total]').evaluate_all('rows=>rows.map(e=>e.dataset.invRef)')

    def verify_order(descending=True):
        vals = loc('#hl [data-inv-total]').evaluate_all(
            'rows=>rows.map(e=>[+e.dataset.invRank,+e.dataset.invTotal])')
        scores = [value for rank, value in vals]
        assert scores and sorted(scores, reverse=descending) == scores, vals
        assert all(rank == 1+sum(x > score for x in scores) for rank, score in vals), vals
        return vals

    def use(k, idx):
        row = next(x for x in rows if x['id'] == idx)
        el = loc(key(idx))
        total = float(el.get_attribute('data-inv-total'))
        own = float(el.get_attribute('data-inv-own'))
        expected = el.locator('.ivScore b').inner_text()
        prior = state()
        el.locator('[data-hput]').tap()
        now = state()
        assert now['view'] == 'plan' and not now['pick']
        assert stored() == rows
        other = 'b' if k == 'a' else 'a'
        for field in ('unit', 'hd', 'countMode'):
            assert prior[field][other] == now[field][other], field
        for suffix in ('3', '2', 'n', 'n0', 'n1', 'n2'):
            assert prior[other+suffix] == now[other+suffix], suffix
        for s in SLOTS[other]:
            assert bool(prior['lk'].get(s)) == bool(now['lk'].get(s))
            if prior['lk'].get(s):
                assert now[s] == prior[s]
            assert prior['sub'].get(s) == now['sub'].get(s)
        check_points(data, now, k, row, total, own)
        if now['step'] != 3:
            tap('#actb [data-opt],#actb [data-step="3"]')
            if loc('#comboDialog[open]').count():
                tap('[data-combo-pick="0"]')
        if loc('#res .ivForecast').is_visible():
            assert loc('#res .ivForecast b').inner_text() == expected
            capture('forecast')
            tap('#res [data-opt]')
            tap('[data-combo-pick="0"]')
        assert loc('#res .agNowBadge strong').inner_text() == expected, (expected, state())
        assert not errors, errors

    start({'c': ''})
    capture('entry')
    tap('#ivToggle')
    tap('[data-inv-side=a]')
    assert loc('#ivKid').is_visible() and not ids()
    capture('choose')
    loc('#ivKid').tap()
    loc('#speciesGrid [data-kind="ピクシー"]').tap()
    visible_rank(page)
    verify_order()
    assert set(ids()) == set('12347')
    assert loc(key(1)).get_attribute('data-inv-rank') == loc(key(4)).get_attribute('data-inv-rank')
    assert '未設定' in loc(key(5)+' .ivReason').inner_text()
    assert '固定できない' in loc(key(6)+' .ivReason').inner_text()
    capture('sorted')
    tap(key(1)+' summary')
    capture('breakdown')
    assert all(x in loc(key(1)+' dl').inner_text() for x in ('共通Ⅲ 2個','共通Ⅱ 4個'))
    assert 'ノーブル ★9（6体）' in loc(key(1)+' dl').inner_text()
    use('a', '1')

    start()
    before = state()
    tap('#ivToggle')
    tap('[data-inv-side=b]')
    old = ids()
    tap('#hsob')
    tap('#hsdb')
    assert ids() == old[::-1]
    verify_order(False)
    tap('#hsob')
    tap('#hsos [data-hso=pw]')
    assert ids() == list('12347')
    tap('#ivReport [data-inv-sort]')
    assert ids() == old
    tap('#groupToggle')
    loc('#groupSelect select').select_option('g:春')
    assert set(ids()) == set('134')
    tap('#hfb')
    tap('#huxquick [data-uxfilter=min3]')
    tap('#hfg')
    assert set(ids()) == set('14')
    assert '絞り込み内' in loc('#ivReport').inner_text()
    assert verify_order()[0][0] == 1
    loc('#hq').fill('空の音')
    assert ids() == ['4']
    capture('filtered')
    tap('[data-hpickx]')
    assert state() == before, (before, state())
    assert stored() == rows
    print('PASS child choice, ties, filters, other sorts, cancel and unchanged storage')

    cases = [
        {}, {'diff2': False}, {'gm2': 'same'},
        {'lk': {'p2': True, 'g4': True}, 'p2': 'モッチー', 'g4': 'ドラゴン'},
        {'lk': {'p1': True, 'g1': True}, 'p1': 'ライガー', 'g1': 'ゲル', 'diff2': False},
        {'sub': {'c': 'same', 'p1': 'ピクシー', 'g3': 'ゴーレム'}, 'subMode': 'ゴーレム'},
        {'sub': {}, 'subMode': RARE, 'c': 'ザン', 'x1': 0, 'x2': 0, 'xt': -0.04},
    ]
    count = 0
    for options in cases:
        for k in ('a', 'b'):
            if k == 'b' and options.get('gm2') == 'same':
                continue
            for idx in ('1', '2', '3'):
                start(options)
                tap('#ivToggle')
                tap('[data-inv-side='+k+']')
                verify_order()
                use(k, idx)
                count += 1
    print('PASS', count, 'trials against independent table arithmetic and the actual optimized result')

    start({'ex': ['ハム']}, fragment='plan')
    tap('#ph [data-hpick=a]')
    assert '対象外' in loc(key(2)+' .ivReason').inner_text()
    tap(key(2)+' [data-hput]')
    assert not state()['unit']['a']
    use('a', '1')
    tap('#res [data-hpick=b]')
    assert '使用中' in loc(key(1)+' .ivReason').inner_text()
    assert '1' not in ids()
    use('b', '7')
    # The same saved set may be applied again, with its tournament counts
    # replacing only the active side's manual overrides.
    tap('#nav [data-tab=hold]')
    tap('#ivToggle')
    tap('[data-inv-side=b]')
    assert '入れ直す' in loc(key(7)+' [data-hput]').inner_text()
    use('b', '7')
    start({'gm2': 'same'})
    tap('#ivToggle')
    tap('[data-inv-side=b]')
    assert not ids() and '自由に選ぶ' in loc(key(1)+' .ivReason').inner_text()
    tap(key(1)+' [data-hput]')
    assert not state()['unit']['b']
    tap('[data-inv-unlink]')
    assert state()['gm2'] == 'auto'
    use('b', '2')
    start({'gm2': 'same', 'lk': {'g3': True}, 'g3': 'ハム'})
    tap('#ivToggle')
    tap('[data-inv-side=a]')
    assert not ids() and '自由に選ぶ' in loc(key(1)+' .ivReason').inner_text()
    start({'ownOn': True, 'own': ['ハム'], 'ownScope': 'parent'})
    tap('#ivToggle')
    tap('[data-inv-side=b]')
    assert ids() == ['2']
    use('b', '2')
    start({'ex': data[0]})
    tap('#ivToggle')
    tap('[data-inv-side=a]')
    assert not ids()
    assert loc('#hl .ivReason').count() == len(rows)
    print('PASS plan entry, auto-count opposite side, unavailable, used, shared, owned and excluded sets')

    many = [dict(rows[i % 4], id=str(i), n='風の便り'+str(i)) for i in range(70)]
    start(inventory=many)
    tap('#ivToggle')
    tap('[data-inv-side=a]')
    assert len(ids()) == 24
    tap('[data-uxmore]')
    tap('[data-uxmore]')
    assert len(ids()) == len(many)
    verify_order()
    for width, height in [(320, 568), (390, 844), (430, 932), (768, 1024)]:
        page.set_viewport_size(dict(width=width, height=height))
        if width == 320:
            previous = ids()
            tap('[data-inv-order]')
            assert ids() == previous[::-1][:24]
            tap('#hsob')
            tap('#hsdb')
            assert loc('#hsdb').is_hidden() and ids() == previous[:24]
        loc('#hl summary').first.tap()
        capture(str(width))
        loc('#hl summary').first.tap()
    assert not errors, errors
    print('PASS pagination and mobile layout at 320, 390, 430 and 768 px')
    page.close()


def book_checks(browser, root, out, scale, width, height):
    """Navigate through the actual child dictionary, including a non-standard sub."""
    page, errors = local_page(browser, root, width, height, scale)
    page.goto(URL)
    state = lambda: page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    tap = lambda selector: page.locator(selector).tap()
    data = source_data((root/'index.html').read_text())

    def capture(label):
        assert not errors, errors
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        clipped = page.evaluate("""()=>[...document.querySelectorAll(
          '.bookChild,#monsterBook,.bookOption,.bookChild .bookStats,.ivRow,.ivDetail,.ivHead,#ivReport')]
          .filter(e=>e.getClientRects().length && e.scrollWidth>e.clientWidth+1)
          .map(e=>[e.className,e.scrollWidth,e.clientWidth])""")
        assert not clipped, (label, width, clipped)
        if out:
            page.screenshot(path=out/f'inventory-book-{width}-{book}-{label}.png', animations='disabled')

    choices = [('2180', 'エーデルロート', 'プラント', RARE, 'a'),
               ('0909', 'ライガー', 'ライガー', 'ライガー', 'b')]
    for book, name, main, sub, k in choices:
        rows = sets()
        # Include each member role, one incomplete set and an unrelated terrain.
        for idx, member in ((0, 0), (1, 1), (2, 2), (4, 1)):
            rows[idx]['m'][member]['fx'] = [dict(n='火山適性', s=3)]
        rows[3]['m'][2]['fx'] = [dict(n='雪山適性', s=1)]
        prefs = dict(v3=1, step=1, hfs='gm', hsrt='pw', hsr=True,
                     fxFilters=['雪山適性'], hf=[TOURS[1]], subMode='same',
                     sub={'p1': 'ハム', 'g3': 'ハム'}, x1=0.75, xt=-0.25)
        page.evaluate("""([prefs, rows])=>{
            localStorage.clear();
            localStorage.lmf_aisho_v1=JSON.stringify(prefs);
            localStorage.lmf_hiden_v1=JSON.stringify(rows);
        }""", [prefs, rows])
        page.goto(URL+'?choice='+book+'#plan')
        if out:
            page.add_style_tag(content='*{-webkit-tap-highlight-color:transparent!important}')
        tap('[data-book-open=child]')
        page.locator('#bookQuery').fill(name)
        capture('lookup')
        tap('#monsterBook .bookOption[data-book-id="'+book+'"]')
        assert state()['c'] == main and state()['sub']['c'] == sub and state()['bookChild'] == book
        if k == 'b':
            tap('#plan [data-act=p2]')
        tap('.bookChild summary')
        button = '.bookChild [data-book-filter="4"]'
        assert '火山' in page.locator(button).inner_text()
        # All nine options can be tapped without scrolling past either sticky bar.
        page.wait_for_function("""()=>[...document.querySelectorAll('.bookChild [data-book-filter]')]
            .filter(b=>{const r=b.getBoundingClientRect();
                return b.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))}).length===9""",
            timeout=3000)
        capture('child')
        tap(button)
        initial = state()
        assert initial['pick'] == k and initial['c'] == main and initial['sub']['c'] == sub
        assert initial['fxFilters'] == ['火山適性'] and initial['hfs'] == 'any' and initial['hf'] == []
        assert '合算' in page.locator('#hsob').inner_text()
        assert '両親合算' in page.locator('#hsob').get_attribute('aria-label')
        eligible = page.locator('#hl [data-inv-total]')
        ids = eligible.evaluate_all('rs=>rs.map(x=>x.dataset.invRef)')
        scores = eligible.evaluate_all('rs=>rs.map(x=>+x.dataset.invTotal)')
        assert set(ids) == set('123') and scores == sorted(scores, reverse=True), (ids, scores)
        assert '順位なし' in page.locator('#hl [data-inv-ref="5"]').inner_text()
        assert '雪山適性' not in page.locator('#hl').inner_text()
        assert page.locator('#hl .ivRow').count() == 4
        assert eligible.first.locator('[data-hput]').evaluate("""el=>{
            const r=el.getBoundingClientRect();
            return r.top>=0 && r.bottom<=document.querySelector('#nav').getBoundingClientRect().top
        }"""), ('first ranked set below the fold',width,book)
        capture('rank')
        if out:
            page.locator('#activeFilters').evaluate('e=>window.scrollBy(0,e.getBoundingClientRect().top-78)')
            capture('shortlist')
        tap('[data-hpickx]')
        assert state()['bookChild'] == book
        if not page.locator(button).is_visible():
            tap('.bookChild summary')
        tap(button)
        el = eligible.first
        own = float(el.get_attribute('data-inv-own'))
        total = float(el.get_attribute('data-inv-total'))
        expected = el.locator('.ivScore b').inner_text()
        idx = el.get_attribute('data-inv-ref')
        assert idx == ids[0]
        if out:
            el.locator('summary').tap()
            page.locator('#ivReport').evaluate('e=>window.scrollBy(0,e.getBoundingClientRect().top-78)')
            capture('detail')
        el.locator('[data-hput]').tap()
        now = state()
        check_points(data, now, k, rows[int(idx)-1], total, own)
        assert now['bookChild'] == book and now['c'] == main and now['sub']['c'] == sub
        tap('#actb [data-opt]')
        tap('[data-combo-pick="0"]')
        assert page.locator('#res .agNowBadge strong').inner_text() == expected
        assert rows == page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)')
        capture('result')
        tap('#hd [data-step="1"]')
        tap('[data-book-open=child]')
        page.locator('#bookQuery').fill('ピクシー')
        tap('#monsterBook .bookOption[data-book-id="0101"]')
        assert state()['c']=='ピクシー'
        tap('#toast [data-toast]')
        restored=state()
        assert restored['bookChild']==book and restored['c']==main and restored['sub']['c']==sub
        tap('#hd [data-step="2"]')
        assert page.locator('.bookChild summary').is_visible()
        assert name in page.locator('.bookChild summary').inner_text()
        print('PASS dictionary', width, name, k, scores, '=>', expected)

    # A hand-picked pair can legitimately disagree while the 'same grandparents'
    # switch stays on. A row applies its advertised replacement to both slots.
    rows = sets()
    for u in rows:
        u.pop('sub', None)
    prefs = dict(v3=1,c='ピクシー',subMode=RARE,sub={},diff=False,step=2,x1=1.25,xt=-.75)
    page.evaluate('''([prefs,rows])=>{
        localStorage.clear();
        localStorage.lmf_hiden_v1=JSON.stringify(rows);
        localStorage.lmf_aisho_v1=JSON.stringify(prefs);
    }''',[prefs,rows])
    page.goto(URL+'?linked=1#plan')
    for k,idx in [('a','1'),('b','2')]:
        if k=='b':
            tap('#plan [data-act=p2]')
        tap('#ph [data-hpick='+k+']')
        visible_rank(page)
        tap(f'#hl [data-inv-ref="{idx}"] [data-hput]')
    before=state()
    assert not before['diff'] and before['g1']=='ピクシー' and before['g2']=='ゲル'
    tap('#plan [data-act=g1]')
    page.locator('#pick [data-aff-find]').fill('ピクシー')
    sel='#lg [data-g=ピクシー]'
    assert 'on' not in page.locator(sel).get_attribute('class').split()
    planned=page.locator(sel+' .scoreLine').inner_text().splitlines()[0]
    tap(sel)
    assert state()['g1']==state()['g2']=='ピクシー'
    tap('#hd [data-step="3"]')
    assert planned.startswith(page.locator('#res .agNowBadge strong').inner_text())
    tap('#nav [data-tab=rev]')
    tap('#ph [data-pickset]')
    tap('#ph [data-copy-plan]')
    tap('#hd [data-step="2"]')
    ex=state()
    _,_,stars=source_data((root/'index.html').read_text())
    gain=(int(ex['a3'])+int(ex['b3']))*12.5+(int(ex['a2'])+int(ex['b2']))*5+stars[int(ex['an'])+int(ex['bn'])-1]
    ranked=page.locator('#rvkw [data-rvc]').evaluate_all('''rows=>rows.map(r=>[
     r.querySelector('.s').textContent,r.querySelector('.scoreLine').textContent])''')
    assert len(ranked)==34
    for caption,score in ranked:
        base=float(caption.removeprefix('元の相性 '))
        assert base+gain==float(re.search(r'[0-9.]+',score).group(0)),(caption,score,gain)
    assert rows == page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)')
    assert not errors,errors
    print('PASS linked replacement; reverse ranking before/after for 34 children with all-rare sub and corrections', width)
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--site', default=ROOT, type=Path)
    parser.add_argument('--screens', type=Path)
    parser.add_argument('--book-only', action='store_true', help='Only run dictionary-to-inventory cases')
    parser.add_argument('--scale', type=float, default=1, help='Device scale factor for guide screenshots')
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args = parser.parse_args()
    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        if not args.book_only:
            checks(browser, args.site.resolve(), args.screens, args.scale)
        for width, height in [(390, 844), (320, 568), (430, 932), (768, 1024)]:
            book_checks(browser, args.site.resolve(), args.screens, args.scale, width, height)
        browser.close()
