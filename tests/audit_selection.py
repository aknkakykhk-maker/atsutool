"""Touch checks for the selection-only path, starting after image recognition.

Run python tests/audit_selection.py [--width 320]. All faces, names and powers
are artificial. No screenshots are loaded and no recognition internals are used.
"""
import argparse
import shutil
from http.server import ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from audit_flow import HK, SIZES, Local, screen
from audit_learning import DRAFT, choose_book, example, in_review, stored, touched, write_examples


def icons(page):
    """Make a distinct marker for each of the six possible family members."""
    return page.evaluate("""() => Array.from({length: 6}, (_, i) => {
        const c = document.createElement('canvas');
        c.width = c.height = 64;
        const ctx = c.getContext('2d');
        for (const [color, x, y, w, h] of [
            ['hsl(' + (i*61) + ' 45% 60%)', 0, 0, 64, 64],
            ['#75e9e8', 4 + 5*i, 7, 24, 39], ['#f9f29a', 7, 12 + i*6, 52, 18],
            ['#221544', 20, 24, 11, 11]
        ]) {
            ctx.fillStyle = color;
            ctx.fillRect(x, y, w, h);
        }
        return c.toDataURL();
    })""")


def slot(side, power, family):
    return dict(side=side, pw=power, family=family, ic=family[0], c=[])


def start(page, url, slots, inventory=None):
    if inventory is not None:
        write_examples(page, inventory)
    page.evaluate("""slots => localStorage.setItem('lmf_hiden_draft',
        JSON.stringify({items: [], slots, bad: [], t: Date.now()}))""", slots)
    page.goto(url + '?selection=1#reg')
    expect(page.locator('.slot')).to_have_count(len(slots))
    # Give the asynchronous suggestions time to finish before testing touch positions.
    page.wait_for_timeout(550)
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')


def begin_family(page, index, order, side):
    in_review(page, f'[data-select-family="{index}"]')
    expect(page.locator(f'[data-rvop="{order}"]')).to_contain_text(f'選択 {side}体目')
    expect(page.locator(f'#rvm{order}_0')).to_be_visible()
    expect(page.locator('[data-rvsave]')).to_be_disabled()


def name_family(page, index, names):
    for member, name in enumerate(names):
        field = page.locator(f'#rvm{index}_{member}')
        field.fill(name)
    field.blur()
    # Name changes can trigger a delayed reassessment of the update target.
    page.wait_for_timeout(350)


def save(page, total, pending=False):
    button = page.locator('[data-rvsave]')
    expect(button).to_be_enabled()
    button.tap()
    page.wait_for_function("""([total, pending]) =>
        JSON.parse(localStorage.lmf_hiden_v1 || '[]').length === total &&
        !!localStorage.lmf_hiden_draft === pending &&
        (!pending || JSON.parse(localStorage.lmf_hiden_draft).items.length === 0)
    """, arg=[total, pending])
    return stored(page, HK)


def partial_power(page, url, images):
    a=slot(1, '', images[:3])
    b=slot(2, '', images[3:])
    a['partial']='1？345'
    b['partial']='？6802'
    start(page,url,[a,b])
    expect(page.locator('.irGap')).to_have_count(2)
    expect(page.locator('[data-slotpw="0"]')).to_have_value('')
    in_review(page,'.slot:first-of-type .irGap summary')
    expect(page.locator('.irGap[open] button')).to_have_count(10)
    in_review(page,'.irGap [data-slot-power="0"][data-power="12345"]')
    expect(page.locator('[data-slotpw="0"]')).to_have_value('12345')
    expect(page.locator('[data-slotpw="1"]')).to_have_value('')
    begin_family(page,1,0,2)
    expect(page.locator('#rvp0')).to_have_value('')
    in_review(page,'.irGap summary')
    in_review(page,'.irGap [data-irread="0|0|p"][data-irtext="76802"]')
    expect(page.locator('#rvp0')).to_have_value('76802')
    expect(page.locator('[data-slotpw="0"]')).to_have_value('12345')
    expect(page.locator('.irGap')).to_have_count(0)
    assert not stored(page,HK)


