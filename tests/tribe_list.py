"""モン類を選ぶと、その全員か、選んだ子（押した順に優先）と相性がいい親と祖父母の候補が並ぶ画面を見る。

点は画面の計算を使わず、score_rules の表から数え直して比べる。
python tests/tribe_list.py [--engine webkit] [--width 390] [--out 空のフォルダー]
"""
import argparse
import re
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, sample, serve
from score_rules import RANKS, Rules

SIZES = {320: 568, 360: 740, 375: 667, 390: 844, 430: 932}
KINDS = {'魔族': 6, '幻霊': 6, '獣族': 6, '無機': 5, '怪物': 6, '創造': 5}
ORDERS = {'both': lambda s: min(s)*len(s)+sum(s), 'low': min, 'mean': sum}

LOOK = """d=>{
  const bad=[],box=e=>{const r=document.createRange();r.selectNodeContents(e);return r.getBoundingClientRect()};
  const rows=d.querySelector('#tribeRows');
  if(rows.scrollWidth>rows.clientWidth+1)bad.push('横にはみ出す');
  for(const b of d.querySelectorAll('.comboMember b,.comboMember small,.tribeStats small,.tribeStats strong,#tribeRows .tribeKids b,#tribeKinds button,.tribeStats>b,#tribeWho,#tribeSortOne span,#tribePick small,#tribePick .again span,.tribeMore b,.tribeMore>span,.few>button>span:not(.affMark),.more')){
    const t=box(b),host=b.closest('.comboSide,.tribeKids button,.tribeStats>span,#tribeKinds button,.tribeStats,.tribeWho,#tribeSortOne,#tribePick button,.tribeMore').getBoundingClientRect();
    if(t.left<host.left-.5||t.right>host.right+.5)bad.push('枠から出る '+b.textContent+' '+(t.right-host.right).toFixed(1));
    if(b.tagName==='B'&&b.getClientRects().length>1)bad.push('割れる '+b.textContent)
  }
  for(const b of d.querySelectorAll('#tribePick button')){
    const r=b.getBoundingClientRect(),i=(b.querySelector('img')?.getBoundingClientRect())||box(b);
    if(r.height<44||r.width<40)bad.push('選ぶ所が小さい '+r.width+'x'+r.height);
    const no=b.querySelector('i')?.getBoundingClientRect();
    if(no&&(no.left<r.left||no.top<r.top||no.width<15))bad.push('優先の番号が見えない '+b.getAttribute('aria-label'));
    if(i.left<r.left||i.right>r.right||i.top<r.top||i.bottom>r.bottom)bad.push('選ぶ顔がはみ出す '+b.textContent)
  }
  for(const b of rows.querySelectorAll('.few>button')){const c=[...b.children].filter(e=>!e.matches('.affMark,i')).map(e=>e.getBoundingClientRect());if(c.some((r,i)=>i&&r.left<c[i-1].right))bad.push('字が重なる '+b.textContent)}
  for(const b of d.querySelectorAll('.again')){const r=b.getBoundingClientRect(),h=b.parentNode.getBoundingClientRect();if(r.bottom>h.bottom+.5||r.right>h.right+.5)bad.push('選び直すが隠れる')}
  for(const b of d.querySelectorAll('#tribeKinds button'))if(b.offsetWidth<40||b.offsetHeight<44)bad.push('モン類が小さい '+b.offsetWidth);
  for(const b of rows.querySelectorAll('.tribeKids button:not(.more)')){
    const r=b.getBoundingClientRect(),i=b.querySelector('img').getBoundingClientRect(),m=b.querySelector('.affMark').getBoundingClientRect(),n=box(b.querySelector('b'));
    if(r.height<44||r.width<40)bad.push('押す所が小さい '+r.width+'x'+r.height);
    if(!b.closest('.few')&&n.top<i.bottom-2)bad.push('点が顔に重なる '+b.textContent);
    if(m.right>r.right+.5||m.top<r.top-.5)bad.push('記号がはみ出す');
    const no=b.querySelector('i')?.getBoundingClientRect();
    if(no&&(no.right>m.left+.5||!b.closest('.few')&&no.bottom>n.top+.5))bad.push('優先の番号が重なる '+b.textContent)
  }
  return bad
}"""


def members(html):
    """図鑑の行から、モン類ごとの血統。"""
    found = {}
    for main, kind in re.findall(r'^ \["\d+","[^"]*","([^"]+)","[^"]*","([^"]+)",', html, re.M):
        found.setdefault(main, set()).add(kind)
    assert all(len(v) == 1 for v in found.values()), found
    return {kind: [n for n, v in found.items() if kind in v] for kind in KINDS}


