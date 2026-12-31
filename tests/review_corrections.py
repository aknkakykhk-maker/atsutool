"""Verify real intake, album, individual corrections and re-upload with a public example.

python tests/review_corrections.py --engine chromium --width 390
No replacements to application code. Use disposable browser storage.
"""
from pathlib import Path
import argparse
import json
import shutil

from playwright.sync_api import expect, sync_playwright
from mobile import ROOT, WIDTHS, serve
from saved_append import READ
from score_rules import Rules


def one_row(page):
    rows = json.loads(page.evaluate('localStorage.lmf_hiden_v1'))
    assert len(rows) == 1
    return rows[0]


def check(page, url, width, out):
    page.set_default_timeout(20000)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.route('**/*', lambda route: route.continue_() if route.request.url.startswith(
        (url, 'blob:', 'data:')) else route.abort())
    page.goto(url + '#home')
    loc = page.locator
    tag = page.context.browser.browser_type.name + '-' + str(width)
    seq = [ROOT / 'guide' / 'v9' / f'photo-{x}.webp' for x in ('number', 'a', 'b')]

    def tap(s):
        loc(s).tap()

    def capture(name):
        page.wait_for_timeout(185)
        assert not errors, (name, errors)
        bad = page.evaluate("""() => {
          const v=Array.from(document.querySelectorAll(
            '#hrev button,#recentRead button,#readCard button,#hed [data-edit-card],#hsd .editCardsButton'));
          return v.filter(el=>el.getClientRects().length).filter(el=>{
            const b=el.getBoundingClientRect();
            return b.left< -1||b.right>innerWidth+1||el.scrollWidth>el.clientWidth+2
          }).map(el=>el.outerHTML.slice(0,150));
        }""")
        assert not bad, (name, bad)
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
        assert page.evaluate('''() => {
          const rev=document.getElementById('hrev');
          return !rev.getClientRects().length || rev.scrollWidth<=rev.clientWidth+1;
        }'''), name
        if out:
            page.screenshot(path=out / f'{tag}-{name}.png', animations='disabled')

    def reachable(control):
        expect(control).to_be_in_viewport(timeout=10000)
        assert control.evaluate('''e => {
          const box = e.getBoundingClientRect();
          return e.contains(document.elementFromPoint(box.x + box.width/2, box.y + box.height/2))
        }'''), control

    def upload(photos):
        with page.expect_file_chooser() as fc:
            tap('#home [data-photo-start]')
        fc.value.set_files(photos)

    def change(key, star=None, title=None):
        tap(f'#hed [data-edit-card][data-rgkey="{key}"]')
        if title:
            assert loc('#readCard .cardSample img').get_attribute('src') == original
        if star:
            tap(f'#readCard label:has([name=star][value="{star}"])')
        if title:
            loc('#readCard [name=pick]').select_option(title)
        tap('#readCard [type=submit]')
        expect(loc('#readCard')).to_be_hidden()

    upload(seq)
    loc('[data-intake]').wait_for(timeout=120000)
    expect(loc('.qiTitle strong')).to_have_text('秘伝数 39')
    capture('initial')
    people = loc('#hrev [data-qrow]')
    expect(people).to_have_count(3)
    for i, (name, monster, power) in enumerate([
        ('さくら', 'グレイスウィッチ', '12345'), ('こはく', 'ライガー', '未入力'),
        ('すず', 'モッチー', '未入力')
    ]):
        row = people.nth(i)
        expect(row.locator('.qiName')).to_contain_text(name)
        expect(row.locator('.qiOfficial')).to_contain_text(monster)
        expect(row.locator('.qrPower')).to_contain_text(power)
        expect(row.locator('.qiPair strong')).to_have_count(2)
        reachable(row.locator('.qrFace'))
    for i, count in enumerate([15, 12, 12]):
        people.nth(i).locator('.qiFace').tap()
        expect(loc(f'[data-rgcard="0|{i}"]')).to_have_count(count)
        expect(loc('.qiPane .dqCounts')).to_contain_text('3体合計 39')
        expect(loc('[data-rgmode="0|compare"]')).to_have_attribute('aria-pressed', 'true')
        source = loc(f'.rgCompare [data-dsource="0|{i}"] [data-dpics]')
        expect(source.locator('img').first).to_be_visible(timeout=12000)
        source.locator('img').first.evaluate('img=>img.decode()')
        capture(f'compare-{i}')
        reachable(source)
        reachable(loc('.rgCompare [data-rgcard]').first)
        reachable(loc('.rgCompare [data-rgcard]').last)
        tap('[data-quick-back]')
    tap('.qrPower > img')
    expect(loc('#rvp0')).to_have_value('12345')
    tap('[data-quick-back]')
    tap('[data-qcards="2"]')
    tap('[data-rgkey="ノラモン|スナイプ"]')
    expect(loc('#readCard .cardSample img')).to_be_visible()
    assert loc('#readCard .cardSample img').evaluate('e=>e.complete && e.naturalWidth>100')
    original = loc('#readCard .cardSample img').get_attribute('src')
    order = loc('[data-rgcard]').evaluate_all('els=>els.map(e=>e.dataset.rgkey)')
    assert len(order) == 12
    capture('proof')
    # The picture, name and all six star choices fit above the action bar at 320×568 too.
    for q in ('.cardSample img', '[name=pick]', 'fieldset label:first-of-type',
              'fieldset label:last-of-type', '[type=submit]'):
        reachable(loc('#readCard ' + q))
    expect(loc('#readCard [name=typed]')).to_be_hidden()
    tap('[data-name-mode]')
    manual = loc('#readCard [name=typed]')
    expect(manual).to_have_value('スナイプ')
    manual.fill('手入力の名前')
    tap('[data-name-mode]')
    expect(loc('#readCard [name=pick]')).to_have_value('手入力の名前')
    tap('[data-name-mode]')
    expect(manual).to_have_value('手入力の名前')
    tap('[data-card-cancel]')
    tap('[data-quick-save]')
    loc('#recentRead').wait_for()
    ref = one_row(page)
    images = page.evaluate(READ)
    assert all(images['images'])
    capture('receipt')
    tap('[data-read-album]')
    expect(loc('#trio .trioPart')).to_have_count(3)
    capture('trio')
    expect(loc('#trioShared')).to_be_hidden()
    tap('#trioKey')
    expect(loc('#trioKey')).to_have_attribute('aria-expanded', 'true')
    for tier, count in [('III', 3), ('II', 2)]:
        rows = loc('#trioShared .' + tier + ' + ul li')
        shared = set(n for m in ref['m'] for n in m['t']
                     if sum(n in u['t'] for u in ref['m']) == count)
        assert len(shared) == 3
        assert set(rows.locator('b').all_text_contents()) == shared
        if count == 2:
            for item in rows.all():
                n = item.locator('b').text_content()
                expect(item.locator('small')).to_have_text('・'.join(
                    role for role, m in zip(('親', '祖父', '祖母'), ref['m']) if n in m['t']))
    assert loc('#trioShared').evaluate('e=>e.scrollWidth<=e.clientWidth')
    capture('sharedList')
    tap('#trioKey')
    expect(loc('#trioShared')).to_be_hidden()
    tap('#trioZoom')
    expect(loc('#trioZoom')).to_have_attribute('aria-pressed', 'true')
    tap('#trioClose')
    expect(loc('#trioShared')).to_be_empty()
    expect(loc('#recentRead')).to_be_visible()
    tap('[data-view-role="2"]')
    tap('#hsd [data-scompare="2"]')
    expect(loc('#savedCompare .scPhoto img').first).to_be_visible()
    capture('savedCompare')
    saved_cards = loc('#savedCompare .scResults [data-rgkey]')
    assert saved_cards.evaluate_all('els=>els.map(e=>e.dataset.rgkey)') == order
    reachable(saved_cards.last)
    assert loc('#scBody').evaluate('b=>b.scrollHeight<=b.clientHeight+1')
    tap('[data-sczoom]')
    expect(loc('[data-sczoom]')).to_have_attribute('aria-pressed', 'true')
    tap('[data-sczoom]')
    tap('[data-scrole="0"]')
    expect(saved_cards).to_have_count(15)
    tap('[data-scrole="2"]')
    expect(saved_cards).to_have_count(12)
    tap('#savedCompare [data-rgkey="ノラモン|スナイプ"]')
    expect(loc('#readCard')).to_be_visible()
    tap('[data-card-cancel]')
    # 比較の画面のまま直せる。開いて閉じただけでは何も変わらず、確認も出ない。
    expect(loc('#savedCompare')).to_be_visible()
    expect(loc('#scFoot')).to_be_hidden()
    tap('[data-scclose]')
    expect(loc('#savedCompare')).to_be_hidden()
    assert one_row(page) == ref
    control = loc('#hsd [data-edit-roster="2"]')
    reachable(control)
    capture('member')
    control.tap()
    expect(loc('#hed [data-edit-card="2"]')).to_have_count(12)
    add_button = loc('#hed [data-edit-add]')
    reachable(add_button)
    reachable(loc('#hed [data-edit-card]').first)
    assert loc('#hed [data-edit-card]').evaluate_all('els=>els.map(e=>e.dataset.rgkey)') == order
    capture('edit')
    # An error followed by entering a name must not shift the star before the tap completes.
    add_button.tap()
    loc('#readCard [name=category]').select_option('その他')
    tap('#readCard [type=submit]')
    expect(loc('#readCard [role=alert]')).to_be_visible()
    loc('#readCard [name=typed]').fill('新しい秘伝' * 8)
    tap('#readCard label:has([name=star][value="3"])')
    expect(loc('#readCard [name=star][value="3"]')).to_be_checked()
    tap('[data-card-cancel]')
    # Even a confirmed removal in this editor can still be cancelled before saving.
    tap('#hed [data-rgkey="ノラモン|スナイプ"]')
    tap('[data-card-remove]')
    tap('[data-card-remove]')
    expect(loc('#hed [data-edit-card="2"]')).to_have_count(11)
    tap('#setf [data-hcancel]')
    assert one_row(page) == ref
    reachable(control)
    control.tap()
    expect(loc('#hed [data-edit-card="2"]')).to_have_count(12)
    change('ノラモン|スナイプ', title='アーク')
    change('能力|かしこさ', star=1)
    change('ノーブル|高貴なる幻霊', star=4)
    assert one_row(page) == ref
    tap('#setf [data-hsave]')
    expect(loc('#hed')).to_be_hidden()
    expect(loc('#hsd [data-hsv=d]')).to_have_attribute('aria-pressed', 'true')
    reachable(control)
    updated = loc('#hsd .hmx').nth(2)
    expect(updated).to_contain_text('アーク')
    expect(updated).to_contain_text('★4')
    capture('changed')
    # The invisible file control stays with its label when this sheet is scrolled.
    assert loc('#hshot3').evaluate('''e => {
      const label=e.parentElement.getBoundingClientRect(), input=e.getBoundingClientRect();
      return input.left>=label.left && input.right<=label.right && input.top>=label.top &&
        input.bottom<=label.bottom && e.closest('.shb').scrollWidth<=e.closest('.shb').clientWidth+1
    }''')
    with page.expect_file_chooser() as fc:
        tap('#hsd label:has(#hshot3)')
    assert fc.value.is_multiple()
    fc.value.set_files([])
    revised = one_row(page)
    assert revised['m'][:2] == ref['m'][:2] and revised['id'] == ref['id']
    assert revised['m'][2]['nb'] == 4
    assert ('アーク', 1) in [(e['n'], e['s']) for e in revised['m'][2]['dc']]
    assert ('かしこさ', 1) in [(e['n'], e['s']) for e in revised['m'][2]['fx']]

    # A fresh session with no title learning must preserve these changes too.
    page.reload()
    expect(loc('#nav [data-tab=home]')).to_be_visible()
    tap('#nav [data-tab=home]')
    assert not page.evaluate('localStorage.lmf_reads_v1')
    upload(seq[1:])
    loc('[data-append]').wait_for(timeout=120000)
    expect(loc('[data-append] .qiTitle strong')).to_have_text('保存後の秘伝数 39')
    expect(loc('.photoChanges [role=group]')).to_have_count(3)
    capture('differences')
    add = loc('.photoChanges [role=group]').filter(has_text='スナイプ')
    add.locator('button').last.tap()
    expect(loc('[data-append] .qiTitle strong')).to_have_text('保存後の秘伝数 40')
    add.locator('button').first.tap()
    expect(loc('[data-append] .qiTitle strong')).to_have_text('保存後の秘伝数 39')
    tap('[data-rvsave]')
    expect(loc('#recentRead')).to_be_visible()
    assert one_row(page)['m'] == revised['m']
    tap('[data-read-close]')
    expect(loc('#hd [data-facebulk]')).to_be_visible()
    page.reload()
    assert one_row(page)['m'] == revised['m']
    assert page.evaluate(READ)['images'] == images['images']
    assert not page.evaluate('localStorage.lmf_hiden_draft')
    page.goto(url + '#list')
    tap('#hl [data-hopen]')
    expect(loc('#hsd [data-hsv=d]')).to_have_attribute('aria-pressed', 'true')
    expect(loc('#hsd .hmx')).to_have_count(3)
    expect(loc('#hsd .savedGrid .rgHCard')).to_have_count(39)
    reachable(loc('#hsd .rgHCard').first)
    assert loc('#hsd .hmx').last.evaluate("""row => {
      const y=row.getBoundingClientRect().bottom;
      return !document.querySelector('#hsd .spot') && ['.dsum','.setMore','.setDataTitle'].every(q=>document.querySelector('#hsd '+q).getBoundingClientRect().top>=y)
    }""")
    reachable(loc('#hsd .rgHCard').last)
    capture('overview')
    overview_keys = loc('#hsd .savedGrid .rgHCard').evaluate_all('els=>els.map(e=>e.dataset.rgkey)')
    expect(loc('#setStats b')).to_have_text(['12345','3個','3個','★11',f'+{Rules.of(ROOT).gain(3,3,11):g}'])
    if width >= 390:
        area = page.add_style_tag(content=':root{--sat:47px;--sab:34px}')
        page.evaluate("window.dispatchEvent(new Event('resize'))")
        capture('insets')
    assert loc('#hsd .rgHCard').evaluate_all('''cards => {
      const bottom=document.querySelector('#setf').getBoundingClientRect().top;
      return cards.every(c=>{
        const r=c.getBoundingClientRect();
        return c.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)) &&
          c.querySelector('.rgStars').getBoundingClientRect().bottom <= bottom
      })
    }''')
    tap('#setZoom')
    expect(loc('#setZoom')).to_have_text('全体')
    tap('#setZoom')
    reachable(loc('#hsd .rgHCard').last)
    if width >= 390:
        area.evaluate('e=>e.remove()')
        page.evaluate("window.dispatchEvent(new Event('resize'))")
        page.wait_for_timeout(100)
    loc('#hsd .dsum').evaluate("el=>el.scrollIntoView({block:'center'})")
    capture('info')
    loc('#hsd').evaluate("el=>el.closest('.shb').scrollTop=0")
    expect(loc('#hsd .trioOpen')).to_have_text('ゲームの画面')
    tap('#hsd .trioOpen')
    expect(loc('#trio .trioPart')).to_have_count(3, timeout=30000)
    expect(loc('#trio .albumImage').first).to_be_visible()
    tap('#trioClose')
    loc('#hsd .rgHCard').first.tap()
    expect(loc('#hsd [data-hsv=g]')).to_have_attribute('aria-pressed','true')
    expect(loc('#hsd .spot')).to_be_visible()
    expect(loc('#hsd .savedGrid .rgHCard').first).to_have_attribute('data-rgkey', '能力|丈夫さ')
    tap('#hsd [data-hlight="fx"]')
    expect(loc('#hsd [data-fix-member="0"]')).to_have_count(4)
    capture('traits')
    tap('#hsd [data-hlight="extra"]')
    expect(loc('#hsd .rgHCard').first).to_be_visible()
    capture('extra')
    tap('#hsd .trioOpen')
    expect(loc('#trio .trioPart')).to_have_count(3)
    tap('#trioClose')
    expect(loc('#hsd [data-hlight="extra"]')).to_have_attribute('aria-pressed','true')
    tap('#hsd [data-hsv=d]')
    expect(loc('#hsd .spot')).to_have_count(0)
    assert loc('#hsd .savedGrid .rgHCard').evaluate_all('els=>els.map(e=>e.dataset.rgkey)') == overview_keys
    reachable(loc('#hsd .rgHCard').last)
    tap('#hsd [data-hsv=g]')
    expect(loc('#hsd [data-hlight="all"]')).to_have_attribute('aria-pressed','true')
    tap('#hsd [data-hlight="common"]')
    capture('shared')
    tap('#hsd [data-hlight="all"]')
    expect(loc('#hsd .savedGrid .rgHCard')).to_have_count(39)
    capture('details')
    loc('#hsd [data-fix-member="0"]').first.tap()
    expect(loc('#readCard')).to_be_visible()
    tap('[data-card-cancel]')
    tap('#setf [data-hcancel]')
    tap('#hsd [data-hsv=g]')
    tap('#hsd [data-hsv=p]')
    expect(loc('#hsd .albumImage').first).to_be_visible()
    tap('#hsd [data-hlight=cards]')
    capture('individual')
    tap('#hsd [data-hsv=d]')
    tap('#hsd [data-scompare="0"]')
    expect(loc('#savedCompare .scResults .rgHCard')).to_have_count(15)
    tap('[data-scclose]')
    assert one_row(page)['m'] == revised['m']
    assert not errors, errors
    print(tag, 'PASS', flush=True)


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--width', type=int, choices=WIDTHS)
    cli.add_argument('--engine', choices=['chromium','webkit'])
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    server, url = serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ([args.engine] if args.engine else ['chromium', 'webkit']):
                browser = pw[engine].launch(**({'executable_path': shutil.which('chromium')} if engine == 'chromium' else {}))
                for w in ([args.width] if args.width else WIDTHS):
                    page = browser.new_page(viewport={'width':w,'height':WIDTHS[w]}, reduced_motion='reduce',
                                            has_touch=True, is_mobile=True, locale='ja-JP')
                    try:
                        check(page, url, w, args.out)
                    except Exception:
                        if args.out:
                            page.screenshot(path=args.out/'failure.png', animations='disabled')
                        raise
                    finally:
                        page.close()
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