def two_sets(page, url, images):
    # Open the second side first, with the parent crop missing. The other side
    # lacks a grandparent crop. Neither missing image should prevent manual edits.
    first = slot(1, '32111', [images[0], '', images[2]])
    second = slot(2, '', ['', images[4], images[5]])
    second['options'] = ['65422', '67890']
    start(page, url, [first, second])
    begin_family(page, 1, 0, 2)
    expect(page.locator('[data-rvslot][data-id="rv:0"]')).to_have_count(0)
    expect(page.locator('.slot .hmt')).to_contain_text('1体目')
    # The two numeric alternatives belong to the second face only.
    in_review(page, '[data-irread="0|0|p"]:has-text("65422")')
    name_family(page, 0, ['弐番親', '弐番祖父', '弐番祖母'])
    in_review(page, '[data-rvo="0-0"]')
    in_review(page, '[data-rvnb="0-0"][data-d="1"]')
    in_review(page, '[data-rvt="0-0"][data-tn="ウィナーズ杯"]')
    # Reload immediately. This tests the pagehide flush, not just the idle timer.
    page.reload()
    expect(page.locator('[data-rvop="0"]')).to_contain_text('選択 2体目')
    draft = stored(page, DRAFT)
    assert draft['slots'] == [first]
    row, = draft['items']
    assert row['pw'] == '65422' and [m['ic'] for m in row['m']] == second['family']
    assert row['m'][0]['nb'] == 1 and row['m'][0]['t'] == ['ウィナーズ杯']
    begin_family(page, 0, 1, 1)
    in_review(page, '[data-confirm-power="1"]')
    name_family(page, 1, ['壱番親', '壱番祖父', '壱番祖母'])
    choose_book(page, '1|1', '0502')
    in_review(page, '[data-rvo="1-1"]')
    in_review(page, '[data-rvnb="1-1"][data-d="1"]')
    in_review(page, '[data-rvt="1-1"][data-tn="M-1グランプリ"]')
    in_review(page, '[data-bla="rv1|1|fx"]')
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    page.locator('[data-fxn="rv1|1|fx|0"]').select_option('ライフ')
    in_review(page, '[data-bls="rv1|1|fx|0"][data-d="1"]')
    in_review(page, '[data-bla="rv1|1|bm"]')
    page.locator('[data-bln="rv1|1|bm|0"]').fill('架空のボス')
    in_review(page, '[data-bls="rv1|1|bm|0"][data-d="1"]')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
    rows = {u['n']: u for u in save(page, 2)}
    one, two = rows['壱番親'], rows['弐番親']
    assert one['ic'] == first['family'] and one['pw'] == '32111'
    assert two['ic'] == second['family'] and two['pw'] == '65422'
    assert one['book'] == ['', '0502', '']
    grandparent = one['m'][1]
    assert grandparent['n'] == '壱番祖父' and grandparent['nb'] == 1
    assert grandparent['t'] == ['M-1グランプリ'] and not one['m'][0]['t']
    assert [(v['n'], v['s']) for v in grandparent['fx']] == [('ライフ', 2)]
    assert [(v['n'], v['s']) for v in grandparent['bm']] == [('架空のボス', 2)]
    assert two['m'][0]['nb'] == 1 and two['m'][0]['t'] == ['ウィナーズ杯']
    assert not two['m'][1]['t']


def resume_one(page, url, images):
    first = slot(1, '32111', images[:3])
    second = slot(2, '', images[3:])
    start(page, url, [first, second])
    begin_family(page, 1, 0, 2)
    # With no alternatives at all, an unrelated total must still not be offered.
    expect(page.locator('[data-rvslot][data-id="rv:0"]')).to_have_count(0)
    page.locator('#rvp0').fill('６５４２２')
    name_family(page, 0, ['弐番親', '弐番祖父', '弐番祖母'])
    done, = save(page, 1, pending=True)
    assert done['pw'] == '65422' and done['ic'] == second['family']
    page.reload()
    expect(page.locator('.slot .hmt')).to_contain_text('1体目')
    assert stored(page, DRAFT)['slots'] == [first]
    begin_family(page, 0, 0, 1)
    in_review(page, '[data-confirm-power="0"]')
    name_family(page, 0, ['壱番親', '壱番祖父', '壱番祖母'])
    rows = {u['n']: u for u in save(page, 2)}
    assert rows['弐番親'] == done
    assert rows['壱番親']['pw'] == '32111' and rows['壱番親']['ic'] == first['family']


