"""顔の候補から、メインとサブが自動で入るかの検査。

python tests/auto_types.py [--width 320] [--engine webkit] [--out 画像の置き場所]
手持ちとスクショは架空。顔はアプリに入っている図鑑の見本を丸く切って使う。
"""
import argparse
import json
import re
import shutil
from http.server import ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright

import audit_learning as al
from audit_flow import HK, ROOT, SIZES, Local, screen

NAMES = ('コクシムソウ', 'グレイシア', 'エーデルロート')


def catalog():
    html = (ROOT / 'index.html').read_text(encoding='utf8')
    tiles = json.loads(re.search(r'^const bookTiles=(\[.*?\]);', html, re.M)[1])
    rows = re.search(r'^const bookRows=\[\n(.*?)\n\];', html, re.M | re.S)[1]
    rows = [json.loads(line.strip().rstrip(',')) for line in rows.splitlines()]
    return tiles, {r[1]: dict(id=r[0], n=r[1], sp=r[2], sub=r[3], at=i) for i, r in enumerate(rows)}


TILES, BOOK = catalog()


def calc(name):
    main = {r['sp'] for r in BOOK.values()}
    return BOOK[name]['sub'] if BOOK[name]['sub'] in main else 'レア等'


def face(page, name):
    """図鑑の見本を、ゲームの丸い顔のように切って圧縮する。"""
    at = BOOK[name]['at']
    return page.evaluate("""async ([url, cell]) => {
        const im = new Image(); im.src = url; await im.decode();
        const c = document.createElement('canvas'); c.width = c.height = 64;
        const g = c.getContext('2d');
        g.fillStyle = '#f3e3b5'; g.fillRect(0, 0, 64, 64);
        g.beginPath(); g.arc(32, 32, 31, 0, 7); g.clip();
        g.drawImage(im, cell % 6 * 64, Math.floor(cell / 6) * 64, 64, 64, 0, 0, 64, 64);
        return c.toDataURL('image/jpeg', .85);
    }""", [TILES[at // 36], at % 36])


def saved(page):
    return al.stored(page, HK)


def unit(uid, name, faces, **more):
    return dict(id=uid, n=name, pw='12345', sp=['', '', ''], sub=['レア等'] * 3, ic=faces,
                m=[dict(n=n, nb=0, t=[], bm=[], ld=[]) for n in (name, 'みどり', 'しらゆき')], **more)


def draft(name, faces):
    row = al.fictional_draft(faces[0], name)
    for m, ic in zip(row['m'], faces):
        m['ic'] = ic
    return row


def expected(names):
    return [[BOOK[n]['sp'] for n in names], [calc(n) for n in names], [BOOK[n]['id'] for n in names]]


def types(row):
    return [row['sp'], row['sub'], row.get('book') or ['', '', '']]


def value(page, css, text):
    expect(page.locator(css)).to_have_attribute('value', text)


def edit(page, url, uid, step):
    page.goto(url + '?edit=' + step + '#list')
    page.locator(f'[data-hopen="{uid}"]').first.tap()
    page.locator('#setf [data-hedit]').tap()
    expect(page.locator('#hed .editRoles')).to_be_visible()


def role(page, i):
    page.locator(f'[data-heo="{i}"]').tap()


def shot(page, out, name, css=None):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), name
    if not out:
        return
    if css:
        page.locator(css).first.evaluate("e => e.scrollIntoView({block: 'center'})")
    page.wait_for_timeout(350)
    page.screenshot(path=str(out / (name + '.png')), animations='disabled')


def review(page, url, out):
    """読み取り後の確認。押さなくても3体とも入り、1体だけ変えた所は本人の選択になる。"""
    al.write_examples(page, [])
    faces = [face(page, n) for n in NAMES]
    al.open_draft(page, url, draft('さくら', faces))
    names = expected(NAMES)
    for i in range(3):
        value(page, f'[data-irpick="0|{i}|sp"]', names[0][i])
        value(page, f'[data-irpick="0|{i}|sub"]', names[1][i])
        expect(page.locator(f'[data-irrole="0|{i}"] .autoLine')).to_contain_text('自動')
        expect(page.locator(f'[data-book-member="0|{i}"]')).to_contain_text(NAMES[i])
    expect(page.locator('.irTypes h3')).to_contain_text('3/3体')
    shot(page, out, 'at_review', '.irTypes h3')
    assert not saved(page)
    al.choose_book(page, '0|1', '0156')
    expect(page.locator('[data-irrole="0|1"] .autoLine')).to_have_count(0)
    page.reload()
    if not page.locator('#hrev').is_visible():
        page.locator('[data-hv=reg]').tap()
    value(page, '[data-irpick="0|1|sp"]', 'ピクシー')
    value(page, '[data-irpick="0|0|sp"]', names[0][0])
    # 「未設定」を選んだら、自動で入れ直さない。
    al.in_review(page, '[data-irpick="0|2|sp"]')
    page.locator('[data-irvalue=""]').tap()
    value(page, '[data-irpick="0|2|sp"]', '')
    value(page, '[data-irpick="0|2|sub"]', 'レア等')
    page.locator('[data-rvsave]').tap()
    page.wait_for_function('(JSON.parse(localStorage.lmf_hiden_v1||"[]")).length === 1')
    row, = saved(page)
    assert types(row) == [[names[0][0], 'ピクシー', ''], [names[1][0], 'レア等', 'レア等'], [names[2][0], '0156', '']], types(row)
    assert row['auto'] == [1, 0, 2], row.get('auto')
    print('PASS 確認の画面', flush=True)


def stored_sets(page, url, out):
    """保存済みのセットは、見ただけ・やめただけでは変わらない。直す画面を開いて保存した時だけ入る。"""
    faces = [face(page, n) for n in NAMES]
    before = unit('a', 'さくら', faces)
    al.write_examples(page, [before])
    page.goto(url + '?look=1#list')
    page.locator('[data-hopen=a]').first.tap()
    line = page.locator('#hsd .unitLine').first
    expect(line).to_contain_text('未設定')
    expect(line).to_contain_text(NAMES[0])
    shot(page, out, 'at_detail', '#hsd .unitLine')
    assert saved(page) == [before]
    page.locator('#setf [data-hedit]').tap()
    names = expected(NAMES)
    for i in range(3):
        role(page, i)
        value(page, f'#hed [data-hsp="{i}"]', names[0][i])
        value(page, f'#hed [data-hsub="{i}"]', names[1][i])
        expect(page.locator('#hed .autoLine')).to_contain_text('「保存する」で決まります')
        if not i:
            shot(page, out, 'at_edit', '#hed .bookMember')
    page.locator('[data-hcancel]').tap()
    assert saved(page) == [before]
    edit(page, url, 'a', 'two')
    value(page, '#hed [data-hsp="0"]', names[0][0])
    page.locator('[data-hsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1)[0].sp[0] !== ""')
    row, = saved(page)
    assert types(row) == names and row['auto'] == [1, 1, 1], row
    assert row['m'][0]['n'] == 'さくら' and row['pw'] == '12345' and row['ic'] == faces
    # 本人が「未設定」に戻して保存したら、次に開いても入れない。
    edit(page, url, 'a', 'three')
    page.locator('#hed [data-hsp="0"]').tap()
    page.locator('#speciesGrid [data-kind=""]').tap()
    page.locator('[data-hsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1)[0].sp[0] === ""')
    edit(page, url, 'a', 'four')
    page.wait_for_timeout(500)
    value(page, '#hed [data-hsp="0"]', '')
    assert saved(page)[0]['auto'] == [2, 1, 1]
    print('PASS 保存済みのセット', flush=True)


def keep_choice(page, url, out):
    """本人が選んだ種類は、顔の候補が違っても変えない。"""
    faces = [face(page, n) for n in NAMES]
    row = unit('a', 'さくら', faces)
    row.update(sp=['ハム', '', ''], sub=['ドラゴン', 'レア等', 'レア等'])
    al.write_examples(page, [row])
    edit(page, url, 'a', 'keep')
    role(page, 1)
    value(page, '#hed [data-hsp="1"]', BOOK[NAMES[1]]['sp'])
    role(page, 0)
    value(page, '#hed [data-hsp="0"]', 'ハム')
    value(page, '#hed [data-hsub="0"]', 'ドラゴン')
    page.locator('[data-hsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1)[0].sp[1] !== ""')
    now, = saved(page)
    assert now['sp'][0] == 'ハム' and now['sub'][0] == 'ドラゴン' and now['auto'] == [0, 1, 1], now
    print('PASS 本人の選択', flush=True)


def no_spread(page, url, out):
    """自動で入れた種類は見本にしない。本人が直した種類は、同じ顔の自動の所へ入れられる。"""
    icon = al.artificial_icon(page)
    row = unit('a', 'さくら', [icon, '', ''])
    row.update(sp=['ハム', '', ''], auto=[1, 0, 0])
    other = json.loads(json.dumps(row))
    other.update(id='b', n='こはる', pw='23456')
    al.write_examples(page, [row, other])
    al.open_draft(page, url, draft('あおぞら', [icon, '', '']))
    value(page, '[data-irpick="0|0|sp"]', '')
    expect(page.locator('[data-irrole="0|0"] .autoLine')).to_contain_text('決められませんでした')
    shot(page, out, 'at_none', '.irTypes h3')
    al.in_review(page, '[data-irpick="0|0|sp"]')
    page.locator('[data-irvalue="ディノ"]').tap()
    offer = page.locator('[data-faceoffer="0-0"] [data-facealso]')
    expect(offer).to_contain_text('2体')
    al.in_review(page, '[data-faceoffer="0-0"] [data-facealso]')
    page.locator('[data-rvsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1).length === 3')
    rows = saved(page)
    assert [r['sp'][0] for r in rows] == ['ディノ'] * 3, rows
    assert not any(r.get('auto') for r in rows)
    # 本人が選んだ後は見本になり、次の同じ顔に入る。
    al.open_draft(page, url + '?next=1', draft('ゆうぐれ', [icon, '', '']))
    value(page, '[data-irpick="0|0|sp"]', 'ディノ')
    expect(page.locator('[data-irrole="0|0"] .autoLine')).to_contain_text('前に選んだ同じ顔')
    print('PASS 間違いを広げない', flush=True)


def protected_unset(page, url, out):
    """明示的な未設定と名前だけの一致を、顔の候補と混同しない。"""
    icon = al.artificial_icon(page)
    protected = unit('blank', 'しろ', [icon, '', ''], auto=[2, 0, 0])
    al.write_examples(page, [protected])
    sample = draft('ハム', [icon, '', ''])
    al.open_draft(page, url, sample)
    value(page, '[data-irpick="0|0|sp"]', '')
    expect(page.locator('[data-irrole="0|0"] .autoTag')).to_have_count(0)
    expect(page.locator('[data-book-member="0|0"]')).to_contain_text('正式名と一致')
    al.in_review(page, '[data-irpick="0|0|sp"]')
    page.locator('[data-irvalue="ディノ"]').tap()
    expect(page.locator('[data-faceoffer="0-0"] [data-facealso]')).to_have_count(0)
    page.locator('[data-rvsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1).length===2')
    actual = next(row for row in saved(page) if row['id'] == protected['id'])
    assert actual == protected, {k for k in actual.keys() | protected.keys() if actual.get(k) != protected.get(k)}
    print('PASS 呼び名だけでは自動入力せず、本人の未設定を守る', flush=True)


def quick_entry(page, url, out):
    """1件だけの登録で、本人が見る3行から直接訂正。登録前の手持ちは変えない。"""
    al.write_examples(page, [])
    sample = draft('さくら', [face(page, n) for n in NAMES])
    page.evaluate("""items => localStorage.setItem('lmf_hiden_draft',
        JSON.stringify({items,slots:[],bad:[],photos:true,t:Date.now()}))""", [sample])
    page.goto(url + '?quick=sample#reg')
    expect(page.locator('.qiKind')).to_have_count(3)
    for i,n in enumerate(NAMES):
        qi = page.locator(f'[data-qtype="{i}"]')
        expect(qi).to_contain_text(BOOK[n]['sp'])
        expect(qi.locator('.autoTag')).to_have_count(1)
    shot(page, out, 'at_quick', '[data-qtype="1"]')
    # 祖父の1行を開いても他の2人と登録ボタンは同じ画面。
    page.locator('[data-qtype="1"]').tap()
    expect(page.locator('.qiPerson [data-irrole="0|1"]')).to_be_visible()
    expect(page.locator('.qiKind')).to_have_count(3)
    expect(page.locator('[data-quick-back]')).to_have_count(0)
    page.locator('.qiPerson [data-type-verified]').tap()
    expect(page.locator('[data-qtype="1"] .autoTag')).to_have_count(0)
    for i in (0, 2):
        expect(page.locator(f'[data-qtype="{i}"] .autoTag')).to_have_count(1)
    assert not saved(page)
    print('PASS 3行のまま確認・訂正', flush=True)


def two_choices(page, url, out):
    """同じ顔に2つの種類がある時は、片方を入れて、もう片方を1回で選べる所に出す。"""
    icon = al.artificial_icon(page)
    first, second = unit('a', 'さくら', [icon, '', '']), unit('b', 'こはる', [icon, '', ''])
    first.update(sp=['ハム', '', ''])
    second.update(sp=['ライガー', '', ''], pw='23456')
    al.write_examples(page, [first, second])
    al.open_draft(page, url, draft('あおぞら', [icon, '', '']))
    now = page.locator('[data-irpick="0|0|sp"]').get_attribute('value')
    assert now in ('ハム', 'ライガー')
    rest = 'ライガー' if now == 'ハム' else 'ハム'
    other = page.locator('[data-irrole="0|0"] [data-autopick]')
    expect(other).to_have_count(1)
    expect(other).to_contain_text(rest)
    proof = page.locator('[data-irrole="0|0"] .typeEvidence')
    expect(proof.locator('.teSource img')).to_have_attribute('src', icon)
    expect(proof.locator('.tePick')).to_have_count(2)
    expect(proof.locator('.tePick img')).to_have_count(2)
    shot(page, out, 'at_two', '.irTypes h3')
    al.in_review(page, '[data-irrole="0|0"] [data-autopick]')
    value(page, '[data-irpick="0|0|sp"]', rest)
    expect(page.locator('[data-irrole="0|0"] .autoLine')).to_have_count(0)
    print('PASS ほかの候補', flush=True)


def bulk(page, url, out):
    """種類の無いセットをまとめて直す画面。押すまで変わらず、1回で全部に入る。"""
    faces = [face(page, n) for n in NAMES]
    rows = [unit('a', 'さくら', faces), unit('b', 'こはる', faces[::-1])]
    rows[1]['pw'] = '23456'
    al.write_examples(page, rows)
    page.goto(url + '?bulk=1#list')
    page.locator('[data-facebulk]').tap()
    expect(page.locator('#faceList [data-facegroup]')).to_have_count(3)
    expect(page.locator('#faceList [data-facegroup] .autoLine')).to_have_count(3)
    expect(page.locator('#faceSave')).to_have_text('6体に入れる')
    shot(page, out, 'at_bulk')
    assert saved(page) == rows
    page.locator('#faceSave').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1)[1].sp[0] !== ""')
    a, b = saved(page)
    assert types(a) == expected(NAMES) and types(b) == expected(NAMES[::-1]), (a, b)
    assert a['auto'] == b['auto'] == [1, 1, 1]
    print('PASS まとめて入れる', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--width', type=int, choices=SIZES)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/'
        browser = pw.webkit.launch() if args.engine == 'webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for width in ([args.width] if args.width else SIZES):
                for check in (review, stored_sets, keep_choice, no_spread, protected_unset, quick_entry, two_choices, bulk):
                    with screen(browser, width, url) as page:
                        page.goto(url)
                        try:
                            check(page, url, args.out)
                        except Exception:
                            if args.out:
                                page.screenshot(path=str(args.out / f'at_NG_{check.__name__}.png'))
                            raise
                print(width, 'OK', flush=True)
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
