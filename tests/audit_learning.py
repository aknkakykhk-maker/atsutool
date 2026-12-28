"""Independent public screenshot, face suggestions and assignment checks.

Use local Chromium via python tests/audit_learning.py [--width 320] [--book-only].
The book-only tests use generated shapes, fictional entries and review drafts.
The remaining tests upload the anonymised guide examples. No recognition
functions are patched or called directly.
"""
import argparse
import json
import shutil
from http.server import ThreadingHTTPServer
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from audit_flow import HK, ROOT, SIZES, Local, screen, value

DRAFT = 'lmf_hiden_draft'
PLAN = 'lmf_aisho_v1'
PUBLIC = ROOT / 'guide' / 'guide-game-legacy-first.png'


def stored(page, key):
    return json.loads(value(page, key) or 'null')


def upload(page, url):
    page.goto(url + '#reg')
    page.locator('#hshot').set_input_files(PUBLIC)
    page.wait_for_function("localStorage.getItem('lmf_hiden_draft') !== null", timeout=60000)
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    return stored(page, DRAFT)['items'][0]


def touched(locator):
    """Check the centre before a test driver can scroll the target out from behind overlays."""
    return locator.evaluate("""el => {
        const box = el.getBoundingClientRect();
        return el.contains(document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2))
    }""")


def in_review(page, selector):
    # Leave room for the fixed review actions at the bottom of a 320 x 568 screen.
    el = page.locator(selector)
    expect(el).to_be_visible()
    el.evaluate('el => scrollBy(0, el.getBoundingClientRect().top - 174)')
    assert touched(el), selector
    el.tap()


def cards(page, expected):
    buttons = page.locator('.rgPane [data-rgcard]')
    expect(buttons).to_have_count(len(expected))
    actual = buttons.evaluate_all("""list => list.map(el => [
      el.dataset.rgkey, el.querySelector('.rgStars').getAttribute('aria-label')
    ])""")
    assert actual == [[name, '星' + str(stars)] for name, stars in expected], actual
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1')