def equal_power(page, url, images):
    # Deliberately give both sides identical text and power, but distinct images.
    start(page, url, [slot(1, '34567', images[:3]), slot(2, '34567', images[3:])])
    begin_family(page, 0, 0, 1)
    begin_family(page, 0, 1, 2)
    for i in (0, 1):
        expect(page.locator(f'[data-rvu="{i}"]')).to_be_checked()
        expect(page.locator(f'[data-rvop="{i}"]')).not_to_contain_text('同じセットの重なり')
    for i in (1, 0):
        if not i:
            in_review(page, '[data-rvop="0"]')
        in_review(page, f'[data-confirm-power="{i}"]')
        name_family(page, i, ['同名親', '同名祖父', '同名祖母'])
    page.reload()
    for i in (0, 1):
        expect(page.locator(f'[data-rvu="{i}"]')).to_be_checked()
        expect(page.locator(f'[data-rvop="{i}"]')).to_contain_text(f'選択 {i+1}体目')
    if page.locator('[data-uxconfirm]').is_visible():
        in_review(page, '[data-uxconfirm]')
    rows = save(page, 2)
    assert rows[0]['id'] != rows[1]['id']
    assert all(r['n'] == '同名親' and r['pw'] == '34567' for r in rows)
    assert sorted(r['ic'] for r in rows) == sorted([images[:3], images[3:]])


def existing(images):
    row = example('old', '共通名', images[0], 'ハム', 'ディノ')
    row.update(pw='12345', ic=images[:3], grp='試験用')
    row['m'][0].update(nb=3, t=['ウィナーズ杯'])
    row['m'][1]['n'], row['m'][2]['n'] = '旧祖父', '旧祖母'
    return row


def same_name(page, url, images, missing=False):
    old = existing(images)
    family = ['', images[4], ''] if missing else images[3:]
    power = '12345' if missing else '98765'
    start(page, url, [slot(2, power, family)], [old])
    begin_family(page, 0, 0, 2)
    in_review(page, '[data-confirm-power="0"]')
    name_family(page, 0, ['共通名'])
    expect(page.locator('[data-rvto="0"][data-id=old]')).to_be_visible()
    expect(page.locator('#rvm0_1')).to_have_value('')
    name_family(page, 0, ['共通名', '旧祖父', '旧祖母'])
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    assert stored(page, HK) == [old]
    if missing:
        # The user can deliberately keep a second individual with the same names.
        in_review(page, '[data-rvmode="0"][data-v=new]')
        rows = save(page, 2)
        assert old in rows
        added, = [u for u in rows if u['id'] != 'old']
        assert added['ic'] == family and added['pw'] == power
        return
    in_review(page, '[data-rvto="0"][data-id=old]')
    page.reload()
    expect(page.locator('[data-rvop="0"]')).to_contain_text('登録済みを更新')
    updated, = save(page, 1)
    assert updated['id'] == 'old' and updated['pw'] == power
    assert updated['grp'] == '試験用' and updated['ic'][0] == old['ic'][0]
    assert updated['m'][0]['nb'] == 3 and updated['m'][0]['t'] == ['ウィナーズ杯']


