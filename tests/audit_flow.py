"""Independent end-to-end checks. Run with a separate 1919529 checkout via --before."""
import argparse
import hashlib
import json
from contextlib import contextmanager
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import shutil
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect
from score_rules import Rules

ROOT = Path(__file__).resolve().parents[1]
SIZES = {320: 568, 390: 844, 430: 932}
HK = "lmf_hiden_v1"
DRAFT = "lmf_manual_tab_v1"
PLAYERS = [('アカ', 'ハム'), ('しろ', 'ライガー'), ('雪', 'ドラゴン')]


class Local(SimpleHTTPRequestHandler):
    folder = ROOT

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.folder), **kwargs)

    def log_message(self, *args):
        pass


@contextmanager
def screen(browser, width, url):
    context = browser.new_context(viewport=dict(width=width, height=SIZES[width]),
                                  is_mobile=True, has_touch=True, locale='ja-JP')
    page = context.new_page()
    page.set_default_timeout(6000)
    failures = []

    def check_request(request):
        if request.url.startswith(('blob:', 'data:')):
            return
        loc = urlsplit(request.url)
        if Local.folder != ROOT and loc.hostname in ('fonts.googleapis.com', 'fonts.gstatic.com'):
            return  # Old release only. HTTPS is blocked below.
        if (not request.url.startswith(url) or request.method != 'GET'
                or any(s in loc.query for s in ('12345', 'audit-private'))):
            failures.append((request.method, loc.hostname, loc.path))

    context.route('https://**', lambda route: route.abort())
    context.on('request', check_request)
    context.on('response', lambda r: failures.append(r.status) if r.status >= 400 else None)
    page.on('pageerror', lambda e: failures.append(str(e)))
    try:
        yield page
        assert not failures, failures
    finally:
        context.close()


def value(page, key=HK):
    return page.evaluate('k => localStorage.getItem(k)', key)


def capture(page, out, name):
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth + 1'), name
    if out:
        page.screenshot(path=out / f"{page.viewport_size['width']}-{name}.png")


