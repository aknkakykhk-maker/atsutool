"""Run with Python Playwright and Chromium or WebKit. All fixtures are fictional, stored in an isolated context."""
import argparse
import json
import shutil
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright, expect

ROOT = Path(__file__).resolve().parents[1]
WIDTHS = {320: 568, 390: 844, 430: 932}


class Static(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def copyfile(self, source, outputfile):
        try:
            super().copyfile(source, outputfile)
        except (ConnectionResetError, BrokenPipeError):
            # Navigation may abort a speculative resource request.
            pass

    def end_headers(self):
        self.send_header("Cache-Control", "public,max-age=3600")
        super().end_headers()


def serve(directory):
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Static, directory=str(directory)))
    Thread(target=server.serve_forever, daemon=True).start()
    return server, "http://127.0.0.1:%d/" % server.server_port


def sample(n=9):
    names = ['ハム', 'ライガー', 'ドラゴン', 'ピクシー', 'ゴーレム', 'スエゾー', 'ディノ', 'ニャー', 'ガリ', 'ヘンガー', 'ザン']
    rows = []
    for i in range(n):
        sp = [names[(i + j) % len(names)] for j in range(3)]
        members = []
        for j in range(3):
            tours = ['ウィナーズ杯'] if i % 2 == 0 or j < 2 else []
            if j > 0:
                tours.append('M-1グランプリ')
            members.append(dict(n=sp[j], nb=(3 if i % 3 == 0 and j == 0 else 0), t=tours,
                                bm=[dict(n='ムー', s=3)] if j == 1 else [], ld=[],
                                fx=[dict(n=['零距離適性','近距離適性','砂漠適性'][j], s=2)] if i % 2 == 0 else []))
        rows.append(dict(id=f'u{i}', n=sp[0], m=members, sp=sp, ic=[''] * 3, pw=str(12000 + i * 121),
                         **({'grp': '育成用'} if i < 2 else {})))
    return rows


def seed(p, url, n=9):
    p.goto(url)
    p.evaluate("data=>{localStorage.clear();localStorage.setItem('lmf_hiden_v1', JSON.stringify(data))}", sample(n))
    p.goto(url+'?sample=1#list')
    p.locator('#hl [data-hopen]').first.wait_for()


def inventory(p):
    return p.evaluate("JSON.parse(localStorage.getItem('lmf_hiden_v1'))")