def direct_power(page, url, images):
    first = existing(images)
    second = existing(images)
    second.update(id='other', pw='54321', ic=images[3:])
    second['m'][1]['n'], second['m'][2]['n'] = '別祖父', '別祖母'
    # The quick suggestions are deliberately in reverse inventory order.
    power = dict(slot(2, '65432', images[3:]), c=['other', 'old'])
    start(page, url, [power], [first, second])
    select = page.locator('[data-rvslotsel="0"]')
    for item in (first, second):
        option = select.locator(f'option[value="{item["id"]}"]')
        shortcut = page.locator(f'[data-rvslot][data-id="{item["id"]}"]')
        for part in (item['pw'], item['m'][1]['n'], item['m'][2]['n']):
            expect(option).to_contain_text(part)
            expect(shortcut).to_contain_text(part)
    in_review(page, '[data-rvslot][data-id=old]')
    check = page.locator('[data-slot-check]')
    apply = page.locator('[data-slotapply]')
    expect(check).to_contain_text('12345 → 65432')
    assert touched(apply) and stored(page, HK) == [first, second]
    in_review(page, '[data-slotreset]')
    expect(apply).to_have_count(0)
    select.select_option('other')
    expect(check).to_contain_text('54321 → 65432')
    assert touched(apply) and stored(page, HK) == [first, second]
    # An edit invalidates the previous confirmation. The draft retains the edit.
    page.locator('[data-slotpw]').fill('98765')
    expect(apply).to_have_count(0)
    page.reload()
    expect(page.locator('[data-slotpw]')).to_have_value('98765')
    expect(apply).to_have_count(0)
    select.select_option('other')
    expect(check).to_contain_text('54321 → 98765')
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')
    apply.tap()
    page.wait_for_function('!localStorage.lmf_hiden_draft')
    rows = stored(page, HK)
    assert len(rows) == 2 and rows[0] == first
    assert rows[1]['id'] == 'other' and rows[1]['pw'] == '98765'
    assert rows[1]['ic'] == second['ic'] and rows[1]['m'][0]['nb'] == 3
    page.locator('#toast button').tap()
    expect(page.locator('#toast')).to_contain_text('元に戻しました')
    restored = stored(page, HK)
    assert [u['pw'] for u in restored] == ['12345', '54321']
    expect(page.locator('[data-slotpw]')).to_have_value('98765')
    page.reload()
    expect(page.locator('[data-slotpw]')).to_have_value('98765')


def stale_draft(page, url, images):
    """A second tab must not consume a slot that has since become an editable family."""
    old = existing(images)
    start(page, url, [slot(1, '98765', images[3:])], [old])
    other = page.context.new_page()
    try:
        before = stored(page, DRAFT)
        other.goto(url + '?old-view=1#reg')
        other.locator('[data-rvslotsel="0"]').select_option('old')
        expect(other.locator('[data-slotapply]')).to_be_visible()
        other.wait_for_timeout(350)
        assert stored(page, DRAFT) == before
        page.bring_to_front()
        begin_family(page, 0, 0, 1)
        name_family(page, 0, ['続行中'])
        page.wait_for_function("""JSON.parse(localStorage.lmf_hiden_draft)
            .items[0]?.m[0].n === '続行中'""")
        draft = stored(page, DRAFT)
        other.bring_to_front()
        if other.locator('[data-slotapply]').is_visible():
            other.locator('[data-slotapply]').tap()
            expect(other.locator('#saveError')).to_contain_text('別の画面で下書き')
        assert stored(page, DRAFT) == draft and stored(page, HK) == [old]
    finally:
        other.close()


def no_faces(page, url, images):
    # No face data, either an empty family or an older power-only draft.
    first = slot(1, '32111', ['', '', ''])
    second = dict(side=2, pw='65422', ic='', c=[])
    start(page, url, [first, second])
    expect(page.locator('[data-select-family],[data-rvsave]')).to_have_count(0)
    in_review(page, '[data-rvslotx="0"]')
    page.reload()
    expect(page.locator('.slot .hmt')).to_contain_text('2体目')
    assert stored(page, DRAFT)['slots'] == [second]
    in_review(page, '[data-rvslotx="0"]')
    page.reload()
    assert stored(page, DRAFT) is None and not stored(page, HK)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--width', type=int, choices=SIZES)
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/'
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for width in ([args.width] if args.width else SIZES):
                for check, extra in [(partial_power, ()), (equal_power, ()), (stale_draft, ()),
                                     (direct_power, ()), (no_faces, ()),
                                     (two_sets, ()), (resume_one, ()),
                                     (same_name, (False,)), (same_name, (True,))]:
                    with screen(browser, width, url) as page:
                        page.goto(url)
                        check(page, url, icons(page), *extra)
                    print(width, check.__name__, *extra, 'OK', flush=True)
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
