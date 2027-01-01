"""「自由」で好きな子を選び、その子たちに幅広い候補と、同じ組み合わせで高くなるほかの子を見る。

点は画面の計算を使わず、score_rules の表から数え直して比べる。
python tests/tribe_free.py [--engine webkit] [--width 390] [--out 空のフォルダー]
"""
import argparse
import re
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, sample, serve
from score_rules import RANKS, Rules
from tribe_list import KINDS, LOOK, ORDERS, SIZES, answers, members

# 選ぶ所。34体と類の名前が、動かさずに全部見えて、押せる大きさ。
CHOOSE = """d=>{
  const bad=[],all=d.querySelector('#tribeAll'),box=d.getBoundingClientRect(),inside=e=>{const r=e.getBoundingClientRect();return r.left>=box.left-.5&&r.right<=box.right+.5&&r.bottom<=box.bottom+.5};
  const words=e=>{const r=document.createRange();r.selectNodeContents(e);return r.getBoundingClientRect()};
  if(all.scrollWidth>all.clientWidth+1)bad.push('横にはみ出す');
  const grid=d.querySelector('#tribeGrid').getBoundingClientRect(),room=all.getBoundingClientRect();
  if(grid.height>room.height+.5)bad.push('34体が1画面に入らない '+grid.height+'>'+room.height);
  for(const b of d.querySelectorAll('#tribeKinds button,#tribeChoose button')){
    const r=b.getBoundingClientRect(),t=words(b.querySelector('b')||b);
    if(r.width<40||r.height<40)bad.push('小さい '+(b.ariaLabel||b.textContent)+' '+r.width.toFixed(1)+'x'+r.height.toFixed(1));
    if(t.left<r.left-.5||t.right>r.right+.5)bad.push('枠から出る '+b.textContent);
    if(!b.closest('#tribeMates')&&!inside(b))bad.push('窓から出る '+b.textContent);
    const i=b.querySelector('i')?.getBoundingClientRect(),m=b.querySelector('.affMark')?.getBoundingClientRect();
    if(i&&m&&i.right>m.left+.5)bad.push('印が重なる '+b.ariaLabel)
  }
  for(const p of d.querySelectorAll('#tribeChoose p>*')){const r=p.getBoundingClientRect();if(!p.closest('#tribeMates')&&!inside(p)||p.offsetHeight>parseFloat(getComputedStyle(p).lineHeight||24)*1.6||p.getClientRects().length>1)bad.push('字が割れる '+p.textContent)}
  return bad
}"""


