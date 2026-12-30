"""比較の画面で、保存した写真から読み直す・その場で足す・直す・保存する・戻す。

公開しているガイドの見本（guide/v9）だけを使う。利用者の写真と手持ちは使わない。
"""
import argparse
import json
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from mobile import ROOT, WIDTHS, serve
from saved_append import READ

STORE = 'JSON.parse(localStorage.lmf_hiden_v1)'
# 古い版で登録した時と同じ、大会2つ・★なし・適性などの記録なしの1セットにする。
OLD = """()=>{
 const all=JSON.parse(localStorage.lmf_hiden_v1),full=JSON.parse(JSON.stringify(all));
 for(const m of all[0].m){m.t=m.t.slice(0,2);delete m.dc;delete m.fx;delete m.cardOrder;m.ld=[]}
 localStorage.lmf_hiden_v1=JSON.stringify(all);return full
}"""
KEYS = """m=>{
 const kinds={間合い:['零距離適性','近距離適性','中距離適性','遠距離適性'],能力:['ライフ','ちから','かしこさ','命中','回避','丈夫さ']};
 const kind=n=>Object.keys(kinds).find(k=>kinds[k].includes(n))||(n.includes('技')?'技':'地形'),dc=m.dc||[];
 const star=(k,n)=>dc.find(e=>e.k===k&&e.n===n)?.s||0;
 return [...(m.fx||[]).map(e=>kind(e.n)+'|'+e.n+e.s),...m.t.map(n=>'大会|'+n+star('大会',n)),
  ...m.bm.map(e=>'ボスモン|'+e.n+e.s),...m.ld.map(e=>'ロード|'+e.n+e.s),
  ...dc.filter(e=>!['大会','ノーブル'].includes(e.k)).map(e=>e.k+'|'+e.n+e.s),...(m.nb?['ノーブル'+m.nb]:[])].sort()
}"""
# 文字と記号が札や帯からはみ出さず、押す所が他の物に隠れない。
LAYOUT = """()=>{
 const bad=[],over=document.querySelector('#readCard').open,dialog=document.querySelector(over?'#readCard':'#savedCompare'),box=e=>e.getBoundingClientRect(),seen=e=>e.offsetParent&&box(e).width;
 if(dialog.scrollWidth>dialog.clientWidth+1)bad.push('横にはみ出す');
 for(const e of dialog.querySelectorAll('header button,footer button,#scTabs button,.scHeading button,.cardAlt,.cardPicks button')){
  if(!seen(e))continue;const r=box(e);
  if(r.left<-1||r.right>innerWidth+1||r.bottom>innerHeight+1||r.top<-1)bad.push('画面の外 '+e.textContent);
  if(r.height<41)bad.push('低い '+e.textContent+r.height);
  if(e.scrollWidth>e.clientWidth+1)bad.push('字切れ '+e.textContent);
  const top=document.elementFromPoint(r.left+r.width/2,r.top+r.height/2);if(!e.contains(top))bad.push('隠れる '+e.textContent)
 }
 for(const e of dialog.querySelectorAll('#scFoot p,.scLeg,.scHeading span,.scShort'))if(seen(e)&&(box(e).right>innerWidth+1||parseFloat(getComputedStyle(e).fontSize)<12))bad.push('説明 '+e.textContent);
 if(over)return bad;
 const a=box(dialog.querySelector('#scBody')),foot=dialog.querySelector('#scFoot');
 if(!foot.hidden&&box(foot).top<a.bottom-1)bad.push('帯が重なる');
 return bad
}"""