def answers(rules, kids, key, ties=lambda s: (min(s), sum(s))):
    """親の組ごとに一番よい祖父母を入れて、高い順。祖父と祖母は同じ血統、サブはレア。"""
    halves = {}
    for p in rules.names:
        kept = []
        for v, g in sorted((([rules.side(c, p, g, g) for c in kids], g) for g in rules.names), key=lambda x: -sum(x[0])):
            if not any(all(a >= b for a, b in zip(u, v)) for u, _ in kept):
                kept.append((v, g))
        halves[p] = kept
    rows = []
    for i, p in enumerate(rules.names):
        for q in rules.names[i:]:
            pair = max(rules.w(p, q), rules.w(q, p)) + 32
            rows.append(max((key(s), *ties(s)) for a, _ in halves[p] for b, _ in halves[q]
                            for s in [[x+y+pair for x, y in zip(a, b)]]))
    return sorted(rows, reverse=True)


def check(browser, url, width, out, rules, kinds):
    engine = browser.browser_type.name
    p = browser.new_page(viewport=dict(width=width, height=SIZES[width]), is_mobile=True, has_touch=True,
                         reduced_motion='reduce', locale='ja-JP', device_scale_factor=2)
    p.set_default_timeout(8000)
    errors, tag, loc = [], f'{engine}-{width}', p.locator
    p.on('pageerror', lambda e: errors.append(str(e)))
    state = lambda: p.evaluate('JSON.parse(localStorage.lmf_aisho_v1||"null")')

    def shot(name, **o):
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), (tag, name)
        if out:
            out.mkdir(parents=True, exist_ok=True)
            p.screenshot(path=out/f'{tag}-{name}.png', **o)

    look = lambda: loc('#tribeDialog').evaluate(LOOK)

    # 1) 登録が無い人のホーム。足したボタンの字が1行で、ほかのボタンと同じ並び。
    p.goto(url)
    door = loc('#home [data-tribe-open]')
    expect(door).to_be_visible()
    shot('home-empty')
    assert door.evaluate("""e=>{
      const lines=x=>{const r=document.createRange();r.selectNodeContents(x);return new Set([...r.getClientRects()].map(b=>Math.round(b.top))).size};
      const box=e.getBoundingClientRect();
      return [...e.querySelectorAll('.hct b,.hct span')].every(x=>lines(x)===1&&x.scrollWidth<=x.clientWidth+1)&&box.left>=0&&box.right<=innerWidth
    }"""), tag
    p.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)', sample(29))
    p.goto(url+'?home=1')
    expect(loc('#home .hcnt')).to_have_text('29セット')
    shot('home')
    shot('home-full', full_page=True)

    # 2) 候補。最初から10件並び、モン類を替えるとその類の子になる。
    door.tap()
    rows, kid = loc('.tribeRow'), loc('.tribeRow').first.locator('.tribeKids button')
    expect(rows).to_have_count(10)
    shot('list')
    numbers = lambda: loc('#tribePick').evaluate("""e=>{
      const at=(q,name)=>Object.fromEntries([...document.querySelectorAll(q)].filter(b=>b.querySelector('i')).map(b=>[name(b),b.querySelector('i').textContent]));
      const top=at('#tribePick button',b=>b.dataset.tribeKid),low=at('.tribeRow:first-child .tribeKids button',b=>b.getAttribute('aria-label').split(' ')[0]);
      if(JSON.stringify(Object.entries(top).sort())!==JSON.stringify(Object.entries(low).sort()))throw Error('上の番号と候補の番号が違う');
      return top}""")
    names = lambda: [b.split(' ')[0] for b in kid.evaluate_all('b=>b.map(x=>x.getAttribute("aria-label"))')]
    for kind, size in KINDS.items():
        loc(f'[data-tribe={kind}]').tap()
        expect(loc('#tribeKinds [aria-pressed=true]')).to_have_text(kind)
        expect(kid).to_have_count(size)
        # その類の全員と、1体ずつの顔。選ぶと、候補のその子に枠が付く。
        expect(loc('#tribePick button')).to_have_count(size+1)
        expect(loc('#tribeWho')).to_have_text('押した順に優先1・2・3')
        assert loc('#tribePick button').evaluate_all('b=>b.map(x=>x.getAttribute("aria-label")||x.textContent)') == ['全員', *names()]
        assert sorted(names()) == sorted(kinds[kind])
        by_name = sorted(kinds[kind], key=len, reverse=True)
        for picks in ([], by_name[:1], by_name[:2], by_name[:3], by_name):
            for who in picks[len(picks)-1:] if len(picks) < 4 else picks[3:]:
                loc(f'#tribePick [data-tribe-kid={who}]').tap()
            if picks:
                expect(loc('#tribeSortOne')).to_be_visible()
                expect(loc('.tribeRow').first.locator('.tribeKids .one')).to_have_count(len(picks))
                assert numbers() == {who: str(n) for n, who in enumerate(picks, 1)}
                assert loc('.tribeKids .low').count() == 0
            fits = look()
            assert not fits, (tag, kind, picks, fits[:6])
            if width == 390 and len(picks) == 1:
                shot('one-'+str(list(KINDS).index(kind)))
        # もう一度押すと外れて、後ろの番号が詰まる。「全員」で全部外れる。
        loc(f'#tribePick [data-tribe-kid={by_name[0]}]').tap()
        assert numbers() == {who: str(n) for n, who in enumerate(by_name[1:], 1)}
        loc('#tribePick [data-tribe-kid=""]').tap()
        assert numbers() == {}
        expect(loc('#tribeSort')).to_be_visible()
        if width == 390:
            shot('kind-'+str(list(KINDS).index(kind)))

    # ホームから開いた時も、端末の「戻る」と「閉じる」でホームに残る。
    p.go_back()
    expect(loc('#tribeDialog')).not_to_be_visible()
    expect(door).to_be_visible()
    door.tap()
    loc('[data-tribe-close]').tap()
    expect(loc('#tribeDialog')).not_to_be_visible()
    p.wait_for_function('history.state.level===0')
    expect(door).to_be_visible()
    door.tap()
    expect(rows).to_have_count(10)
    expect(loc('#tribeKinds [aria-pressed=true]')).to_have_text('創造')

    best = {}
    if width == 390:
        # 3) 点と並びを、表から数え直した答えと比べる。
        loc('#tribeCount').select_option('30')
        for kind, kids in kinds.items():
            loc(f'[data-tribe={kind}]').tap()
            for order, key in ORDERS.items():
                loc('#tribeSort').select_option(order)
                expect(rows).to_have_count(30)
                seen = rows.evaluate_all("""rs=>rs.map(r=>({
                  names:[...r.querySelectorAll('.comboMember b')].map(b=>b.textContent),
                  kids:[...r.querySelectorAll('.tribeKids button')].map(b=>[b.getAttribute('aria-label').split(' '),b.querySelector('b').textContent,b.className]),
                  stats:[...r.querySelectorAll('.tribeStats strong')].map(b=>b.textContent)}))""")
                want = answers(rules, kids, key)[:30]
                for row, answer in zip(seen, want):
                    p1, g, p2, h = row['names']
                    scores = {label[0]: float(label[1]) for label, _, _ in row['kids']}
                    assert set(scores) == set(kids), (kind, scores)
                    values = list(scores.values())
                    for (name, _, mark, *_), text, style in row['kids']:
                        assert scores[name] == rules.total(name, (p1, g, g, p2, h, h)), (kind, order, name, row)
                        assert mark == rules.mark('j2', scores[name]).replace('王冠', '👑') and f'{scores[name]:g}' == text
                        assert (style == 'low') == (scores[name] == min(values))
                    assert (key(values), min(values), sum(values)) == answer, (kind, order, row, answer)
                    assert row['stats'][0].startswith(f'{min(values):g}') and row['stats'][1] == f'{round(sum(values)/len(values)*10+1e-9)/10:g}'
                    rank = RANKS.index(rules.mark('j2', min(values)))
                    assert row['stats'][2] == f"あと{rules.marks['j2'][rank]-min(values):g}", row
                assert len({frozenset((r['names'][0], r['names'][2])) for r in seen}) == 30

            # 1体を選ぶと、その子の点が高い順。同じ点なら、全員の平均が高い方が上。
            for who in kids:
                loc('#tribePick [data-tribe-kid=""]').tap()
                loc(f'#tribePick [data-tribe-kid={who}]').tap()
                expect(loc('#tribeWho')).to_contain_text(who)
                expect(rows).to_have_count(30)
                seen = rows.evaluate_all("""rs=>rs.map(r=>({
                  names:[...r.querySelectorAll('.comboMember b')].map(b=>b.textContent),
                  kids:[...r.querySelectorAll('.tribeKids button')].map(b=>[b.getAttribute('aria-label').split(' '),b.className]),
                  stats:[...r.querySelectorAll('.tribeStats strong')].map(b=>b.textContent)}))""")
                at = kids.index(who)
                for row, answer in zip(seen, answers(rules, kids, lambda s: s[at], lambda s: (sum(s), min(s)))):
                    p1, g, p2, h = row['names']
                    scores = {label[0]: float(label[1]) for label, _ in row['kids']}
                    assert all(v == rules.total(c, (p1, g, g, p2, h, h)) for c, v in scores.items()), (who, row)
                    values = list(scores.values())
                    assert (scores[who], sum(values), min(values)) == answer, (who, row, answer)
                    assert [label[0] for label, style in row['kids'] if style] == [who]
                    rank = RANKS.index(rules.mark('j2', scores[who]))
                    assert row['stats'][0].startswith(f'{scores[who]:g}') and row['stats'][1] == f"あと{rules.marks['j2'][rank]-scores[who]:g}"
                    assert row['stats'][2] == f'{round(sum(values)/len(values)*10+1e-9)/10:g}'
                # 2体目、3体目を足すと、優先1を一番重く、次からは半分ずつにした順。
                if at < 2:
                    order = [who, *[k for k in kids if k != who][::-1]][:3]
                    for size in (2, 3):
                        loc(f'#tribePick [data-tribe-kid={order[size-1]}]').tap()
                        expect(loc('.tribeRow').first.locator('.tribeKids .one')).to_have_count(size)
                        place = [kids.index(k) for k in order[:size]]
                        want = answers(rules, kids, lambda s: sum(s[k]*2**(size-1-n) for n, k in enumerate(place)), lambda s: (sum(s), min(s)))
                        labels = rows.evaluate_all("rs=>rs.map(r=>[...r.querySelectorAll('.tribeKids button')].map(b=>b.getAttribute('aria-label').split(' ')))")
                        for row, answer in zip(labels, want):
                            points = [float(dict((x[0], x[1]) for x in row)[k]) for k in kids]
                            assert (sum(points[k]*2**(size-1-n) for n, k in enumerate(place)), sum(points), min(points)) == answer, (order[:size], row, answer)
                best[who] = [dict((label[0], label[1]) for label, _ in row['kids'])[who] for row in seen]
        assert len(best) == 34

        # 「全部おまかせ」で同じ子を選んだ時と、1位から30位までの点が同じ。
        loc('[data-tribe-close]').tap()
        p.wait_for_function('history.state.level===0')
        for i, who in enumerate(max(kids, key=len) for kids in kinds.values()):
            p.evaluate('localStorage.removeItem("lmf_aisho_v1")')
            p.goto(url+f'?same={i}#plan')
            loc(f'#lc [data-c={who}]').tap()
            loc('[data-opt=all]').first.tap()
            loc('#comboCount').select_option('30')
            expect(loc('.comboRow')).to_have_count(30)
            assert [t.rstrip('×△○◎☆👑') for t in loc('.comboScore strong').all_text_contents()] == best[who], who
            loc('[data-combo-close]').tap()
        p.evaluate('localStorage.removeItem("lmf_aisho_v1")')
        p.goto(url+'?same=end')
        door.tap()

    # 4) 子を押すと結果が開き、候補にも前の選択にも戻れる。手持ちは変わらない。
    held = p.evaluate('localStorage.lmf_hiden_v1')
    loc('[data-tribe-close]').tap()
    p.wait_for_function('history.state.level===0')
    p.goto(url+'?plan=1#plan')
    loc('#lc [data-c=ドラゴン]').tap()
    loc('#l1 [data-n=ハム]').tap()
    p.evaluate("""()=>{const s=JSON.parse(localStorage.lmf_aisho_v1);s.sub={c:'same'};s.subMode='same';localStorage.lmf_aisho_v1=JSON.stringify(s)}""")
    p.reload()
    before = state()
    loc('#nav [data-tab=home]').tap()
    door.tap()
    loc('[data-tribe=獣族]').tap()
    loc('#tribeSort').select_option('low')
    third = rows.nth(2)
    third.scroll_into_view_if_needed()
    chosen = third.locator('.comboMember b').all_text_contents()
    button = third.locator('.tribeKids button').nth(3)
    name, score, mark = button.get_attribute('aria-label').split(' ')[:3]
    at = loc('#tribeRows').evaluate('e=>e.scrollTop')
    button.tap()
    expect(loc('#tribeDialog')).not_to_be_visible()
    expect(loc('#res .agNowBadge strong')).to_have_text(score)
    now = state()
    assert now['c'] == name and [now[k] for k in ('p1', 'g1', 'g2', 'p2', 'g3', 'g4')] == [chosen[0], chosen[1], chosen[1], chosen[2], chosen[3], chosen[3]]
    assert float(score) == rules.total(name, tuple(now[k] for k in ('p1', 'g1', 'g2', 'p2', 'g3', 'g4')))
    shot('result')
    loc('[data-result-back]').tap()
    expect(loc('#tribeKinds [aria-pressed=true]')).to_have_text('獣族')
    expect(loc('#tribeSort')).to_have_value('low')
    assert abs(loc('#tribeRows').evaluate('e=>e.scrollTop')-at) < 2, tag
    # 1体を選んで結果を開いても、戻ると選んだまま。上の顔は選ぶだけで、結果は開かない。
    loc('#tribePick [data-tribe-kid=ハム]').tap()
    expect(loc('#tribeDialog')).to_be_visible()
    shot('one')
    loc('#tribePick [data-tribe-kid=ケンタウロス]').tap()
    expect(loc('#tribeWho')).to_have_text('ハム ＞ ケンタウロス')
    shot('two')
    loc('#tribePick [data-tribe-kid=キュービ]').tap()
    shot('three')
    loc('#tribePick [data-tribe-kid=キュービ]').tap()
    top = rows.first.locator('.tribeKids .one').nth(1)
    points = top.get_attribute('aria-label').split(' ')[1]
    top.tap()
    expect(loc('#res .agNowBadge strong')).to_have_text(points)
    assert state()['c'] == 'ハム'
    loc('[data-result-back]').tap()
    expect(loc('#tribeWho')).to_have_text('ハム ＞ ケンタウロス')
    expect(loc('#tribeSortOne')).to_have_text('並べ替え優先の高い子を重くした順')
    loc('#tribePick [data-tribe-kid=""]').tap()
    expect(loc('#tribeSort')).to_have_value('low')
    loc('[data-tribe-close]').tap()
    loc('#affResultUndo button').tap()
    loc('#nav [data-tab=home]').tap()
    door.tap()
    loc('[data-tribe=獣族]').tap()
    loc('#tribeSort').select_option('low')
    third.locator('.tribeKids button').nth(3).tap()
    expect(loc('#res .agNowBadge strong')).to_have_text(score)
    loc('[data-result-back]').tap()
    # 端末の「戻る」では、候補だけが閉じる。
    p.go_back()
    expect(loc('#tribeDialog')).not_to_be_visible()
    expect(loc('#res .agNowBadge strong')).to_have_text(score)
    loc('#affResultUndo button').tap() if loc('#affResultUndo button').is_visible() else None
    after = state()
    if after['c'] != name:
        for k in ('c', 'p1', 'lk', 'sub', 'subMode', 'step'):
            assert after[k] == before[k], (tag, k, after[k], before[k])
    assert p.evaluate('localStorage.lmf_hiden_v1') == held
    # 5) 除いた血統は、親にも祖父母にも出ない。
    p.evaluate("""()=>{const s=JSON.parse(localStorage.lmf_aisho_v1);s.ex=['キジン','ジョーカー','ハム'];s.exs='all';localStorage.lmf_aisho_v1=JSON.stringify(s)}""")
    p.reload()
    loc('#nav [data-tab=home]').tap()
    door.tap()
    expect(loc('#tribeHint')).to_contain_text('絞り込み中の血統だけで')
    assert not {'キジン', 'ジョーカー', 'ハム'} & set(loc('.tribeRow .comboMember b').all_text_contents())
    assert not errors, errors
    p.close()
    print(tag, 'OK', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--engine', choices=['chromium', 'webkit'])
    parser.add_argument('--width', type=int, choices=SIZES)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    html = (ROOT/'index.html').read_text(encoding='utf-8')
    rules, kinds = Rules(html), members(html)
    assert {k: len(v) for k, v in kinds.items()} == KINDS and sorted(sum(kinds.values(), [])) == sorted(rules.names)
    server, url = serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in [args.engine] if args.engine else ['chromium', 'webkit']:
                browser = pw[engine].launch(executable_path=shutil.which(engine) if engine == 'chromium' else None)
                for width in [args.width] if args.width else SIZES:
                    check(browser, url, width, args.out, rules, kinds)
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