def check(browser, url, width, out, rules, kinds):
    engine = browser.browser_type.name
    p = browser.new_page(viewport=dict(width=width, height=SIZES[width]), is_mobile=True, has_touch=True,
                         reduced_motion='reduce', locale='ja-JP', device_scale_factor=2)
    p.set_default_timeout(8000)
    errors, tag, loc = [], f'{engine}-{width}', p.locator
    p.on('pageerror', lambda e: errors.append(str(e)))
    state = lambda: p.evaluate('JSON.parse(localStorage.lmf_aisho_v1||"null")')
    mark = lambda v: rules.mark('j2', v).replace('王冠', '👑')
    names = rules.names

    def shot(name):
        if out:
            out.mkdir(parents=True, exist_ok=True)
            p.screenshot(path=out/f'{tag}-{name}.png')

    def fits(script, name):
        bad = loc('#tribeDialog').evaluate(script)
        assert not bad, (tag, name, bad[:8])

    def choose(kids):
        """選ぶ所を開き、今の選択を全部外してから、kids を順に選んで探す。"""
        if not loc('#tribeChoose').is_visible():
            loc('[data-tribe=自由]').tap()
        if not loc('#tribeChoose').is_visible():
            loc('[data-tribe-again]').tap()
        if loc('[data-tribe-clear]').is_enabled():
            loc('[data-tribe-clear]').tap()
        left = list(kids)
        for kind, group in kinds.items():
            if all(k in left for k in group):
                loc(f'[data-tribe-whole={kind}]').tap()
                left = [k for k in left if k not in group]
        for k in left:
            loc(f'[data-tribe-take={k}]').tap()
        expect(loc('[data-tribe-go]')).to_have_text(f'{len(kids)}体で探す')

    def read():
        return loc('.tribeRow').evaluate_all("""rs=>rs.map(r=>({
          names:[...r.querySelectorAll('.comboMember b')].map(b=>b.textContent),
          kids:[...r.querySelectorAll('.tribeKids:not(.mates) [data-tribe-pick]')].map(b=>b.getAttribute('aria-label').split(' ')),
          mates:[...r.querySelectorAll('.mates [data-tribe-add]')].map(b=>b.getAttribute('aria-label').split(' ')),
          more:[...r.querySelectorAll('.more')].map(b=>b.textContent),
          note:r.querySelector('.tribeMore b')?.textContent||'',
          stats:[...r.querySelectorAll('.tribeStats small')].map(b=>b.textContent)}))""")

    p.goto(url)
    p.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)', sample(3))
    p.goto(url+'?free=1')
    held = p.evaluate('localStorage.lmf_hiden_v1')
    door, rows = loc('#home [data-tribe-open]'), loc('.tribeRow')
    door.tap()
    # モン類を選んだ時は、今までと同じ。
    expect(loc('#tribeTitle')).to_have_text('モン類で探す')
    expect(rows).to_have_count(10)
    assert loc('.tribeMore').count() == 0 and not loc('#tribeChoose').is_visible()

    # 1) 選ぶ所。何も選ばないうちは探せない。
    loc('[data-tribe=自由]').tap()
    expect(loc('#tribeTitle')).to_have_text('好きな子で探す')
    assert sorted(loc('[data-tribe-take]').evaluate_all('b=>b.map(x=>x.dataset.tribeTake)')) == sorted(names)
    expect(loc('[data-tribe-go]')).to_be_disabled()
    expect(loc('#tribeMates')).not_to_be_visible()
    expect(rows.first).not_to_be_visible()
    fits(CHOOSE, '選ぶ前')
    shot('choose-0')
    picked = lambda: loc('[data-tribe-take][aria-pressed=true]').evaluate_all('b=>b.map(x=>x.dataset.tribeTake).sort()')
    for k in ('ハム', 'ドラゴン', 'ユグドラシル'):
        loc(f'[data-tribe-take={k}]').tap()
    expect(loc('#tribeChooseHint')).to_have_text('ハム・ドラゴン・ユグドラシル')
    expect(loc('#tribeMates')).not_to_have_class(re.compile('busy'))
    fits(CHOOSE, '3体')
    shot('choose-3')
    loc('[data-tribe-take=ドラゴン]').tap()
    assert picked() == sorted(['ハム', 'ユグドラシル'])
    loc('[data-tribe-whole=獣族]').tap()
    assert picked() == sorted({*kinds['獣族'], 'ハム', 'ユグドラシル'})
    expect(loc('[data-tribe-whole=獣族]')).to_have_attribute('aria-pressed', 'true')
    fits(CHOOSE, '類をまとめて')
    loc('[data-tribe-whole=獣族]').tap()
    assert picked() == ['ユグドラシル']
    loc('[data-tribe-clear]').tap()
    assert picked() == [] and state()['tribeFree'] == []

    # 2) 選んだ子と一緒に高くなる子。数字は、足した時の「おすすめ順」1位の、一番低い子の点。
    def mates():
        expect(loc('#tribeMates')).not_to_have_class(re.compile('busy'))
        return [(x[0], float(x[1]), x[2]) for x in loc('[data-tribe-mate]').evaluate_all('b=>b.map(x=>x.getAttribute("aria-label").split(" "))')]

    for group in (['ハム'], ['ドラゴン', 'モノリス'], ['ナーガ', 'デュラハン', 'ハム']) if width == 390 else (['ハム'],):
        choose(group)
        shown = mates()
        assert len(shown) == 34-len(group) and not {s[0] for s in shown} & set(group)
        assert [s[1] for s in shown] == sorted((s[1] for s in shown), reverse=True)
        if width == 390:
            for name, low, symbol in shown:
                assert answers(rules, [*group, name], ORDERS['both'])[0][1] == low and mark(low) == symbol, (group, name, low)
        fits(CHOOSE, '一緒に高くなる子')
        shot(f'mate-{len(group)}')
        # 押すと選んだ子に入り、上の顔に印が付く。上の顔をもう一度押すと外れる。
        loc('[data-tribe-mate]').first.tap()
        expect(loc('[data-tribe-go]')).to_have_text(f'{len(group)+1}体で探す')
        assert picked() == sorted([*group, shown[0][0]])
        assert shown[0][0] not in {s[0] for s in mates()}
        loc(f'[data-tribe-take={shown[0][0]}]').tap()
        assert picked() == sorted(group) and mates() == shown

    # 3) 候補。選んだ子の数を変えても崩れず、点と並びは数え直した答えと同じ。
    mixed = ['ハム', 'ドラゴン', 'ユグドラシル', 'デュラハン', 'ゴースト', 'ゴーレム', 'スエゾー', 'モッチー', 'ケンタウロス', 'ヒノトリ', 'メタルナー', 'アローヘッド', 'ニャー']
    for size in (1, 2, 3, 5, 6, 7, 12, 13, 34):
        group = mixed[:size] if size < 34 else names
        choose(group)
        loc('[data-tribe-go]').tap()
        expect(rows).to_have_count(10)
        expect(loc('#tribePick [data-tribe-kid]')).to_have_count(size+(size > 1))
        fits(LOOK, f'{size}体')
        shot(f'list-{size}')
        seen = read()
        want = answers(rules, group, ORDERS['both'])[:10] if width == 390 and size < 14 else []
        for i, row in enumerate(seen):
            p1, g, p2, h = row['names']
            combo = (p1, g, g, p2, h, h)
            points = {k: rules.total(k, combo) for k in names}
            own = [points[k] for k in group]
            if want:
                assert (ORDERS['both'](own), min(own), sum(own)) == want[i], (size, i, row)
            for name, score, symbol, *_ in [*row['kids'], *row['mates']]:
                assert points[name] == float(score) and mark(points[name]) == symbol, (size, name, row)
            order = [k for k, *_ in row['kids']]
            if size <= 12:
                assert sorted(order) == sorted(group)
            else:  # 多い時は、低い子から11体と「ほか」。
                assert len(order) == 11 and [points[k] for k in order] == sorted(own)[:11]
                assert row['more'][0] == f'ほか{size-11}体'
            # 同じ組み合わせで高い、選んでいない子。
            others = sorted((points[k] for k in names if k not in group), reverse=True)
            assert [float(m[1]) for m in row['mates']] == others[:5] and not {m[0] for m in row['mates']} & set(group)
            high = sum(RANKS.index(rules.mark('j2', v)) >= RANKS.index('◎') for v in others)
            assert (f'以上が{high}体' in row['note']) == (high > 0), (size, row['note'], high)
        # 「ほか」を開くと全部、閉じると元どおり。下へ動かした量は変わらない。
        if size < 34:
            loc('[data-tribe-more=m0]').tap()
            expect(rows.first.locator('.mates [data-tribe-add]')).to_have_count(34-size)
            fits(LOOK, f'{size}体 開く')
            loc('[data-tribe-more=m0]').tap()
            expect(rows.first.locator('.mates [data-tribe-add]')).to_have_count(5)
        if size > 12:
            loc('[data-tribe-more=k0]').tap()
            expect(rows.first.locator('.tribeKids:not(.mates) [data-tribe-pick]')).to_have_count(size)
            fits(LOOK, f'{size}体 全員')
            loc('[data-tribe-more=k0]').tap()
        # 優先も、モン類の時と同じように付けられる。
        if size > 2:
            for k in group[:2]:
                loc(f'#tribePick [data-tribe-kid={k}]').tap()
            expect(loc('#tribeWho')).to_have_text(' ＞ '.join(group[:2]))
            fits(LOOK, f'{size}体 優先')
            row = read()[0]
            if size > 12:
                assert [k for k, *_ in row['kids'][:2]] == group[:2]
            loc('#tribePick [data-tribe-kid=""]').tap()

    # 4) 候補の下の子を押すと、選んだ子に入って探し直す。「戻す」で前の選び方に戻る。
    choose(['ハム'])
    loc('[data-tribe-go]').tap()
    before = read()
    name = before[0]['mates'][0][0]
    rows.first.locator('.mates [data-tribe-add]').first.tap()
    expect(loc('#tribeHint')).to_contain_text(f'{name}を足して、2体で探しました')
    assert state()['tribeFree'] == ['ハム', name]
    fits(LOOK, '足した後')
    shot('added')
    loc('[data-tribe-undo]').tap()
    assert state()['tribeFree'] == ['ハム'] and read() == before

    # 5) 結果を開いても、戻ると選んだまま。読み直しても、「元に戻す」を押しても、選んだ子は残る。
    group = ['ハム', 'ドラゴン', 'ユグドラシル']
    choose(group)
    loc('[data-tribe-go]').tap()
    loc('#tribePick [data-tribe-kid=ドラゴン]').tap()
    third = rows.nth(2)
    third.scroll_into_view_if_needed()
    button = third.locator('[data-tribe-pick]').nth(1)
    child, score = button.get_attribute('aria-label').split(' ')[:2]
    at = loc('#tribeRows').evaluate('e=>e.scrollTop')
    button.tap()
    expect(loc('#res .agNowBadge strong')).to_have_text(score)
    assert state()['c'] == child == 'ドラゴン'
    p.reload()
    loc('[data-result-back]').tap()
    expect(loc('#tribeWho')).to_have_text('ドラゴン（続けて押すと優先2）')
    assert abs(loc('#tribeRows').evaluate('e=>e.scrollTop')-at) < 2
    assert loc('#tribePick [data-tribe-kid]').evaluate_all('b=>b.slice(1).map(x=>x.dataset.tribeKid)') == group
    loc('#tribePick [data-tribe-kid=""]').tap()
    third.locator('[data-tribe-pick]').first.tap()
    loc('#affResultUndo button').tap()
    assert state()['tribeFree'] == group
    loc('#nav [data-tab=home]').tap()
    door.tap()
    # 開き直すと、前に見ていた「自由」の候補。もう一度「自由」を押すと選ぶ所。
    expect(loc('#tribeTitle')).to_have_text('好きな子で探す')
    expect(rows).to_have_count(10)
    loc('[data-tribe=自由]').tap()
    assert picked() == sorted(group)
    loc('[data-tribe=獣族]').tap()
    expect(loc('#tribeTitle')).to_have_text('モン類で探す')
    expect(loc('#tribePick button')).to_have_count(7)
    loc('[data-tribe=自由]').tap()
    expect(rows).to_have_count(10)
    p.go_back()
    expect(loc('#tribeDialog')).not_to_be_visible()
    expect(door).to_be_visible()
    assert p.evaluate('localStorage.lmf_hiden_v1') == held and not errors, errors

    # 6) 除いた血統は、親にも祖父母にも出ない。選ぶ子としては選べる。
    p.evaluate("""()=>{const s=JSON.parse(localStorage.lmf_aisho_v1);s.ex=['ライガー','ニャー'];s.exs='all';s.tribeFree=['ニャー','無い子',5,'ニャー'];localStorage.lmf_aisho_v1=JSON.stringify(s)}""")
    p.goto(url+'?free=2')
    door.tap()
    loc('[data-tribe=自由]').tap()
    expect(loc('#tribeWho')).to_have_text('ニャー')
    expect(loc('#tribeHint')).to_contain_text('絞り込み中の血統だけで')
    assert not {'ライガー', 'ニャー'} & set(loc('.tribeRow .comboMember b').all_text_contents())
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
    assert list(kinds) == list(KINDS)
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