def mobile(browser, width, url, output):
    page = browser.new_page(viewport={'width': width, 'height': WIDTHS[width]}, is_mobile=True,
                            has_touch=True, locale='ja-JP', reduced_motion='reduce')
    page.set_default_timeout(4000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response', lambda r: errors.append(r.url) if r.status >= 400 else None)
    l = page.locator

    def tap(selector):
        l(selector).first.tap()

    def check(name, shot=False):
        page.wait_for_timeout(80)
        assert not errors, (name, errors)
        overflow = page.evaluate("""() => {
         function* ancestors(e){while(e=e.parentElement)yield e}
         return [...document.querySelectorAll('button,select,summary,a,input:not([type=file])')]
         .filter(e=>!e.closest('[hidden],.rail,.tableScroll,.qscroll') && e.getClientRects().length)
         .filter(e=>{let r=e.getBoundingClientRect();return r.width>4&&(r.left < -2 || r.right>innerWidth+2)
            && !e.closest('[aria-hidden=true]') && ![...ancestors(e)].some(a=>['auto','scroll'].includes(getComputedStyle(a).overflowX)&&a.scrollWidth>a.clientWidth)})
         .map(e=>e.outerHTML.slice(0,95))
        }""")
        assert not overflow, (width, name, overflow[:3])
        if output and shot:
            page.screenshot(path=output/f'{width}-{name}.png')

    try:
        page.goto(url)
        check('home', True)
        assert not page.evaluate("performance.getEntriesByType('resource').some(x=>x.name.includes('templates-'))")
        tap('#home [data-go=reg]')
        check('reg', True)
        assert page.evaluate("window.__SHOT.ready()")
        tap('#hreg [data-hadd]')
        check('manual')
        l('#he_m0').fill('ハム')
        l('#he_pw').fill('12345')
        tap('[data-hnb="0"][data-d="1"]')
        for i, name in [(1,'ライガー'), (2,'ドラゴン')]:
            l('#sh_set .shb').evaluate('el=>el.scrollTop=el.scrollHeight')
            tap(f'[data-heo="{i}"]')
            expect(l(f'[data-heo="{i}"]')).to_have_attribute('aria-pressed','true')
            assert l(f'#he_m{i}').evaluate("""e=>{
             const {top,bottom}=e.getBoundingClientRect();
             return top>=document.querySelector('.editRoles').getBoundingClientRect().bottom &&
                    bottom<=e.closest('.shb').getBoundingClientRect().bottom
            }"""), (width, i, 'name outside sheet')
            l(f'#he_m{i}').fill(name)
            check('manual-'+str(i),True)
        # A reload immediately after entering the last name must keep all three members.
        page.reload()
        tap('#nav [data-tab=home]')
        tap('#home .resume[data-direct-manual]')
        expect(l('#he_m2')).to_have_value('ドラゴン')
        tap('[data-hsave]')
        l('#hl [data-hopen]').first.wait_for()
        assert [x['n'] for x in inventory(page)[0]['m']] == ['ハム','ライガー','ドラゴン']
        tap('#toast.on button')
        expect(l('#he_m2')).to_be_visible()
        expect(l('#he_m2')).to_have_value('ドラゴン')
        assert not inventory(page)
        page.reload()
        tap('#nav [data-tab=home]')
        tap('#home .resume[data-direct-manual]')
        expect(l('#he_m2')).to_have_value('ドラゴン')
        tap('[data-hsave]')
        l('#hl [data-hopen]').first.wait_for()
        assert [x['n'] for x in inventory(page)[0]['m']] == ['ハム','ライガー','ドラゴン']
        assert inventory(page)[0]['m'][0]['nb']==1
        tap('#hl [data-hopen]')
        check('detail')
        tap('[data-edit-group]')
        l('[data-hgr-input=edit]').fill('練習用')
        tap('[data-hsave]')
        expect(l('.hgrDetail b')).to_have_text('練習用')
        tap('#setf [data-hedit]')
        l('#he_m0').fill('ハム改')
        check('edit',True)
        tap('[data-hsave]')
        expect(l('#seth')).to_have_text('ハム改')
        tap('#sh_set .shx')
        l('#hq').fill('はむ改')
        expect(l('#hl [data-hopen]')).to_have_count(1)
        tap('#hcnt [data-hfc]')
        tap('#hfb')
        tap('#huxquick [data-uxfilter=noble]')
        tap('#hfg')
        expect(l('#hl [data-hopen]')).to_have_count(1)
        check('registered')
        seed(page,url)
        check('list',True)
        tap('#hfb')
        tap('#familyFind summary')
        tap('#hfs [role=switch][data-hfs]')
        tap('#hfg')
        expect(l('#hscope [data-hfs=any]')).to_have_attribute('aria-pressed','false')
        expect(l('#activeFilters')).to_contain_text('3体共通')
        expect(l('#hfb b')).to_have_text('1')
        assert not l('#familyFind').evaluate('e=>e.open')
        assert page.evaluate("""() => {
           const first=document.querySelector('#hl [data-hopen]').getBoundingClientRect();
           const count=document.querySelector('#hcnt').getBoundingClientRect();
           return count.top>=document.querySelector('#top').getBoundingClientRect().bottom-1 &&
                  first.top+44<=document.querySelector('#nav').getBoundingClientRect().top
        }"""), (width, 'filters obscure first match')
        tap('#hfb')
        tap('#familyFind summary')
        tap('#familyFx [data-fxfilter="近距離適性"]')
        expect(l('#hl [data-hopen]')).to_have_count(0)
        tap('#hscope [data-all-off]')
        expect(l('#hl [data-hopen]')).to_have_count(5)
        tap('#hfg')
        tap('#hcnt [data-hfc]')
        tap('#hfb')
        tap('#familyFind summary')
        for i,q in enumerate(['はむ','近距離','砂漠']):
            l(f'[data-family="{i}"]').fill(q)
        expect(l('#hl [data-hopen]')).to_have_count(1)
        check('family',True)
        l('[data-family="1"]').fill('砂漠')
        expect(l('#hl [data-hopen]')).to_have_count(0)
        l('[data-family="1"]').fill('ライガー')
        tap('#familyFx [data-fxfilter="砂漠適性"]')
        tap('[data-family-done]')
        tap('#hfb')
        tap('#huxquick [data-uxfilter=min3]')
        tap('#huxquick [data-uxfilter=min2]')
        tap('#huxquick [data-uxfilter=noble]')
        tap('#hfg')
        expect(l('#hl [data-hopen]')).to_have_count(1)
        check('combo')
        if not l('[data-hgr-multi]').is_visible():
            tap('#groupToggle')
        tap('[data-hgr-multi]')
        expect(l('[data-hgr-check]')).to_have_count(1)
        tap('[data-hgr-op=close]')
        tap('#hcnt [data-hfc]')
        tap('#hfb')
        check('filter',True)
        tap('#hfg')
        if not l('#groupSelect [data-hgr-manage]').is_visible():
            tap('#groupToggle')
        tap('#groupSelect [data-hgr-manage]')
        l('#hgrNew').fill('対戦用')
        check('groups',True)
        tap('[data-hgr-op=create]')
        expect(l('[data-hgr-op=rename]')).to_have_count(2)
        tap('[data-hgr-op=close]')
        if not l('[data-hgr-multi]').is_visible():
            tap('#groupToggle')
        tap('[data-hgr-multi]')
        for i in range(2):
            l('[data-hgr-check]').nth(i).check()
        tap('[data-hgr-op=view]')
        tap('#sh_set .shx')
        expect(l('[data-hgr-check]:checked')).to_have_count(2)
        expect(l('[data-hgr-op=move]')).to_be_disabled()
        l('#hgrMove').select_option('g:対戦用')
        check('move',True)
        tap('[data-hgr-op=move]')
        expect(l('.hgrConfirm li')).to_have_count(2)
        check('confirm')
        page.go_back()
        expect(l('.hgrConfirm')).to_have_count(0)
        expect(l('#hgrDialog')).to_be_visible()
        expect(l('[data-hgr-check]:checked')).to_have_count(2)
        expect(l('#hgrMove')).to_have_value('g:対戦用')
        tap('[data-hgr-op=move]')
        tap('[data-hgr-op=move-confirm]')
        expect(l('[data-hgr-check]')).to_have_count(2)
        assert [x.get('grp') for x in inventory(page)[:2]] == ['対戦用'] * 2
        tap('[data-hgr-op=all]')
        l('#hgrMove').select_option('none')
        tap('[data-hgr-op=move]')
        tap('[data-hgr-op=move-confirm]')
        expect(l('[data-hgr-check]')).to_have_count(9)
        assert not any(x.get('grp') for x in inventory(page))
        tap('[data-hgr-op=tab][data-name=groups]')
        tap('[data-hgr-op=rename][data-name=対戦用]')
        l('#hgrRename').fill('探索用')
        check('rename',True)
        tap('[data-hgr-op=rename-confirm]')
        tap('[data-hgr-op=delete][data-name=探索用]')
        check('delete',True)
        tap('[data-hgr-op=delete-confirm]')
        expect(l('[data-hgr-op=delete]')).to_have_count(1)
        page.go_back()
        expect(l('#hgrDialog')).to_be_hidden()
        expect(l('#hl')).to_be_visible()
        assert len(inventory(page)) == 9
        if not l('[data-hgr-filter]').is_visible():
            tap('#groupToggle')
        l('[data-hgr-filter]').select_option('none')
        check('group-list',True)
        tap('[data-hv=boss]')
        tap('[data-bsc=all]')
        tap('[data-bsel=ムー]')
        check('boss',True)
        tap('#nav [data-tab=plan]')
        check('plan')
        tap('[data-book-open=child]')
        l('#bookQuery').fill('ミタラシ')
        page.go_back()
        expect(l('#monsterBook')).to_be_hidden()
        expect(l('#lc [data-c=ハム]')).to_be_visible()
        tap('#lc [data-c=ハム]')
        check('parents')
        tap('#actb [data-opt]')
        tap('[data-combo-pick="0"]')
        check('result')
        tap('#nav [data-tab=rev]')
        check('reverse')
        tap('#nav [data-tab=ref]')
        check('table-family')
        for sub in ['mon','conv','how','all']:
            tap(f'[data-rt={sub}]')
            check('table-'+sub)
        tap('#nav [data-tab=hold]')
        check('return')
        assert page.evaluate("!sessionStorage.getItem('lmf_manual_tab_v1')")
        tap('[data-hv=reg]')
        tap('#hreg [data-hadd]')
        l('#he_m0').fill('下書きテスト')
        page.wait_for_function("sessionStorage.getItem('lmf_manual_tab_v1')")
        tap('[data-hcancel]')
        assert page.evaluate("!sessionStorage.getItem('lmf_manual_tab_v1')")
        assert len(inventory(page))==9
        tap('[data-tmode=import]')
        def on_screen():
            assert l('#hmsg').evaluate('''e=>{
               const r=e.getBoundingClientRect();
               return r.top>=document.querySelector('#top').getBoundingClientRect().bottom-1 &&
                      r.bottom<=document.querySelector('#nav').getBoundingClientRect().top+1
            }'''),l('#hmsg').bounding_box()
        l('#htext').fill('{"v":1,"units":[')
        tap('[data-himp]')
        expect(l('#hmsg')).to_contain_text('読み取れません')
        on_screen()
        assert len(inventory(page))==9
        extra=dict(sample(1)[0],id='more',n='復元用')
        l('#htext').fill(json.dumps(dict(app='lmf-aisho',v=1,units=[extra]),ensure_ascii=False))
        tap('[data-himp]')
        tap('[data-happly]')
        expect(l('#hmsg')).to_contain_text('10セットに復元しました')
        on_screen()
        check('restored',True)
        tap('#hmsg button')
        expect(l('#hl [data-hopen]')).to_have_count(10)
        assert l('#hl [data-hopen]').first.evaluate('''e=>
            e.getBoundingClientRect().top+80<=document.querySelector('#nav').getBoundingClientRect().top
        '''),l('#hl [data-hopen]').first.bounding_box()
        print(width,'OK',flush=True)
    except Exception:
        if output:
            page.screenshot(path=output/f'error-{width}.png')
        print(errors, page.url, flush=True)
        raise
    finally:
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path)
    parser.add_argument('--width',type=int,choices=WIDTHS)
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(exist_ok=True,parents=True)
    server,url=serve(ROOT)
    with sync_playwright() as pw:
        browser=pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width in ([args.width] if args.width else WIDTHS):
            mobile(browser,width,url,args.out)
        browser.close()
    server.shutdown()