def gallery(page, url):
    parent = [('能力|丈夫さ', 2), ('間合い|中距離適性', 3), ('技|零距離技（赤）', 1)]
    grandparent = [('能力|ライフ', 2), ('間合い|遠距離適性', 2), ('技|近距離技（白）', 1)]
    source = '.rgModeTabs [data-rgmode="0|source"]'
    result = '.rgModeTabs [data-rgmode="0|result"]'
    image = page.locator('.rgImageWrap img')
    expect(page.locator(result)).to_have_attribute('aria-pressed', 'true')
    cards(page, parent)
    in_review(page, source)
    expect(image).to_be_visible()
    original = image.get_attribute('src')
    assert original.startswith('data:image/')
    in_review(page, '[data-rgzoom]')
    assert image.evaluate('e => e.parentElement.scrollWidth > e.parentElement.clientWidth')
    # Switching from below a tall image must expose the result without a second scroll.
    in_review(page, '.rgPane [data-rgmode="0|result"]')
    cards(page, parent)
    assert touched(page.locator('[data-rgcard]').first)
    in_review(page, '[data-detailjump="0|1"]')
    cards(page, grandparent)
    in_review(page, source)
    expect(image).to_be_visible()
    assert image.get_attribute('src') != original
    in_review(page, '[data-detailjump="0|2"]')
    expect(image).to_have_count(0)
    expect(page.locator('[data-dpics]')).to_contain_text('画像なし')
    in_review(page, '[data-detailjump="0|0"]')
    expect(image).to_be_visible()
    assert image.get_attribute('src') == original
    in_review(page, result)
    cards(page, parent)
    assert not value(page)
    dialog = page.locator('#readCard')
    star = dialog.locator('[name=star][value="5"] + span')
    pick = dialog.locator('[name=pick]')
    owner = dialog.locator('[name=who]')
    apply = dialog.locator('[type=submit]')
    cancel = dialog.locator('[data-card-cancel]')
    first = '[data-rgkey="能力|丈夫さ"]'
    raw = stored(page, DRAFT)['items']
    in_review(page, first)
    expect(dialog).to_be_visible()
    assert touched(apply) and touched(cancel) and touched(star)
    assert dialog.evaluate('el => el.scrollWidth <= el.clientWidth + 1')
    dialog.locator('[data-card-picture] summary').tap()
    sample = dialog.locator('.cardSample img')
    expect(sample).to_be_visible()
    assert sample.evaluate('e=>e.complete && e.naturalWidth>100')
    source_image = dialog.locator('[data-card-picture] img')
    expect(source_image).to_be_visible()
    assert source_image.get_attribute('src') == original
    assert sample.get_attribute('src') != original
    dialog.locator('[data-card-picture] summary').tap()
    pick.select_option('ちから')
    star.tap()
    cancel.tap()
    expect(dialog).to_be_hidden()
    cards(page, parent)
    assert stored(page, DRAFT)['items'] == raw

    # An attempted duplicate must not change the source or the destination.
    in_review(page, first)
    owner.select_option('1')
    pick.select_option('ライフ')
    apply.tap()
    expect(dialog.locator('[role=alert]')).to_be_visible()
    assert stored(page, DRAFT)['items'] == raw
    owner.select_option('0')
    pick.select_option('ちから')
    star.tap()
    apply.tap()
    expect(dialog).to_be_hidden()
    renamed = [('能力|ちから', 5)] + parent[1:]
    cards(page, renamed)
    assert touched(page.locator('[data-rgcard]').first)
    page.reload()
    cards(page, renamed)
    in_review(page, source)
    expect(image).to_be_visible()
    assert image.get_attribute('src') == original
    in_review(page, result)
    in_review(page, '[data-rgkey="能力|ちから"]')
    owner.select_option('1')
    apply.tap()
    expect(dialog).to_be_hidden()
    cards(page, grandparent + [renamed[0]])
    in_review(page, '[data-detailjump="0|0"]')
    cards(page, parent[1:])
    assert not value(page)
    # Confirm this correction and a new face setting through the actual register button.
    for i, name in enumerate(('あか', 'みどり', 'しろ')):
        page.locator(f'#rvm0_{i}').fill(name)
    for field, species in [('sp', 'ハム'), ('sub', 'ドラゴン')]:
        in_review(page, f'[data-irpick="0|0|{field}"]')
        page.locator(f'[data-irvalue="{species}"]').tap()
    page.locator('[data-rvsave]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    row, = stored(page, HK)
    assert row['sp'][0] == 'ハム' and row['sub'][0] == 'ドラゴン'
    assert len(row['m'][0]['fx']) == 2
    assert {e['n']: e['s'] for e in row['m'][1]['fx']} == {
        'ライフ': 2, '遠距離適性': 2, '近距離技（白）': 1, 'ちから': 5}
    # 同じ顔の2回目は、前に選んだ種類が自動で入る。手持ちは登録を押すまで変わらない。
    upload(page, url + '?repeat=1')
    role = page.locator('[data-irrole="0|0"]')
    expect(role.locator('.autoLine')).to_contain_text('自動')
    expect(role.locator('[data-irpick="0|0|sp"]')).to_have_attribute('value', 'ハム')
    expect(role.locator('[data-irpick="0|0|sub"]')).to_have_attribute('value', 'ドラゴン')
    expect(page.locator('#rvm0_0')).to_have_value('')
    assert stored(page, HK) == [row]


def example(uid, name, icon, main='', sub='レア等'):
    return dict(id=uid, n=name, sp=[main, '', ''], sub=[sub, 'レア等', 'レア等'],
                ic=[icon, '', ''], m=[dict(n=n, t=[]) for n in (name, 'トト', 'ナナ')])


def show_review(page, i):
    if not page.locator(f'[data-rg="{i}"]').count():
        in_review(page, f'[data-rvop="{i}"]')


def ask_merge(page, source):
    show_review(page, source)
    picker = f'[data-djoinpick="{source}"]'
    if not page.locator(picker).is_visible():
        in_review(page, f'details:has({picker}) > summary')
    page.locator(picker).select_option(str(1 - source))
    in_review(page, f'[data-djoin="{source}"]')


def manual_merge(page, url, source):
    # Both directions must keep edits, even for an owner outside the first crop.
    page.goto(url + '#reg')
    files = [ROOT / 'guide' / f'guide-game-detail-{name}.png' for name in ('first', 'next')]
    page.locator('#hshot').set_input_files(files)
    page.wait_for_function("localStorage.getItem('lmf_hiden_draft') !== null", timeout=60000)
    assert len(stored(page, DRAFT)['items']) == 2
    show_review(page, 0)
    dialog = page.locator('#readCard')
    apply = dialog.locator('[type=submit]')
    in_review(page, '[data-rgkey="間合い|遠距離適性"]')
    dialog.locator('[name=category]').select_option('ボスモン')
    dialog.locator('[name=pick]').select_option('キジン')
    apply.tap()
    expect(dialog).to_be_hidden()
    expect(page.locator('.dqRead')).to_contain_text('秘伝数 3')
    in_review(page, '[data-rgkey="能力|かしこさ"]')
    dialog.locator('[name=who]').select_option('2')
    dialog.locator('[name=pick]').select_option('ちから')
    apply.tap()
    cards(page, [('能力|ちから', 2)])
    for control, name in [('sp', 'ハム'), ('sub', 'ディノ')]:
        in_review(page, f'[data-irpick="0|0|{control}"]')
        page.locator(f'[data-irvalue="{name}"]').tap()
    field = page.locator('#rvm0_0')
    field.fill('架空親')
    # The delayed refresh after leaving the name must not close the next control.
    in_review(page, 'details:has([data-djoinpick="0"]) > summary')
    page.wait_for_function("JSON.parse(localStorage.lmf_hiden_draft).items[0].m[0].n === '架空親'")
    page.wait_for_timeout(250)
    expect(page.locator('[data-djoinpick="0"]')).to_be_visible()
    ask_merge(page, source)
    page.wait_for_function("JSON.parse(localStorage.lmf_hiden_draft).items.length === 1")
    page.reload()
    row, = stored(page, DRAFT)['items']
    assert row['sp'][0] == 'ハム' and row['sub'][0] == 'ディノ'
    parent, father, mother = row['m']
    assert parent['n'] == '架空親'
    assert [(x['n'], x['s']) for x in parent['bm']] == [('キジン', 2)]
    for member, expected in [
        (parent, {'遠距離技（赤）': 1}),
        (father, {'丈夫さ': 2, '遠距離適性': 3, '零距離技（黄）': 1}),
        (mother, {'かしこさ': 2, '中距離適性': 3, '中距離技（黒）': 1, 'ちから': 2}),
    ]:
        actual = member['fx']
        assert len(actual) == len(expected) and {e['n']: e['s'] for e in actual} == expected
    expect(page.locator('.dqRead')).to_contain_text('秘伝数 9')
    assert not value(page)


def conflicting_cards(page, url):
    # The grandmother's first card is the same in both of these overlapping screenshots.
    page.goto(url + '#reg')
    files = [ROOT / 'guide' / f'guide-game-detail-{n}.png' for n in ('last', 'next')]
    page.locator('#hshot').set_input_files(files)
    page.wait_for_function("localStorage.getItem('lmf_hiden_draft') !== null", timeout=60000)

    def change(i, old, new, stars):
        show_review(page, i)
        in_review(page, f'[data-detailjump="{i}|2"]')
        in_review(page, f'[data-rg="{i}"] [data-rgkey="能力|{old}"]')
        dlg = page.locator('#readCard')
        dlg.locator('[name=pick]').select_option(new)
        dlg.locator(f'[name=star][value="{stars}"] + span').tap()
        dlg.locator('[type=submit]').tap()
        expect(dlg).to_be_hidden()

    def blocked(source, names):
        ask_merge(page, source)
        expect(page.locator('#toast')).to_contain_text('異なります')
        page.reload()
        rows = stored(page, DRAFT)['items']
        assert len(rows) == 2
        for row, name, stars in zip(rows, names, [5, 4]):
            assert any(e['n'] == name and e['s'] == stars for e in row['m'][2]['fx'])
        assert not value(page)

    change(0, 'かしこさ', 'かしこさ', 5)
    change(1, 'かしこさ', 'かしこさ', 4)
    blocked(1, ['かしこさ', 'かしこさ'])
    change(0, 'かしこさ', 'ちから', 5)
    blocked(0, ['ちから', 'かしこさ'])
    change(1, 'かしこさ', '命中', 4)
    blocked(1, ['ちから', '命中'])
    # Once both corrections agree, the same overlapping card should be counted once.
    change(1, '命中', 'ちから', 5)
    ask_merge(page, 1)
    page.wait_for_function("JSON.parse(localStorage.lmf_hiden_draft).items.length === 1")
    row, = stored(page, DRAFT)['items']
    edits = [(e['n'], e['s']) for e in row['m'][2]['fx']]
    assert sorted(edits) == sorted([('ちから', 5), ('中距離適性', 3), ('中距離技（黒）', 1)])
    assert not value(page)


def write_examples(page, rows):
    page.evaluate('(r) => localStorage.setItem("lmf_hiden_v1", JSON.stringify(r))', rows)


def edit_sample(page, url, new_type):
    page.goto(url + '?edit=' + (new_type or 'remove') + '#list')
    page.locator('[data-facebulk]').tap()
    library = page.locator('.faceLibrary')
    expect(library.locator('summary')).to_contain_text('1体')
    if not library.evaluate('el => el.open'):
        library.locator('summary').tap()
    page.locator('[data-learnfilter]').fill('キイロ')
    page.locator('[data-learnlist] [data-hedit=source]').tap()
    if new_type is None:
        page.locator('#hed [data-hdel]').tap()
        assert len(stored(page, HK)) == 2
        page.locator('#hed .uxDelete [data-hdel]').tap()
        page.wait_for_function("JSON.parse(localStorage.lmf_hiden_v1).length === 1")
        return
    page.locator('#hed [data-hsp="0"]').tap()
    page.locator(f'#speciesGrid [data-kind="{new_type}"]').tap()
    page.locator('[data-hsave]').tap()
    page.wait_for_function("v => JSON.parse(localStorage.lmf_hiden_v1)[0].sp[0] === v", arg=new_type)


def assignment(page, url, icon):
    page.goto(url)
    source = example('source', 'きいろ', icon, 'ハム', 'ドラゴン')
    target = example('target', 'みどり', icon)
    write_examples(page, [source, target])

    def check_plan():
        plan = stored(page, PLAN)
        assert plan['unit']['a'] == 'target'
        assert not plan.get('p1') and not plan['lk'].get('p1')
        assert plan['sub']['p1'] == 'レア等'
        assert stored(page, HK)[1] == target

    def inspect_offer(step, main):
        page.goto(url + '?detail=' + step + '#list')
        page.locator('[data-hopen=target]').tap()
        line = page.locator('#hsd .unitLine').first
        expect(line).to_contain_text('未設定')
        if main:
            expect(line).to_contain_text(main + '／ドラゴン')
        else:
            expect(line.locator('.faceTag')).to_have_count(0)

    inspect_offer('one', 'ハム')
    page.locator('#setf [data-hput=a]').tap()
    page.wait_for_function("JSON.parse(localStorage.lmf_aisho_v1).unit.a === 'target'")
    check_plan()
    for step, new_type in [('two', 'ディノ'), ('three', '')]:
        edit_sample(page, url, new_type)
        inspect_offer(step, new_type)
        check_plan()
    page.locator('#setf [data-hput=a]').tap()
    page.wait_for_function("!JSON.parse(localStorage.lmf_aisho_v1).unit.a")
    assert not stored(page, PLAN)['lk'].get('p1')
    write_examples(page, [source, target])
    edit_sample(page, url, None)
    inspect_offer('after_delete', '')
    assert stored(page, HK) == [target]


def conflicting_samples(page, url, icon):
    page.goto(url)
    first = example('first', 'きいろ', icon, 'ハム', 'ドラゴン')
    second = example('second', 'しろ', icon, 'ライガー', 'ドラゴン')
    write_examples(page, [first, second, example('untyped', 'みどり', icon)])
    page.goto(url + '?conflict=1#list')
    page.locator('[data-hopen=untyped]').tap()
    label = page.locator('#hsd .unitLine').first
    expect(label).to_contain_text('未設定')
    expect(label).to_contain_text('ほか1')
    write_examples(page, [first, second])
    upload(page, url + '?two=1')
    role = page.locator('[data-irrole="0|0"]')
    offers = role.locator('[data-autopick]')
    main = role.locator('[data-irpick="0|0|sp"]')
    sub = role.locator('[data-irpick="0|0|sub"]')
    # 1つは自動で入り、もう1つは同じ場所に1回で選べる形で出る。
    expect(offers).to_have_count(1)
    chosen = main.get_attribute('value')
    assert chosen in ('ハム', 'ライガー'), chosen
    expect(offers).to_contain_text(('ライガー' if chosen == 'ハム' else 'ハム') + ' ／ ドラゴン')
    expect(sub).to_have_attribute('value', 'ドラゴン')
    other = page.context.new_page()
    try:
        other.goto(url + '#list')
        # Keep the review open while the available samples change in another tab.
        write_examples(other, [second])
        page.bring_to_front()
        expect(offers).to_have_count(0)
        expect(main).to_have_attribute('value', 'ライガー')
        # 本人が選ぶと、見本が変わっても動かない。
        in_review(page, '[data-irpick="0|0|sp"]')
        page.locator('[data-irvalue="ライガー"]').tap()
        expect(role.locator('.autoLine')).to_have_count(0)
        expect(main).to_have_attribute('value', 'ライガー')
        expect(sub).to_have_attribute('value', 'ドラゴン')
        write_examples(other, [first])
        page.reload()
        # A second tab may last have visited the list rather than the review.
        if not page.locator('#hrev').is_visible():
            page.locator('[data-hv=reg]').tap()
        expect(main).to_have_attribute('value', 'ライガー')
        expect(sub).to_have_attribute('value', 'ドラゴン')
        assert stored(page, HK) == [first]
        expect(page.locator('[data-rvsave]')).to_be_disabled()
    finally:
        other.close()


BOOK = {'0156': 'ヴェルデロッサ', '0190': 'ティターニア',
        '0180': 'グレイスウィッチ', '0502': 'タイラント'}


def artificial_icon(page):
    # Exact duplicate outlines make competing labels easy to reproduce.
    return page.evaluate("""() => {
        const c = document.createElement('canvas');
        c.width = c.height = 64;
        const g = c.getContext('2d');
        for (const [color, x, y, w, h] of [
            ['#f5ddba', 0, 0, 64, 64], ['#155587', 9, 7, 21, 47],
            ['#9a243e', 19, 17, 35, 23], ['#f4bb4b', 21, 23, 10, 10]
        ]) {
            g.fillStyle = color;
            g.fillRect(x, y, w, h);
        }
        return c.toDataURL();
    }""")


def fictional_draft(icon, name='架空親', opened=True):
    members = [dict(n=n, raw=n, ic=icon if i == 0 else '', mpw='', nb=0, t=[], bm=[],
                    ld=[], fx=[], missing=False, unk=0, whole=True, complete=True, dc=[], cuts=[])
               for i, n in enumerate((name, 'テスト祖父', 'テスト祖母'))]
    members[0].update(nb=3, dc=[dict(k='ノーブル', n='架空の勲章', s=3)],
                      rvCardOrder=['ノーブル|架空の勲章'])
    return dict(use=True, m=members, n=name, op=opened, src='fiction.png', ed=-1,
                pw='43210', sourceKind='detail', pendingDetail=[], detailAlerts=[])


def open_draft(page, url, *items):
    page.evaluate("""items => localStorage.setItem('lmf_hiden_draft',
        JSON.stringify({items, slots: [], bad: [], t: Date.now()}))""", list(items))
    page.goto(url + '?draft=1#reg')
    expect(page.locator('[data-rvsave]')).to_be_visible()
    # Allow the first asynchronous list of face suggestions to settle before scrolling.
    page.wait_for_timeout(550)


def choose_book(page, position, number):
    opener = f'[data-book-open="{position}"]'
    if position[0].isdigit():
        in_review(page, opener)
    else:
        page.locator(opener).tap()
    page.locator('#bookQuery').fill(BOOK[number])
    page.locator(f'#monsterBook [data-book-id="{number}"]').tap()
    expect(page.locator(opener if position.startswith('bulk') else
                        f'[data-book-member="{position}"]')).to_contain_text(BOOK[number])


def wait_books(page, *numbers):
    # Draft writes are debounced. Wait for persistence before testing a reload.
    page.wait_for_function("""numbers => {
        const items = JSON.parse(localStorage.lmf_hiden_draft).items;
        return items.length === numbers.length &&
               items.every((row, i) => row.book?.[0] === numbers[i]);
    }""", arg=list(numbers))


def short_dialogs(page, url, icon):
    open_draft(page, url, fictional_draft(icon))
    normal = page.viewport_size
    short = dict(width=normal['width'], height={320: 300, 390: 470, 430: 500}[normal['width']])
    in_review(page, '[data-rgkey="ノーブル|架空の勲章"]')
    card = page.locator('#readCard')
    field = card.locator('[name=typed]')
    field.tap()
    page.set_viewport_size(short)
    page.wait_for_timeout(300)
    assert touched(field) and touched(card.locator('[data-card-cancel]'))
    assert touched(card.locator('[type=submit]'))
    field.fill('架空ノーブル')
    card.locator('[type=submit]').tap()
    expect(page.locator('[data-rgkey="ノーブル|架空ノーブル"]')).to_be_visible()
    page.set_viewport_size(normal)
    in_review(page, '[data-book-open="0|0"]')
    query = page.locator('#bookQuery')
    query.tap()
    page.set_viewport_size(short)
    query.fill(BOOK['0156'])
    option = page.locator('#monsterBook [data-book-id="0156"]')
    expect(option).to_be_visible()
    assert touched(query) and touched(option) and touched(page.locator('[data-book-close]'))
    option.tap()
    wait_books(page, '0156')
    page.reload()
    expect(page.locator('[data-book-member="0|0"]')).to_contain_text(BOOK['0156'])
    item, = stored(page, DRAFT)['items']
    assert item['book'][0] == '0156' and item['m'][0]['dc'][0]['n'] == '架空ノーブル'


def merge_book(page, url, icon):
    one = fictional_draft(icon)
    two = fictional_draft(icon, opened=False)
    two['src'] = 'next-test.png'
    two['m'][0].update(dc=[], nb=0, rvCardOrder=[])
    two['m'][1]['fx'] = [dict(n='ライフ', s=1)]
    open_draft(page, url, one, two)
    choose_book(page, '0|0', '0156')
    choose_book(page, '0|1', '0502')
    show_review(page, 1)
    choose_book(page, '1|0', '0190')
    ask_merge(page, 1)
    expect(page.locator('#toast')).to_contain_text('両方で直した内容が異なります')
    wait_books(page, '0156', '0190')
    page.reload()
    show_review(page, 1)
    choose_book(page, '1|0', '0156')
    choose_book(page, '1|2', '0180')
    ask_merge(page, 1)
    expect(page.locator('[data-ux-status]')).to_contain_text('保存 1件')
    wait_books(page, '0156')
    page.reload()
    ids = ['0156', '0502', '0180']
    for i, number in enumerate(ids):
        expect(page.locator(f'[data-book-member="0|{i}"]')).to_contain_text(BOOK[number])
    page.locator('[data-rvsave]').tap()
    page.wait_for_function('!!localStorage.lmf_hiden_v1')
    row, = stored(page, HK)
    assert row['book'] == ids and row['n'] == '架空親'
    assert row['sp'] == ['ピクシー', 'ゴーレム', 'ピクシー']
    assert row['sub'] == ['レア等', 'ドラゴン', 'レア等']


def book_example(uid, name, icon, number):
    # These official names all use the same main/sub pair for calculations.
    return dict(example(uid, name, icon, 'ピクシー'), book=[number, '', ''])


def edit_entry(page, uid):
    page.locator(f'[data-hopen="{uid}"]').tap()
    page.locator('#setf [data-hedit]').tap()


def save_entry(page):
    page.locator('[data-hsave]').tap()
    expect(page.locator('#hed')).to_be_hidden()
    page.locator('#sh_set .shx').tap()


def book_faces(page, url, icon):
    first = book_example('first', 'きいろ', icon, '0156')
    second = book_example('second', 'あか', icon, '0190')
    target = example('target', 'みどり', icon)
    write_examples(page, [first, second, target])
    page.goto(url + '?samples=1#list')
    page.locator('[data-hopen=target]').tap()
    expect(page.locator('#hsd .unitLine').first).to_contain_text('ほか1')
    page.locator('#setf [data-hedit]').tap()
    member = page.locator('#hed [data-book-member="e|0"]')
    expect(member.locator('.bookLine')).to_contain_text(BOOK['0156'])
    suggestions = member.locator('[data-autopick]')
    expect(suggestions).to_have_count(1)
    expect(suggestions).to_contain_text(BOOK['0190'])
    assert stored(page, HK)[2] == target
    suggestions.tap()
    expect(member.locator('.bookLine')).to_contain_text(BOOK['0190'])
    expect(member.locator('.autoLine')).to_have_count(0)
    choose_book(page, 'e|0', '0156')
    save_entry(page)
    saved = stored(page, HK)[2]
    assert saved['n'] == 'みどり' and saved['book'] == first['book']
    page.locator('[data-facebulk]').tap()
    library = page.locator('.faceLibrary')
    expect(library.locator('summary')).to_contain_text('3体')
    if not library.evaluate('el => el.open'):
        library.locator('summary').tap()
    page.locator('[data-learnfilter]').fill(BOOK['0190'])
    matches = page.locator('[data-learnlist] [data-hedit]')
    expect(matches).to_have_count(1)
    expect(matches).to_contain_text('あか')
    write_examples(page, [first, target])
    open_draft(page, url, fictional_draft(icon))
    expect(page.locator('[data-irrole="0|0"] .autoLine')).to_contain_text('前に選んだ同じ顔')
    expect(page.locator('[data-book-member="0|0"]')).to_contain_text(BOOK['0156'])
    choose_book(page, '0|0', '0180')
    in_review(page, '[data-facealso]')
    assert stored(page, HK) == [first, target]
    page.locator('[data-rvsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1).length === 3')
    assert {row['n']: row['book'][0] for row in stored(page, HK)} == {
        '架空親': '0180', 'きいろ': '0156', 'みどり': '0180'}


def competing_book(page, url, icon):
    target = example('target', '未入力', icon)
    write_examples(page, [target])
    one, two = fictional_draft(icon, '架空一'), fictional_draft(icon, '架空二', False)
    two.update(src='second.png', pw='23456')
    open_draft(page, url, one, two)
    for i, number in enumerate(('0156', '0190')):
        show_review(page, i)
        choose_book(page, f'{i}|0', number)
        button = f'[data-faceoffer="{i}-0"] [data-facealso]'
        expect(page.locator(button)).to_contain_text(f'{2 - i}体')
        in_review(page, button)
        expect(page.locator(button)).to_have_attribute('aria-pressed', 'true')
    page.locator('[data-rvsave]').tap()
    expect(page.locator('#saveError')).to_contain_text('同じ顔に異なる候補')
    assert stored(page, HK) == [target]
    wait_books(page, '0156', '0190')
    page.locator('#saveError [data-safe-close]').tap()
    # Disable the first instruction. The second can now supply the only missing label.
    show_review(page, 0)
    expect(page.locator('[data-faceoffer="0-0"] [data-facealso]')).to_contain_text('1体')
    in_review(page, '[data-faceoffer="0-0"] [data-facealso]')
    page.locator('[data-rvsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1).length === 3')
    assert {row['n']: row['book'][0] for row in stored(page, HK)} == {
        '架空一': '0156', '架空二': '0190', '未入力': '0190'}


def competing_manual(page, url, icon):
    owner, target = example('owner', '見本', icon), example('target', '未入力', icon)
    owner['ic'][1] = icon
    write_examples(page, [owner, target])
    page.goto(url + '?manual=1#list')
    edit_entry(page, 'owner')
    for i, number in enumerate(('0156', '0190')):
        if i:
            page.locator('[data-heo="1"]').tap()
        choose_book(page, f'e|{i}', number)
        button = page.locator(f'[data-faceoffer="e-{i}"] [data-facealso]')
        expect(button).to_contain_text(f'{2 - i}体')
        button.tap()
    page.locator('[data-hsave]').tap()
    expect(page.locator('#saveError')).to_contain_text('同じ顔に異なる候補')
    assert stored(page, HK) == [owner, target]
    page.locator('#saveError [data-safe-close]').tap()
    page.locator('[data-faceoffer="e-1"] [data-facealso]').tap()
    save_entry(page)
    first, second = stored(page, HK)
    assert first['book'] == ['0156', '0190', ''] and second['book'] == ['0156', '', '']


def clear_after_sharing(page, url, icon):
    # An explicit reset to "unset" after offering a label must also override the offer.
    owner = example('owner', '見本', icon)
    owner['ic'][1] = icon
    write_examples(page, [owner])
    page.goto(url + '?reset=1#list')
    edit_entry(page, 'owner')
    choose_book(page, 'e|0', '0156')
    page.locator('[data-faceoffer="e-0"] [data-facealso]').tap()
    page.locator('[data-heo="1"]').tap()
    choose_book(page, 'e|1', '0190')
    page.locator('#hed [data-hsp="1"]').tap()
    page.locator('#speciesGrid [data-kind=""]').tap()
    expect(page.locator('#hed [data-hsp="1"]')).to_have_text('未設定')
    page.locator('[data-heo="0"]').tap()
    expect(page.locator('[data-faceoffer="e-0"] [data-facealso]')).to_have_count(0)
    save_entry(page)
    saved, = stored(page, HK)
    assert saved['sp'][1] == '' and saved['book'] == ['0156', '', '']

    write_examples(page, [])
    one, two = fictional_draft(icon, '架空一'), fictional_draft(icon, '架空二', False)
    two.update(src='second.png', pw='23456')
    open_draft(page, url, one, two)
    choose_book(page, '0|0', '0156')
    in_review(page, '[data-faceoffer="0-0"] [data-facealso]')
    show_review(page, 1)
    choose_book(page, '1|0', '0190')
    in_review(page, '[data-irpick="1|0|sp"]')
    page.locator('[data-irvalue=""]').tap()
    expect(page.locator('[data-irpick="1|0|sp"]')).to_have_attribute('value', '')
    show_review(page, 0)
    expect(page.locator('[data-faceoffer="0-0"] [data-facealso]')).to_have_count(0)
    page.locator('[data-rvsave]').tap()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_v1).length === 2')
    rows = {r['n']: r for r in stored(page, HK)}
    assert rows['架空一']['book'][0] == '0156'
    assert not rows['架空二']['sp'][0] and not any(rows['架空二'].get('book', []))