def register(page):
    # Use the same input, not a seed in localStorage, on both builds.
    page.locator('#home [data-go=reg]').first.tap()
    page.locator('#hreg [data-hadd]').tap()
    page.locator('#he_pw').fill('１２３４５')
    for i, (name, species) in enumerate(PLAYERS):
        if i:
            page.locator(f'[data-heo="{i}"]').tap()
        page.locator(f'#he_m{i}').fill(name)
        page.locator(f'[data-hsp="{i}"]').tap()
        page.locator(f'#speciesGrid [data-kind="{species}"]').tap()
        page.locator(f'[data-hnb="{i}"][data-d="1"]').tap()
        page.locator(f'[data-ht="{i}"][data-tn="ウィナーズ杯"]').tap()
        if i:
            page.locator(f'[data-ht="{i}"][data-tn="M-1グランプリ"]').tap()
    page.locator('[data-hsave]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    row, = json.loads(value(page))
    assert row['pw'] == '12345' and row['sp'] == [x[1] for x in PLAYERS]
    assert [(x['n'], x['nb']) for x in row['m']] == [(x[0], 1) for x in PLAYERS]
    return row


def example(root):
    """ピクシー with the registered set on the left and the best free choice on the right."""
    rules, left = Rules.of(root), tuple(species for _, species in PLAYERS)
    base = max(rules.total('ピクシー', (*left, p, rules.grand('ピクシー', p), rules.grand('ピクシー', p)))
               for p in rules.names)
    return rules, base, lambda points: f"{points:g}{rules.mark('j2', points)}"


def score(page, root):
    graph = page.locator('#res .affGraph')
    expect(graph).to_be_visible()
    label = graph.get_attribute('aria-label')
    # One 共通Ⅲ, one 共通Ⅱ and ★3 are added.
    rules, base, shown = example(root)
    assert shown(base) in label and shown(base + rules.gain(1, 1, 3)) in label, label
    plan = json.loads(value(page, 'lmf_aisho_v1'))
    assert [plan[k] for k in ('p1', 'g1', 'g2')] == [x[1] for x in PLAYERS]
    assert [int(plan[k]) for k in ('a3', 'a2', 'an')] == [1, 1, 3]


def journey(page, url, out, old):
    page.goto(url)
    row = register(page)
    if old:
        page.locator('#hq').fill('アカ')
    else:
        page.locator('#hfb').tap()
        page.locator('#familyFind summary').tap()
        for i, text in enumerate(['ｱｶ', 'シロ', 'ドラゴン']):
            page.locator(f'[data-family="{i}"]').fill(text)
        page.locator('[data-family-done]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    page.locator('#hl [data-hopen]').tap()
    page.locator('#setf [data-hput=a]').tap()
    page.locator('#toast button').tap()
    expect(page.locator('#lc')).to_be_visible()
    if not old:
        page.wait_for_function("history.state?.level===1 && history.state.tab==='plan'")
        page.evaluate("new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))")
        assert page.evaluate('scrollY') == 0
        capture(page, out, 'child')
    page.locator('#lc [data-c=ピクシー]').tap()
    page.locator('#actb [data-opt]').tap()
    if page.locator('#comboDialog[open]').count():
        page.locator('[data-combo-pick="0"]').tap()
    score(page, Local.folder)
    capture(page, out, 'before' if old else 'current')
    assert json.loads(value(page)) == [row]


def migrate(page, url, out, before):
    Local.folder = before
    journey(page, url, out, True)
    raw = value(page)
    page.goto(url + '?backup=1#transfer')
    page.locator('[data-hexp]').tap()
    code = page.locator('#hcode').input_value()
    assert json.loads(code)['units'] == json.loads(raw)
    Local.folder = ROOT
    page.goto(url + '?upgrade=1#plan')
    score(page, ROOT)
    assert value(page) == raw
    page.goto(url + '?upgrade=2#restore')
    page.locator('#htext').fill(code)
    page.locator('[data-himp]').tap()
    expect(page.locator('#restorePreview')).to_be_visible()
    expect(page.locator('[data-happly]')).to_be_disabled()
    assert value(page) == raw
    return code


def restore_to_empty(page, url, code):
    page.goto(url + '#restore')
    assert value(page) is None
    page.locator('#htext').fill(code)
    page.locator('[data-himp]').tap()
    expect(page.locator('#restorePreview')).to_be_visible()
    assert value(page) is None
    page.locator('[data-happly]').tap()
    expect(page.locator('#hmsg')).to_contain_text('復元しました')
    assert json.loads(value(page)) == json.loads(code)['units']
    page.locator('[data-hv=list]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)


def manual_reload(page, url):
    page.goto(url)
    page.locator('#home [data-direct-manual]').first.tap()
    page.locator('#he_m0').fill('再開用')
    page.locator('#he_pw').fill('１２，３４５')
    page.locator('#he_pw').fill('４７８x９')
    expect(page.locator('#he_pw')).to_have_value('12345')
    page.locator('[data-hnb="0"][data-d="1"]').tap()
    page.locator('[data-heo="1"]').tap()
    page.locator('#he_m1').fill('祖父の名前')
    page.reload()
    assert value(page) is None
    other = page.context.new_page()
    other.goto(url)
    assert other.evaluate('k=>sessionStorage.getItem(k)', DRAFT) is None
    other.close()
    if not page.locator('#home').is_visible():
        page.locator('#nav [data-tab=home]').tap()
    page.locator('#home [data-direct-manual]').first.tap()
    expect(page.locator('#he_m1')).to_have_value('祖父の名前')
    expect(page.locator('#he_pw')).to_have_value('12345')
    page.locator('[data-hsave]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    assert json.loads(value(page))[0]['m'][0]['nb'] == 1
    assert page.evaluate('k=>sessionStorage.getItem(k)', DRAFT) is None
    page.locator('#hl [data-hopen]').tap()
    expect(page.locator('#toast.on')).to_have_count(0)
    power = page.locator('#hqpw')
    for text, saved in [('４７８x９', '12345'), ('12345678', '12345'),
                        ('1,234,567', '1234567'), ('-235玉', '1234567'),
                        ('３６，５７１', '36571')]:
        power.fill(text)
        power.blur()
        expect(power).to_have_value(saved)
        page.wait_for_function("v=>JSON.parse(localStorage.lmf_hiden_v1)[0].pw===v", arg=saved)
    page.locator('#sh_set .shx').tap()
    raw = value(page)
    page.locator('[data-hv=reg]').tap()
    page.locator('#hreg [data-hadd]').tap()
    page.locator('#he_m0').fill('再開用')
    page.locator('[data-hsave]').tap()
    expect(page.locator('[data-hsave]')).to_contain_text('別個体')
    assert value(page) == raw
    page.locator('[data-hcancel]').tap()
    assert page.evaluate('k=>sessionStorage.getItem(k)', DRAFT) is None


def help_links(page, url):
    raw = value(page)
    page.locator('#nav [data-tab=home]').tap()
    page.locator('#hd a[data-guide]').tap()
    page.locator('.short-help a').filter(has_text='共通').tap()
    expect(page.locator('#title')).to_contain_text('共通')
    page.locator('#tocLink').tap()
    page.locator('.short-help a').filter(has_text='読み取り結果').tap()
    expect(page.locator('#topic')).to_have_attribute('data-page', 'detail')
    page.locator('#guideJump summary').tap()
    page.locator('#jumpRows a').filter(has_text='撮った写真をまとめて選ぶ').tap()
    expect(page.locator('#title')).to_contain_text('撮った写真をまとめて選ぶ')
    expect(page.locator('#topic')).to_have_attribute('data-page', 'detail')
    page.locator('#tocLink').tap()
    page.locator('.short-help a').filter(has_text='共通Ⅲ・Ⅱが多い親を探したい').tap()
    expect(page.locator('#title')).to_contain_text('共通')
    expect(page.locator('#title')).to_contain_text('ノーブル')
    page.locator('header a[aria-label="あつ～るのホームへ"]').tap()
    expect(page.locator('#home')).to_be_visible()
    assert page.url.startswith(url) and value(page) == raw


def search(page, url):
    # The same components in different slots must not satisfy a three-role query.
    rows = []
    for i, (gf, gm) in enumerate([('近距離適性', '砂漠適性'), ('砂漠適性', '近距離適性')]):
        members = [dict(n=name, t=['ウィナーズ杯'] + (['M-1グランプリ'] if j else []),
                        nb=2, ld=[], bm=[]) for j, (name, _) in enumerate(PLAYERS)]
        members[0]['dc'] = [dict(k='ノーブル', n='無敗の力', s=2)]
        members[1].update(mpw='47586', fx=[dict(n=gf, s=2)])
        members[2]['fx'] = [dict(n=gm, s=2)]
        rows.append(dict(n='別名' + str(i), id='r' + str(i), m=members, sp=[x[1] for x in PLAYERS]))
    page.goto(url)
    page.evaluate("r => localStorage.setItem('lmf_hiden_v1', JSON.stringify(r))", rows)
    page.goto(url + '?search=1#list')
    page.locator('#hfb').tap()
    page.locator('#familyFind summary').tap()
    for i, q in enumerate(['はむ', '近距離', '砂漠']):
        page.locator(f'[data-family="{i}"]').fill(q)
    page.locator('[data-family-done]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    page.locator('#hl [data-hopen=r0]').tap()
    page.locator('#setf [data-hedit]').tap()
    expand = page.locator('#hed [data-edit-bulk="0"]')
    expect(expand).to_have_attribute('aria-expanded', 'false')
    expand.tap()
    expect(expand).to_have_attribute('aria-expanded', 'true')
    page.locator('[data-hnb="0"][data-d="1"]').tap()
    page.locator('[data-heo="1"]').tap()
    page.locator('[data-mpw="he|1"]').fill('誤入力')
    page.locator('[data-hsave]').tap()
    expect(page.locator('#hed')).to_be_hidden()
    first, second = json.loads(value(page))
    assert first['m'][0]['nb'] == first['m'][0]['dc'][0]['s'] == 3
    assert first['m'][1].get('mpw') == '47586'
    assert rows[1] == second
    page.locator('#sh_set .shx').tap()
    page.locator('#hq').fill('無敗の力')
    expect(page.locator('#hl')).to_contain_text('無敗の力 ★3')
    page.locator('#hfb').tap()
    page.locator('#hfs [data-uxfilter=shared][data-v=II]').tap()
    expect(page.locator('#hfs [data-hf="ウィナーズ杯"] small')).to_have_text('0')
    expect(page.locator('#hfs [data-hf="M-1グランプリ"] small')).to_have_text('1')
    page.locator('#hfs [data-hf="M-1グランプリ"]').tap()
    expect(page.locator('#hfg')).to_have_text('1件を見る')


def conflicting_pick(page, url, side):
    row = dict(id='r', n='アカ', sp=[x[1] for x in PLAYERS],
               m=[dict(n=n, nb=1, t=['ウィナーズ杯']) for n, _ in PLAYERS])
    page.goto(url)
    page.evaluate("r => localStorage.setItem('lmf_hiden_v1', JSON.stringify([r]))", row)
    page.goto(url + '?filter=1#plan')
    page.locator('#lc [data-c=ピクシー]').tap()
    page.locator('#ph [data-pickset]').tap()
    page.locator('#ph [data-sheet=flt]').tap()
    if side == 'a':
        page.locator('[data-od=f2] summary').tap()
        page.locator('#fx [data-ex=ハム]').tap()
        message = '対象外'
    else:
        page.locator('[data-od=f4] summary').tap()
        page.locator('#gm2').select_option('same')
        message = '自由に選ぶ'
    page.locator('#sh_flt .shx').tap()

    def check():
        expect(page.locator('#toast')).to_contain_text(message)
        plan = json.loads(value(page, 'lmf_aisho_v1'))
        assert not plan['unit'][side]
        assert all(int(plan[side + k]) == 0 for k in ('3', '2', 'n'))
        assert not plan['hd'][side]

    page.locator('#nav [data-tab=hold]').tap()
    if not page.locator('#hvl').is_visible():
        page.locator('[data-hv=list]').tap()
    page.locator('#hl [data-hopen=r]').tap()
    page.locator(f'#setf [data-hput={side}]').tap()
    check()
    page.locator('#sh_set .shx').tap()
    page.locator('#nav [data-tab=plan]').tap()
    if side == 'b':
        page.locator('#plan [data-act=p2]').tap()
    page.locator(f'#ph [data-hpick={side}]').tap()
    page.locator(f'#hl [data-hput={side}]').tap()
    check()


def review(page, url, out):
    page.goto(url)
    page.locator('#home [data-go=reg]').first.tap()
    # Published example with a hidden name. No authority to add a set until reviewed.
    image = ROOT / 'guide' / 'guide-game-legacy-first.png'
    page.locator('#hshot').set_input_files(dict(name='audit-private.png', mimeType='image/png',
                                                buffer=image.read_bytes()))
    page.wait_for_function("localStorage.getItem('lmf_hiden_draft') !== null", timeout=60000)
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    assert not value(page)
    capture(page, out, 'review')
    page.reload()
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    assert not value(page)
    power = page.locator('#rvp0')
    power.fill('３６，５７１')
    power.fill('３６x５７１')
    expect(power).to_have_value('36571')
    # Confirm only the visible rows. Names/species below are fictional user input.
    for i, (name, _) in enumerate(PLAYERS):
        field = page.locator(f'#rvm0_{i}')
        expect(field).to_have_value('')
        field.tap()
        field.fill(name)
        if i < 2:
            expect(page.locator('[data-rvsave]')).to_be_disabled()
    for i, (_, species) in enumerate(PLAYERS):
        page.locator(f'[data-irpick="0|{i}|sp"]').tap()
        if i == 0:
            # A delayed redraw after blurring the name must leave the picker open.
            page.wait_for_timeout(250)
        page.locator(f'[data-irvalue="{species}"]').tap()
    assert not value(page)
    expect(page.locator('[data-rvsave]')).to_be_enabled()
    page.locator('[data-rvsave]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    row, = json.loads(value(page))
    assert row['sp'] == [x[1] for x in PLAYERS]
    assert [m['n'] for m in row['m']] == [x[0] for x in PLAYERS]
    assert row['pw'] == '36571'
    assert 'audit-private' not in value(page)
    expected = [{'丈夫さ': 2, '中距離適性': 3, '零距離技（赤）': 1},
                {'ライフ': 2, '遠距離適性': 2, '近距離技（白）': 1}, {}]
    assert [{e['n']: e['s'] for e in m.get('fx', [])} for m in row['m']] == expected
    page.locator('#hfb').tap()
    page.locator('#familyFind summary').tap()
    for i, text in enumerate(['中距離', '遠距離', '雪']):
        page.locator(f'[data-family="{i}"]').fill(text)
    page.locator('[data-family-done]').tap()
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    page.locator('#hl [data-hopen]').tap()
    page.locator('#setf [data-hput=a]').tap()
    page.locator('#toast button').tap()
    page.locator('#lc [data-c=ピクシー]').tap()
    page.locator('#actb [data-opt]').tap()
    page.locator('[data-combo-pick="0"]').tap()
    expect(page.locator('#res .affGraph')).to_be_visible()
    label = page.locator('#res .affGraph').get_attribute('aria-label')
    _, base, shown = example(ROOT)
    assert label.count(shown(base)) == 2, label


def power_image(page, url):
    page.goto(url + '#reg')
    page.locator('#hshot').set_input_files(ROOT / 'guide' / 'guide-game-select.png')
    slot = page.locator('[data-slotpw="0"]')
    expect(slot).to_have_value('12345', timeout=60000)
    expect(page.locator('[data-slotpw]')).to_have_count(1)
    slot.fill('-235玉')
    expect(slot).to_have_value('12345')
    slot.fill('1,234,567')
    slot.blur()
    expect(slot).to_have_value('1234567')
    page.reload()
    expect(slot).to_have_value('1234567')
    assert not value(page)


def rejected_images(page, url):
    # Application screens contain numbers, coloured cards and annotated boxes
    # that should not be mistaken for a selection screen in the game.
    pictures = [ROOT / 'icon-192-v2.png']
    pictures.extend(ROOT / 'guide' / 'v7' / f'guide-{name}.webp' for name in (
        'home-reg', 'inventory-list', 'plan-gauge', 'reg-current', 'family',
        'plan-compare', 'group-create'))
    page.goto(url + '#reg')
    page.locator('#hshot').set_input_files(pictures)
    key = 'lmf_hiden_draft'
    expect(page.locator('[data-rvcancel]')).to_be_visible(timeout=60000)
    assert not value(page)
    expect(page.locator('[data-rvsave]')).to_have_count(0)
    expect(page.locator('[data-slotpw]')).to_have_count(0)
    expect(page.locator('#hrev .bad')).to_have_count(len(pictures))
    thumb = page.locator('#hrev .bad img').first.get_attribute('src')
    # Reload flushes any pending draft. Unrelated pictures must not persist.
    page.reload()
    assert value(page, key) is None
    assert not value(page)
    page.goto(url + '?mixed=1#reg')
    page.locator('#hshot').set_input_files([pictures[2], ROOT / 'guide' / 'guide-game-select.png'])
    expect(page.locator('[data-slotpw]')).to_have_value('12345', timeout=60000)
    expect(page.locator('#hrev .bad')).to_have_count(1)
    page.reload()
    draft = json.loads(value(page, key))
    assert not draft['items'] and len(draft['slots']) == 1
    assert not any(b.get('im') for b in draft.get('bad', []))
    expect(page.locator('[data-slotpw]')).to_have_value('12345')
    page.locator('[data-rvcancel]').tap()
    assert value(page, key) is None
    assert not value(page)
    # Older releases could leave an orphan draft with just an unrelated picture.
    page.evaluate("""([k, im]) => localStorage.setItem(k, JSON.stringify({
        t:Date.now(), items:[], slots:[], bad:[{why:'対象外', im}]
    }))""", [key, thumb])
    page.reload()
    expect(page.locator('#hrev .bad img')).to_have_count(0)
    page.locator('[data-rvcancel]').tap()
    assert value(page, key) is None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--before', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--width', type=int, choices=SIZES)
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    if args.before:
        original = (args.before / 'index.html').read_bytes()
        assert hashlib.sha256(original).hexdigest() == '5d8021bb2a3bdcc568632068f240ade89e5df45fdac6fca4a904d2fe714731c3'
    with ThreadingHTTPServer(('127.0.0.1', 0), Local) as server, sync_playwright() as pw:
        Thread(target=server.serve_forever, daemon=True).start()
        url = f'http://127.0.0.1:{server.server_port}/'
        browser = pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for width in ([args.width] if args.width else SIZES):
                if args.before:
                    with screen(browser, width, url) as page:
                        code = migrate(page, url, args.out, args.before)
                    with screen(browser, width, url) as page:
                        restore_to_empty(page, url, code)
                with screen(browser, width, url) as page:
                    journey(page, url, args.out, False)
                with screen(browser, width, url) as page:
                    manual_reload(page, url)
                    help_links(page, url)
                with screen(browser, width, url) as page:
                    search(page, url)
                for side in ('a', 'b'):
                    with screen(browser, width, url) as page:
                        conflicting_pick(page, url, side)
                with screen(browser, width, url) as page:
                    review(page, url, args.out)
                with screen(browser, width, url) as page:
                    power_image(page, url)
                with screen(browser, width, url) as page:
                    rejected_images(page, url)
                print(width, 'OK', 'including upgrade' if args.before else 'current only', flush=True)
        finally:
            browser.close()
            server.shutdown()


if __name__ == '__main__':
    main()
