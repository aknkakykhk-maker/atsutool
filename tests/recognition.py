"""Run with python tests/recognition.py [--site .] [--baseline /path/to/prior-checkout].
Chromium plus Python Playwright are needed. No upload, trained models or private files.
"""
import argparse
import json
import shutil
import threading
from collections import Counter
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
# Hand-transcribed visible cards only. Masked sections and partial cards are intentionally absent.
LABELS = {
    'legacy-first': [(0, '能力', '丈夫さ', 2), (0, '間合い', '中距離適性', 3), (0, '技', '零距離技（赤）', 1),
                     (1, '能力', 'ライフ', 2), (1, '間合い', '遠距離適性', 2), (1, '技', '近距離技（白）', 1)],
    'legacy-next': [(1, '能力', 'ライフ', 2), (1, '間合い', '遠距離適性', 2), (1, '技', '近距離技（白）', 1),
                    (2, 'ロード', '皓白の先導者', 4), (2, 'ノーブル', '高貴なる幻霊', 3)],
    'detail-first': [(0, '能力', 'かしこさ', 2), (0, '間合い', '遠距離適性', 2), (0, '技', '遠距離技（赤）', 1)],
    'detail-next': [(1, '能力', '丈夫さ', 2), (1, '間合い', '遠距離適性', 3), (1, '技', '零距離技（黄）', 1),
                    (2, '能力', 'かしこさ', 2), (2, '間合い', '中距離適性', 3), (2, '技', '中距離技（黒）', 1)],
    'detail-last': [(2, '能力', 'かしこさ', 2), (2, '間合い', '中距離適性', 3), (2, '技', '中距離技（黒）', 1),
                    (2, 'ノーブル', '高貴なる幻霊', 5)],
    'select': [],
}
POWERS = {'detail-first': [0, 1], 'detail-next': [0, 1, 2], 'detail-last': [0, 2], 'select': [0]}
HARNESS = """
window.recHarness = {
  SHOT, runShots, rgCards, ucnt, buildReviewedUnit, detailDraft, foldDetails, IC, faceQuery, hnorm,
  sameFamilyOption:g=>sameFamilyOption(g), matchScreens:(a,b)=>matchScreens(a,b),
  setLibrary:rows=>{HL=rows.map(hnorm)}, library:()=>HL,
  review:()=>RV, reset:()=>{clearTimeout(dT); RV=null},
  setReview:s=>{clearTimeout(dT);RV={items:[s],busy:false,slots:[],bad:[]};match(RV.items);goHold('reg');renderRev()}
};
"""