def flow(p, url, out, tag):
    errors = []
    p.on('pageerror', lambda err: errors.append(str(err)))
    p.set_default_timeout(20000)
    loc = p.locator
    tap = lambda css: loc(css).first.tap()
    store = lambda: p.evaluate(STORE)
    keys = lambda i, rows=None: p.evaluate(KEYS, (rows or store())[0]['m'][i])
    foot = loc('#scFoot')
    cards = loc('#scBody .scResults .rgHCard')

    def shot(name):
        assert p.evaluate(LAYOUT) == [], (tag, name, p.evaluate(LAYOUT))
        if out:
            p.wait_for_timeout(250)
            p.screenshot(path=out/f'{tag}-{name}.png')

    def open_compare(i):
        p.goto(url+'#list')
        p.reload()
        loc('#hl [data-hopen]').first.tap()
        tap(f'#hsd [data-scompare="{i}"]')
        expect(loc('#scBody .scResultHead')).to_be_visible()

    def star(value):
        loc(f'#readCard label:has([name=star][value="{value}"])').tap()

    p.goto(url+'#home')
    with p.expect_file_chooser() as fc:
        loc('#home [data-photo-start]').first.tap()
    fc.value.set_files([ROOT/'guide/v9'/f'photo-{n}.webp' for n in 'ab'])
    loc('#recentRead').wait_for(timeout=120000)
    images = p.evaluate(READ)['images']
    # 0. 全部そろっているセットでは、読み直しを急がせる件数の差も下の帯も出さない。
    open_compare(2)
    expect(loc('#scBody .scPhoto img').first).to_be_visible()
    expect(loc('.scShort')).to_be_hidden()
    expect(foot).to_be_hidden()
    shot('0-full')
    tap('#scBody .scResults .rgHCard')
    # ★の6つは、どのブラウザでも1段に並ぶ。
    assert len(set(loc('#readCard fieldset label').evaluate_all('els=>els.map(e=>Math.round(e.getBoundingClientRect().top))'))) == 1
    tap('[data-card-cancel]')
    tap('[data-scclose]')
    full = p.evaluate(OLD)
    old = store()
    want = [keys(i, full) for i in range(3)]

    # 1. 写真の枚数と登録の件数の差が分かり、押すまでは何も変わらない。
    open_compare(0)
    before = cards.count()
    expect(loc('.scShort')).to_contain_text(f'登録は{before}件')
    expect(foot).to_be_hidden()
    shot('1-before')

    # 2. 読み直すと3体ぶんが写しに入る。保存を押すまで手持ちは変わらない。
    tap('[data-scread]')
    expect(foot).to_contain_text('読んでいます')
    expect(loc('[data-scread]')).to_be_disabled()
    expect(loc('[data-scsave]')).to_be_enabled(timeout=120000)
    shot('2-read')
    assert cards.count() == len(want[0]), (cards.count(), want[0])
    assert store() == old and p.evaluate(READ)['images'] == images
    order = cards.evaluate_all('els=>els.map(e=>e.dataset.rgkey||e.textContent)')
    spots = loc('#scBody .scSpot')
    assert spots.count() >= len(want[0])
    # 今の登録と読み直した内容を、同じ場所で切り替えて見比べる。
    tap('[data-scview=now]')
    expect(cards).to_have_count(before)
    expect(cards.first).to_be_disabled()
    shot('3-now')
    tap('[data-scview=new]')
    expect(cards).to_have_count(len(want[0]))
    # 確かめる札は、候補を見て入れる。写真の札を押しても同じ窓が開く。
    while loc('#scBody .scResults [data-scask]').count():
        tap('#scBody .scSpot[data-mark=ask]')
        expect(loc('#readCard h2')).to_have_text('写真の秘伝を確かめる')
        expect(loc('#readCard .cardSample img')).to_be_visible()
        shot('4-ask')
        tap('#readCard [type=submit]')
        expect(loc('#readCard')).to_be_hidden()
    assert store() == old

    # 3. 閉じる前に確かめ、続けるとそのまま残る。端末の「戻る」でも同じ。
    tap('[data-scclose]')
    expect(foot).to_contain_text('まだ保存していない')
    shot('5-leave')
    p.go_back()
    expect(loc('#savedCompare')).to_be_hidden()
    assert store() == old

    # 4. 保存すると、最初に読み取った時と同じ内容になる。並びは写真の順。
    open_compare(0)
    tap('[data-scread]')
    expect(loc('[data-scsave]')).to_be_enabled(timeout=120000)
    for i in range(3):
        tap(f'[data-scrole="{i}"]')
        expect(cards.first).to_be_visible()
        while loc('#scBody .scResults [data-scask]').count():
            tap('#scBody .scResults [data-scask]')
            tap('#readCard [type=submit]')
    tap('[data-scsave]')
    expect(foot).to_contain_text('保存しました')
    assert [keys(i) for i in range(3)] == want, [set(keys(i)) ^ set(want[i]) for i in range(3)]
    now, was = store()[0], old[0]
    assert all(now.get(k) == was.get(k) for k in ('id', 'n', 'pw', 'sp', 'ic', 'grp', 'sub', 'book'))
    assert [m['n'] for m in now['m']] == [m['n'] for m in was['m']]
    assert p.evaluate(READ)['images'] == images
    assert loc('#scBody .rgHCard[data-mark]').count() == 0
    shot('6-saved')
    tap('[data-scundo]')
    expect(foot).to_contain_text('元に戻しました')
    assert store() == old
    tap('[data-screset]')
    expect(foot).to_be_hidden()

    # 5. 手で直した内容は、読み直しだけでは変わらない。選んだ1枚だけが写真の読みになる。
    m = store()[0]['m'][0]
    t = m['t'][0]
    real = next(k for k in want[0] if k.startswith('大会|'+t))
    wrong = 1 if real[-1] != '1' else 2
    edited = p.evaluate("""([t,s])=>{
     const all=JSON.parse(localStorage.lmf_hiden_v1),m=all[0].m[0];
     m.dc=[{k:'大会',n:t,s},{k:'その他',n:'手で入れた秘伝',s:2}];localStorage.lmf_hiden_v1=JSON.stringify(all);return m
    }""", [t, wrong])
    open_compare(0)
    tap('[data-scread]')
    expect(loc('[data-scsave]')).to_be_enabled(timeout=120000)
    kept = loc(f'#scBody [data-rgkey="大会|{t}"]')
    assert kept.get_attribute('data-mark') == 'diff'
    assert f'星{wrong}' in kept.get_attribute('aria-label')
    hand = loc('#scBody [data-rgkey="その他|手で入れた秘伝"]')
    expect(hand).to_be_visible()
    expect(loc('.scRest')).to_contain_text('写真で見つからない分')
    shot('7-kept')
    kept.tap()
    expect(loc('[data-card-alt]')).to_contain_text(f'★{real[-1]}')
    shot('8-choice')
    tap('[data-card-alt]')
    expect(kept).to_have_attribute('data-mark', 'fix')
    # 読み直しで足した札は「入れない」を選べる。押し直せば入る。
    first = next(k for k in order if k.startswith('能力|') or k.startswith('間合い|'))
    loc(f'#scBody [data-rgkey="{first}"]').tap()
    expect(loc('[data-card-remove]')).to_have_text('入れない')
    tap('[data-card-remove]')
    expect(loc(f'#scBody [data-rgkey="{first}"]')).to_have_count(0)
    tap('#scBody .scSkip')
    tap('#readCard [type=submit]')
    expect(loc(f'#scBody [data-rgkey="{first}"]')).to_have_count(1)
    assert store()[0]['m'][0] == edited
    # 別の画面で先に変わったセットは上書きしない。
    p.evaluate("""()=>{const a=JSON.parse(localStorage.lmf_hiden_v1);a[0].pw='54321';localStorage.lmf_hiden_v1=JSON.stringify(a)}""")
    moved = store()
    tap('[data-scsave]')
    expect(foot).to_contain_text('上書きせずに')
    assert store() == moved
    tap('[data-scclose]')
    tap('[data-scleave]')
    expect(loc('#savedCompare')).to_be_hidden()

    # 6. 読み直さずに、その場で足す・直す・外す。
    p.evaluate("v=>{localStorage.lmf_hiden_v1=JSON.stringify(v)}", old)
    open_compare(1)
    n = cards.count()
    tap('[data-edit-add="1"]')
    expect(loc('#readCard h2')).to_have_text('秘伝を追加')
    loc('#readCard [name=category]').select_option('能力')
    loc('#readCard [name=pick]').select_option('ライフ')
    star(3)
    tap('#readCard [type=submit]')
    expect(loc('#savedCompare')).to_be_visible()
    added = loc('#scBody [data-rgkey="能力|ライフ"]')
    expect(added).to_have_attribute('data-mark', 'add')
    expect(cards).to_have_count(n+1)
    title = old[0]['m'][1]['t'][0]
    loc(f'#scBody [data-rgkey="大会|{title}"]').tap()
    star(2)
    tap('#readCard [type=submit]')
    expect(loc(f'#scBody [data-rgkey="大会|{title}"]')).to_have_attribute('data-mark', 'fill')
    shot('9-hand')
    assert store() == old
    tap('[data-scsave]')
    expect(foot).to_contain_text('保存しました')
    m = store()[0]['m'][1]
    assert {'n': 'ライフ', 's': 3} in m['fx'] and {'k': '大会', 'n': title, 's': 2} in m['dc']
    assert store()[0]['m'][0] == old[0]['m'][0] and store()[0]['m'][2] == old[0]['m'][2]
    loc(f'#scBody [data-rgkey="大会|{title}"]').tap()
    tap('[data-card-remove]')
    expect(loc('[data-card-remove]')).to_have_text('外してよい')
    tap('[data-card-remove]')
    expect(foot).to_contain_text('外す')
    tap('[data-screset]')
    expect(cards).to_have_count(n+1)
    tap('[data-scclose]')
    expect(loc('#savedCompare')).to_be_hidden()

    # 7. 写真が残っていない体でも、足す所までは同じ画面でできる。
    p.evaluate("""id=>new Promise((ok,no)=>{const r=indexedDB.open('lmf_shots',1);r.onsuccess=()=>{
      const d=r.result,t=d.transaction('im','readwrite');t.objectStore('im').delete(id+':2');t.oncomplete=()=>{d.close();ok()};t.onerror=no}})""", old[0]['id'])
    open_compare(0)
    tap('[data-scrole="2"]')
    expect(loc('.scPhoto')).to_contain_text('写真は残っていません')
    expect(loc('[data-scread]')).to_have_count(0)
    shot('10-nophoto')
    tap('[data-edit-add="2"]')
    tap('[data-card-cancel]')
    tap('[data-scclose]')
    assert not errors, errors
    print(tag, 'OK', flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--width', type=int, choices=WIDTHS)
    cli.add_argument('--engine', choices=['chromium', 'webkit'])
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    server, url = serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in [args.engine] if args.engine else ['chromium', 'webkit']:
                browser = pw[engine].launch(executable_path=shutil.which('chromium') if engine == 'chromium' else None)
                for width, height in WIDTHS.items():
                    if args.width and width != args.width:
                        continue
                    page = browser.new_page(viewport={'width': width, 'height': height}, is_mobile=True, has_touch=True,
                                            device_scale_factor=2, reduced_motion='reduce', locale='ja-JP')
                    flow(page, url, args.out, f'{engine}-{width}')
                    page.context.close()
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