def edit_elsewhere(page, url, uid, number):
    other = page.context.new_page()
    try:
        other.goto(url + '?other=1#list')
        edit_entry(other, uid)
        choose_book(other, 'e|0', number)
        save_entry(other)
    finally:
        other.close()
        page.bring_to_front()


def bulk_book(page, url, icon):
    source = book_example('known', '見本', icon, '0156')
    write_examples(page, [source, example('a', 'あか', icon), example('b', 'みどり', icon)])
    page.goto(url + '?batch=1#list')
    # A change of official name alone must invalidate the previous face suggestion.
    for number in ('0156', '0190'):
        if number == '0190':
            edit_entry(page, 'known')
            choose_book(page, 'e|0', number)
            save_entry(page)
        page.locator('[data-hopen=a]').tap()
        expect(page.locator('#hsd .unitLine').first).to_contain_text(BOOK[number])
        page.locator('#sh_set .shx').tap()
    before = stored(page, HK)
    for mode in ('book', 'manual', 'stale'):
        page.locator('[data-facebulk]').tap()
        choose_book(page, 'bulk|0', '0180')
        button = page.locator('#faceSave')
        expect(button).to_have_text('2体に入れる')
        if mode == 'stale':
            edit_elsewhere(page, url, 'a', '0156')
            button.tap()
            expect(page.locator('#toast')).to_contain_text('手持ちが変わりました')
            known, a, b = stored(page, HK)
            assert known == before[0] and a['book'][0] == '0156' and b == before[2]
            return
        if mode == 'manual':
            page.locator('[data-group-main]').tap()
            page.locator('#speciesGrid [data-kind=ライガー]').tap()
            expect(page.locator('[data-book-open="bulk|0"]')).to_contain_text('正式名から選ぶ')
        button.tap()
        expect(page.locator('#toast')).to_contain_text('2体に種類を入れました')
        known, a, b = stored(page, HK)
        assert known == before[0]
        for row in (a, b):
            if mode == 'book':
                assert row['sp'][0] == 'ピクシー' and row['book'][0] == '0180'
            else:
                assert row['sp'][0] == 'ライガー' and not any(row.get('book', []))
        page.locator('#toast button').tap()
        expect(page.locator('#toast')).to_contain_text('元に戻しました')
        assert stored(page, HK) == before