class Handler(SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


@contextmanager
def site(browser, root, mobile=False, warm=True):
    server = ThreadingHTTPServer(('127.0.0.1', 0), partial(Handler, directory=str(root)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    context = browser.new_context(locale='ja-JP', has_touch=mobile, is_mobile=mobile, viewport={'width': 390, 'height': 950}, device_scale_factor=2)
    page = context.new_page()
    page.set_default_timeout(5000)
    url = f'http://127.0.0.1:{server.server_port}/'
    html = (root / 'index.html').read_text()
    marker = 'async function runShots(files,tgt)'
    assert html.count(marker) == 1
    html = html.replace(marker, HARNESS + marker)
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))

    def serve(route):
        target = route.request.url
        if target == url + 'index.html':
            route.fulfill(content_type='text/html', body=html)
        elif target.startswith('https://fonts.googleapis.com/') and route.request.resource_type=='stylesheet':
            route.fulfill(content_type='text/css', body='')
        elif target.startswith((url, 'data:', 'blob:')):
            route.continue_()
        else:
            errors.append('Non-local request attempted')
            route.abort()

    page.route('**/*', serve)
    try:
        page.goto(url + 'index.html#reg')
        if warm:
            start(page)
        yield page
        assert not errors, errors
    finally:
        context.close()
        server.shutdown()
        server.server_close()


def start(page):
    page.evaluate('(' + Path(__file__).with_suffix('.js').read_text() + ')()')


def public(page, baseline=False, verbose=False, original_only=False):
    variants = ['original'] if original_only else ['original', 'small', 'dark', 'bright']
    for v in variants:
        ms = 0
        matching = wrong = withheld = unrecovered = power = power_errors = masked = 0
        for name, expected in LABELS.items():
            row = page.evaluate('([n,v])=>recTest.read(n,v)', [name, v])
            if verbose:
                print(json.dumps(row, ensure_ascii=False), flush=True)
            ms += row['ms']
            # Match each physical card once. A category-only Noble is valid if it
            # corresponds to an otherwise unmatched card with the same owner and star.
            actual = Counter(tuple(card) for card in row['cards'])
            correct = Counter(expected)
            hits = actual & correct
            partials = Counter()
            for (owner, kind, _, stars), count in (correct - hits).items():
                if kind == 'ノーブル':
                    partials[owner, kind, kind, stars] += count
            partial = (partials & (actual - hits)).total()
            matching += hits.total()
            withheld += partial
            wrong += actual.total() - hits.total() - partial
            unrecovered += correct.total() - hits.total()
            masked += sum(bool(text) for text in row['names'])
            for role in POWERS.get(name, []):
                found = row['powers'][role]
                power += found == '12345'
                power_errors += bool(found and found != '12345')
        print(f"{v} exact={matching}/24 wrong={wrong} category_only={withheld} missed={unrecovered} "
              f"powers={power}/8 wrong_power={power_errors} redacted_text={masked} total_s={ms/1000:.2f}", flush=True)
        if not baseline:
            # All public cards should keep their role, name and star count in every variant.
            assert wrong == power_errors == masked == 0, (v, wrong, power_errors, masked)
            assert matching == sum(map(len, LABELS.values())), (v, matching)
            assert power >= {'original': 8, 'small': 5, 'dark': 7, 'bright': 8}[v], (v, power)


def synthetic(page):
    for options in [{}, {'power':'36,571','name':'アカネ','role':2}, {'boundary':False}, {'tab':1}]:
        row = page.evaluate('spec=>recTest.generated(spec)', options)
        print('generated', options, row, flush=True)
        if options.get('tab') == 1:
            assert row['kind']=='unsupportedDetail'
            continue
        assert row['n'] == options.get('name','ライガー')
        assert row['pw'] == options.get('power','47,892').replace(',','')
        role=options.get('role',1)
        assert row['heads']==[[role,'カエデ','29164']]
        assert len(row['cards'])==9
        assert [role,'地形','火山適性',2] in row['cards']
        if options.get('boundary') is False:
            assert all(v[0] is None for v in row['cards'][:6])
            assert len(row['pending']) == 6 and not row['II']
        else:
            assert [0,'能力','命中',2] in row['cards']
            assert [0,'地形','砂漠適性',3] in row['cards']
            assert [0,'地形','雪山適性',5] in row['cards']
            assert row['II']==['ウィナーズ杯'] and not row['III']
            assert [0,'技','',1] in row['cards']  # unrecognized title
            assert [0,'間合い','',0] in row['cards']  # gold, grey, gold
            assert len(row['pending']) == 2 and not any(x[2]=='迷子の魚' for x in row['cards'])
    # One member cannot contribute twice to a shared tournament.
    assert page.evaluate('''()=>recHarness.ucnt({m:[{nb:0,t:['ウィナーズ杯','ウィナーズ杯']},
        {nb:0,t:[]},{nb:0,t:[]}]})''')=={'II':[],'III':[],'nb':0}
    # Synthetic observations from consecutive views. Names alone must never attach cards.
    join=['complete','reverse','soft-left','soft-right','soft-left-reverse','soft-right-reverse']
    hold=['different-stars','missing-title','identical-games','changed-stat','changed-role',
          'changed-power','edited','insufficient','soft-stat','soft-stars','soft-similar',
          'soft-blur','soft-both','soft-two','soft-wrong','soft-disagree','soft-multiple',
          'soft-rival','soft-edited','soft-left-edited']
    for kind in join+hold:
        outcome = page.evaluate('kind=>recTest.continuation(kind)', kind)
        if kind in join:
            assert outcome == [1,0,[0,5,1],True], (kind,outcome)
        else:
            assert outcome[:2] == [2,6 if kind in ['soft-both','soft-left-edited'] else 5], (kind,outcome)
    print(f'Continuation: {len(join)} joins and {len(hold)} no-merge cases passed', flush=True)
    for kind in ['original','order','empty','stars','name','role','power','edit','choice',
                 'later','low','unread','image','third','draft']:
        outcome=page.evaluate('kind=>recTest.sameFamily(kind)',kind)
        if kind in ('original','order'):
            assert outcome==[1,'mixed',2,False], (kind,outcome)
        else:
            assert outcome==[3 if kind=='third' else 2,'',0,kind=='empty'], (kind,outcome)
    print('Cross-screen family: 2 joins, 1 explicit choice and 12 no-merge cases passed',flush=True)
    unknown = page.evaluate('()=>recTest.unknownTitles()')
    assert len(unknown) == 9 and all(not n and star==2 for _,n,star in unknown), unknown
    print('9 unknown titles with valid stars held for confirmation', flush=True)


def review(page, screens):
    icons = page.evaluate('()=>recTest.faces()')
    assert icons and len(set(icons)) == 3
    def ask(ic):
        return page.evaluate('ic=>recTest.candidates(ic)',ic)
    assert [ask(ic)['choices'] for ic in icons[1:]] == [[],[]]
    page.evaluate('ic=>recTest.seed(ic)',icons[0])
    for key,kind in [('sp','ピクシー'), ('sub','ライガー')]:
        page.locator(f'[data-irpick="0|0|{key}"]').click()
        page.locator(f'[data-irvalue="{kind}"]').click()
    assert page.locator('[data-rvsave]').is_enabled(), page.locator('#hrev').inner_text()
    page.locator('[data-rvsave]').click()
    page.wait_for_function('recHarness.library().length === 1')
    page.reload()
    start(page)
    assert page.evaluate('()=>recHarness.library().map(u=>[u.sp[0],u.sub[0]])') == [['ピクシー','ライガー']]
    matches = [ask(ic) for ic in icons[1:]]
    print('After learning', matches, flush=True)
    for match in matches:
        assert match['choices'] == [['ピクシー','ライガー']] and not match['auto']
    negatives = page.evaluate("""async()=>{const all=Object.values(recHarness.IC).filter(Boolean);
        const hits=await Promise.all(all.map(recTest.candidates));
        return [hits.length,hits.filter(v=>v.choices.length).length,hits.filter(v=>v.auto).length]}""")
    print('Other icons (tested, suggested, auto)', negatives, flush=True)
    assert negatives[2] == 0
    page.evaluate('''ic=>{recTest.seed(ic,true);const s=recHarness.review().items[0];
        s.m[0].n=s.m[0].raw=s.n="見本のそら";s.pw="31570";s.asNew=true;recHarness.setReview(s)}''',icons[2])
    # 前に選んだ種類が、押さなくても入る。本人が選んだ印は付かない。
    page.wait_for_function("""()=>document.querySelector('[data-irpick="0|0|sp"]')?.value === 'ピクシー' &&
        document.querySelector('[data-irpick="0|0|sub"]')?.value === 'ライガー'""", timeout=8000)
    assert page.locator('[data-irrole="0|0"] .autoLine').is_visible()
    assert not page.evaluate('()=>recHarness.review().items[0].sp?.some(Boolean)')
    # Open the actual optional correction form before operating its controls.
    def show_form():
        summary=page.locator('.askForm:has([data-drole]):not([open]) > summary')
        if summary.count():
            summary.click()
    show_form()
    if screens:
        screens.mkdir(exist_ok=True,parents=True)
        page.set_viewport_size({'width':390,'height':1700})
        for key,selector in [('types','[data-types="0"]'),('correction','[data-detailcheck="0|0"]'),('common','.hpShared')]:
            loc=page.locator(selector).first
            loc.evaluate('el=>el.scrollIntoView({block:"center"})')
            loc.screenshot(path=screens/f'review-{key}.png',animations='disabled')
    page.set_viewport_size({'width':320,'height':810})
    assert page.evaluate('() => document.documentElement.scrollWidth <= innerWidth')
    page.locator('[data-drole]').select_option('2')
    page.locator('[data-irguess][data-irtext="森林適性"]').click()
    page.locator('[data-irstar="3"]').click()
    page.locator('[data-irpick="0|0|sp"]').click()
    page.locator('[data-irvalue="ピクシー"]').click()
    assert not page.locator('[data-irrole="0|0"] .autoLine').count()
    assert page.locator('[data-drole]').input_value()=='2' and page.locator('[data-dstar]').input_value()=='3'
    assert page.locator('[data-irpick="0|0|sp"]').get_attribute('value')=='ピクシー'
    assert page.locator('[data-irpick="0|0|sub"]').get_attribute('value')=='ライガー'
    show_form()
    page.locator('[data-irstar="2"]').click()
    page.locator('[data-detailuse]').click()
    assert page.evaluate('()=>recHarness.review().items[0].m[2].fx') == [{'n':'森林適性','s':2,'sT':True}]
    if page.locator('[data-rvall]').count():
        page.locator('[data-rvall]').click()
    page.locator('[data-irread="0|2|p"][data-irtext="36812"]').click()
    page.locator('[data-irread="0|1|n"]').click()
    assert page.evaluate('()=>recHarness.review().items[0].m[2].mpw')=='36812'
    assert page.evaluate('()=>recHarness.review().items[0].m[1].n')=='見本のきいろう'
    field = page.locator('[data-mpw="rv0|2"]')
    for entered,expected in [('ミス','36812'),('４５，９０１','45901'),('12a','45901'),('','')]:
        field.fill(entered)
        field.blur()
        assert field.input_value() == expected
        assert page.evaluate('()=>recHarness.review().items[0].m[2].mpw') == expected
    assert page.evaluate('()=>recHarness.library().length')==1
    page.evaluate("""()=>{const [u]=recHarness.library();recHarness.setLibrary([u,{...u,id:'other',sp:['ハム','','']}])}""")
    conflict = ask(icons[0])
    assert len(conflict['choices']) == 2 and not conflict['auto']
    page.evaluate('()=>recHarness.setLibrary([])')
    assert not ask(icons[1])['choices']
    # Exercise the actual file chooser and the explicit merge of masked detail images.
    page.evaluate('()=>{recHarness.reset();location.hash="reg"}')
    page.reload()
    start(page)
    page.evaluate('''()=>{recHarness.reset();recHarness.setLibrary([])}''')
    files=[str(ROOT/'guide'/('guide-game-detail-'+suffix+'.png')) for suffix in ['first','next','last']]
    page.locator('#hshot').set_input_files(files)
    page.wait_for_function('recHarness.review()?.busy===false',timeout=60000)
    assert page.evaluate('()=>recHarness.review().items.length')==3
    assert page.locator('[data-rvsave]').is_disabled()
    for count in [2,1]:
        button=page.locator('[data-djoin]').first
        holder=button.locator('xpath=..')
        holder.locator('summary').click()
        holder.locator('select').select_option(index=1)
        button.click()
        page.wait_for_function('n=>recHarness.review().items.length===n',arg=count)
    applied=page.evaluate('''()=>recHarness.review().items[0].m.map(x=>[x.fx.length,x.nb])''')
    assert applied==[[3,0],[3,0],[3,5]],applied
    gallery=page.locator('.rvGallery').first
    if not gallery.is_visible():
        page.locator('[data-rvall]').click()
    page.set_viewport_size(dict(width=390,height=1640))
    for mode, name in [('result','reading'),('source','original')]:
        gallery.locator(f'.rgModeTabs [data-rgmode="0|{mode}"]').click()
        if mode=='source':
            gallery.locator('[data-dpics] img').first.wait_for()
            gallery.locator('[data-dpics] img').evaluate_all('a=>Promise.all(a.map(x=>x.decode()))')
        else:
            assert gallery.locator('[data-rgcard]').count() >= 3
        if screens:
            gallery.evaluate('e=>e.scrollIntoView({block:"center"})')
            gallery.screenshot(path=screens/(name+'.png'),animations='disabled')


def selection(page,screens):
    """The public example has one visible face. Blank regions must stay blank."""
    page.set_viewport_size(dict(width=390,height=1500))
    page.locator('#hshot').set_input_files(str(ROOT/'guide/guide-game-select.png'))
    page.wait_for_function('recHarness.review()?.busy===false',timeout=60000)
    slot=page.locator('.slot').filter(has=page.locator('[data-select-family]'))
    slot.wait_for()
    assert slot.locator('.selectionFaces img').count()==1
    assert slot.locator('.selectionFaces i').count()==2
    if screens:
        slot.evaluate('e=>e.scrollIntoView({block:"center"})')
        slot.screenshot(path=screens/'selection.png',animations='disabled')
    slot.locator('[data-select-family]').tap()
    role=page.locator('[data-irrole="0|0"]')
    offer=role.locator('[data-book-suggest="0|0"]')
    offer.first.wait_for()
    # 種類は自動で入り、名前だけはボタンを押すまで空のまま。
    assert role.locator('[data-irpick="0|0|sp"]').get_attribute('value')
    assert not page.evaluate('recHarness.review().items[0].m[0].n')
    if screens:
        role.evaluate('e=>e.scrollIntoView({block:"center"})')
        role.screenshot(path=screens/'face-offer.png',animations='disabled')
    first=offer.first.get_attribute('data-book-id')
    offer.first.tap()
    assert role.locator('[data-irpick="0|0|sp"]').get_attribute('value')
    assert page.evaluate('''()=>{const s=recHarness.review().items[0];
        return [s.book[0],...s.m.slice(1).map((m,i)=>!!(s.book[i+1]||s.sp[i+1]||m.ic))]}''') == [first,False,False]
    assert not page.locator('[data-rgcard]').count()
    print('Selection: 1 explicit choice, 2 masked faces empty, no invented cards.',flush=True)


def assign_selection(page):
    """A nameplate and a separate selection screen stay separate until explicitly paired."""
    page.set_viewport_size(dict(width=320,height=568))
    page.locator('#hshot').set_input_files([ROOT/'guide'/f'guide-game-{n}.png'
                                           for n in ('select','legacy-first')])
    page.wait_for_function('recHarness.review()?.busy===false',timeout=60000)
    page.locator('#rvm0_0').fill('つばさ')
    page.locator('[data-scroll-slot]').tap()
    page.wait_for_timeout(350)  # redraw after a name field loses focus
    button=page.locator('[data-rvslot="0"][data-id="rv:0"]')
    page.wait_for_function('document.querySelector(".slot").getBoundingClientRect().top < innerHeight/2')
    assert button.evaluate('''e=>{
        const b=e.getBoundingClientRect();
        return b.top>=document.querySelector('#top').getBoundingClientRect().bottom &&
               b.bottom<=document.querySelector('#hrev .rvf').getBoundingClientRect().top &&
               e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))
        }'''),button.bounding_box()
    assert button.bounding_box()['y'] < page.locator('[data-select-family="0"]').bounding_box()['y']
    assert not page.evaluate('recHarness.review().items[0].pw')
    button.tap()
    assert not page.locator('[data-scroll-slot]').count()
    offer=page.locator('[data-book-member="0|0"]')
    page.locator('[data-irrole="0|0"] .autoLine em').wait_for()
    assert 'グレイスウィッチ' in offer.inner_text()
    assert page.locator('[data-irpick="0|0|sp"]').get_attribute('value')=='ピクシー'
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_draft||"{}").items?.[0].pw==="12345"')
    page.reload()
    page.locator('[data-irrole="0|0"] .autoLine em').wait_for()
    assert 'グレイスウィッチ' in offer.inner_text()
    assert page.evaluate('''()=>{const s=recHarness.review().items[0];
        return [s.pw,s.m.some((m,i)=>!!(s.sp?.[i]||s.book?.[i])),s.m.slice(1).some(m=>m.altIc)]}
        ''')==['12345',False,False]
    assert page.locator('#rvm0_0').input_value()=='つばさ'
    page.locator('[data-reassign="0"]').tap()
    assert page.evaluate('''()=>{const s=recHarness.review().items[0];
        return [s.pw,s.m.some(m=>m.altIc),s.m[0].n,recHarness.review().slots[0].pw]}
        ''')==['',False,'つばさ','12345']
    assert page.locator('.slot .selectionFaces>div img').count()==1
    button.tap()
    page.locator('[data-irrole="0|0"] .autoLine em').wait_for()
    assert page.locator('#rvm0_0').input_value()=='つばさ'
    assert page.locator('[data-irpick="0|0|sp"]').get_attribute('value')=='ピクシー'
    print('Manual pairing: filled the type from the selected face, kept nickname and unchosen roles after reload.',flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--site', type=Path, default=ROOT)
    p.add_argument('--baseline', type=Path)
    p.add_argument('--only', choices=['public','original','synthetic','review'])
    p.add_argument('--verbose', action='store_true')
    p.add_argument('--screens', type=Path)
    p.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args = p.parse_args()
    with sync_playwright() as pw:
        browser = pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        if args.baseline:
            with site(browser, args.baseline) as before:
                print('Baseline', flush=True)
                public(before, True, args.verbose, args.only == 'original')
        with site(browser, args.site) as page:
            print('Current', flush=True)
            if args.only in (None, 'public', 'original'):
                public(page, False, args.verbose, args.only == 'original')
            if args.only in (None, 'synthetic'):
                synthetic(page)
            if args.only in (None, 'review'):
                review(page, args.screens)
        if args.only in (None, 'review'):
            with site(browser,args.site,mobile=True) as page:
                selection(page,args.screens)
            with site(browser,args.site,mobile=True) as page:
                assign_selection(page)
        browser.close()


if __name__ == '__main__':
    main()