def move_book(page, url, icon):
    origin = book_example('a', '見本', icon, '0156')
    origin['sp'][1], origin['sub'][1], origin['book'][1] = 'ゴーレム', 'ドラゴン', '0502'
    other = book_example('b', '控え', '', '0190')
    write_examples(page, [dict(origin, grp='育成用'), dict(other, grp='対戦用')])
    page.goto(url + '?groups=1#list')
    page.locator('#groupToggle').tap()
    page.locator('[data-hgr-multi]:visible').first.tap()
    page.locator('[data-hgr-check][value=a]').tap()
    page.locator('#hgrMove').select_option('g:対戦用')
    for action, name in [('move', '対戦用'), ('rename', '防御用'), ('delete', '')]:
        if action == 'rename':
            page.locator('[data-hgr-op=tab][data-name=groups]').tap()
            page.locator('[data-hgr-op=rename][data-name=対戦用]').tap()
            page.locator('#hgrRename').fill(name)
        elif action == 'delete':
            page.locator('[data-hgr-op=delete][data-name=防御用]').tap()
        else:
            page.locator('[data-hgr-op=move]').tap()
        page.locator(f'[data-hgr-op={action}-confirm]').tap()
        page.wait_for_function("""name => JSON.parse(localStorage.lmf_hiden_v1)
            .every(row => (row.grp || '') === name)""", arg=name)
        assert [row['book'] for row in stored(page, HK)] == [origin['book'], other['book']]
    page.locator('[data-hgr-op=close]').tap()
    edit_entry(page, 'a')
    choose_book(page, 'e|0', '0190')
    edit_elsewhere(page, url, 'a', '0180')
    page.locator('[data-hsave]').tap()
    expect(page.locator('#saveError')).to_contain_text('上書きせずに止めました')
    assert stored(page, HK)[0]['book'] == ['0180', '0502', '']
    page.reload()
    edit_entry(page, 'a')
    page.locator('#hed [data-hsp="0"]').tap()
    page.locator('#speciesGrid [data-kind=""]').tap()
    save_entry(page)
    assert stored(page, HK)[0]['book'] == ['', '0502', '']
    edit_entry(page, 'a')
    choose_book(page, 'e|0', '0190')
    save_entry(page)
    assert stored(page, HK)[0]['book'] == ['0190', '0502', '']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--width', type=int, choices=SIZES)
    parser.add_argument('--book-only', action='store_true', help='run just the synthetic book tests')
    args = parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/'
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for width in ([args.width] if args.width else SIZES):
                for check in (clear_after_sharing, competing_book, competing_manual, short_dialogs, merge_book,
                              book_faces, bulk_book, move_book):
                    with screen(browser, width, url) as page:
                        page.goto(url)
                        check(page, url, artificial_icon(page))
                if args.book_only:
                    print(width, 'book OK', flush=True)
                    continue
                with screen(browser, width, url) as page:
                    icon = upload(page, url)['m'][0]['ic']
                    assert icon.startswith('data:image/')
                    gallery(page, url)
                with screen(browser, width, url) as page:
                    assignment(page, url, icon)
                with screen(browser, width, url) as page:
                    conflicting_samples(page, url, icon)
                for source in (0, 1):
                    with screen(browser, width, url) as page:
                        manual_merge(page, url, source)
                with screen(browser, width, url) as page:
                    conflicting_cards(page, url)
                print(width, 'OK', flush=True)
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
