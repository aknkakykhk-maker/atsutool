"""開いた回数（イン数）が、決めた時だけ1回送られ、認めた端末にだけ数字が出るかを見る。

公開先の名前のまま手元のファイルを開き、数をためる所への通信は全部ここで受ける。本物の数には足さない。

python tests/open_count.py [--engine webkit] [--out 空のフォルダー]
"""
import argparse
import json
import mimetypes
import shutil
from pathlib import Path
from urllib.parse import unquote, urlsplit

from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, sample, serve

HOST = 'https://aknkakykhk-maker.github.io'
SITE = HOST + '/atsutool/'
API = 'https://zrzevudkbgtxlbvmuziy.supabase.co/functions/v1/atsutool-count'
KEY = 'atsu_count_v1'
MIN = 60_000
FITS = """()=>{const b=document.querySelector('#inInfo'),r=b.getBoundingClientRect(),bad=[];
  if(r.left<0||r.right>innerWidth||r.top<0||r.bottom>innerHeight)bad.push('窓が画面からはみ出す');
  for(const e of b.querySelectorAll('h2,small,dt,dd,p,button')){
    const q=document.createRange();q.selectNodeContents(e);const t=q.getBoundingClientRect(),c=(e.closest('.inNums div')||b).getBoundingClientRect();
    if(t.left<c.left-.5||t.right>c.right+.5)bad.push('はみ出す '+e.textContent);
    if(/^(DD|DT|H2)$/.test(e.tagName)&&t.height>parseFloat(getComputedStyle(e).fontSize)*2.2)bad.push('2行に割れる '+e.textContent)}
  return bad}"""


class Counter:
    """数をためる所の代わり。来た物を全部残す。"""

    def __init__(self, page):
        self.calls, self.headers, self.status, self.reply, self.down = [], [], 204, {'state': 'none'}, False
        page.route(API, self.take)
        page.route(SITE + '**', self.file)

    def take(self, route):
        request = route.request
        self.calls.append(json.loads(request.post_data))
        self.headers.append((request.method, request.all_headers()))
        if self.down:
            return route.abort()
        cors = {'Access-Control-Allow-Origin': HOST}
        if self.calls[-1]['t'] == 'open':
            return route.fulfill(status=self.status, headers=cors)
        reply = self.reply(self.calls[-1]) if callable(self.reply) else self.reply
        route.fulfill(status=200, headers=cors, content_type='application/json', body=json.dumps(reply))

    def file(self, route):
        name = unquote(urlsplit(route.request.url).path).removeprefix('/atsutool/') or 'index.html'
        path = ROOT/name
        if not path.is_file():
            return route.fulfill(status=404)
        route.fulfill(status=200, body=path.read_bytes(), content_type=mimetypes.guess_type(name)[0] or 'application/octet-stream')

    def take_all(self):
        got, self.calls = self.calls, []
        return got


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    parser.add_argument('--out')
    args = parser.parse_args()
    out = Path(args.out) if args.out else None
    if out:
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
    with sync_playwright() as pw:
        browser = getattr(pw, args.engine).launch()

        def fresh(width=390, height=844):
            context = browser.new_context(viewport=dict(width=width, height=height), is_mobile=True, has_touch=True,
                                          locale='ja-JP', timezone_id='America/New_York', device_scale_factor=2)
            page = context.new_page()
            errors = []
            page.on('pageerror', lambda e: errors.append(str(e)))
            return context, page, Counter(page), errors

        state = lambda page: json.loads(page.evaluate(f"localStorage.getItem('{KEY}')||'{{}}'"))
        change = lambda page, **v: page.evaluate(f"v=>localStorage.setItem('{KEY}',JSON.stringify({{...JSON.parse(localStorage.getItem('{KEY}')||'{{}}'),...v}}))", v)
        ready = lambda page: page.locator('#home .easyChoices').wait_for()

        def visit(page, wait=2600):
            page.goto(SITE + '?t=1')
            ready(page)
            page.wait_for_timeout(wait)

        def eye(page, hidden):
            page.evaluate("h=>{Object.defineProperty(document,'hidden',{configurable:true,get:()=>h});document.dispatchEvent(new Event('visibilitychange'))}", hidden)

        # 公開先でない所では、何も送らない
        server, local = serve(ROOT)
        context, page, box, errors = fresh()
        sent = []
        page.on('request', lambda r: sent.append(r.url))
        page.goto(local)
        ready(page)
        page.wait_for_timeout(2600)
        for _ in range(6):
            page.locator('#hd .hdh0>img').tap()
        assert page.locator('#inInfo').count() == 0 and not box.calls
        assert all(u.startswith((local, 'data:', 'blob:')) for u in sent), sent
        assert page.evaluate(f"localStorage.getItem('{KEY}')") is None
        context.close()
        server.shutdown()

        # 1回目、開き直し、30分、次の日。日付は日本時間
        context, page, box, errors = fresh()
        page.goto(SITE)
        page.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)', sample(5))
        before = page.evaluate("JSON.stringify(Object.entries(localStorage).filter(([k])=>k.startsWith('lmf_')).sort())")
        ready(page)
        page.wait_for_timeout(2600)
        assert box.take_all() == [{'t': 'open', 'd': 1, 'n': 1}]
        method, head = box.headers[0]
        assert method == 'POST' and head['content-type'].startswith('text/plain') and head.get('origin') == HOST, head
        assert 'cookie' not in head and 'authorization' not in head and 'apikey' not in head and 'referer' not in head, head
        today = page.evaluate("new Date(Date.now()+9*36e5).toISOString().slice(0,10)")
        assert state(page)['day'] == today
        visit(page)
        assert box.take_all() == []
        change(page, at=page.evaluate('Date.now()') - 29 * MIN)
        visit(page)
        assert box.take_all() == []
        # 離れる時の時刻から数えるので、ページを離れた後に時刻を戻す
        gap = lambda minutes, **v: (page.goto('about:blank'), page.goto(SITE + 'version.json'), change(page, at=page.evaluate('Date.now()') - minutes * MIN, **v))
        gap(31)
        visit(page)
        assert box.take_all() == [{'t': 'open', 'd': 0, 'n': 0}]
        gap(600, day='2026-12-31')
        visit(page)
        assert box.take_all() == [{'t': 'open', 'd': 1, 'n': 0}]
        gap(-600)  # 端末の時計を戻した時も、次の1回を数える
        visit(page)
        assert box.take_all() == [{'t': 'open', 'd': 0, 'n': 0}]

        # 開いたまま離れて戻る
        eye(page, True)
        change(page, at=page.evaluate('Date.now()') - 10 * MIN)
        eye(page, False)
        page.wait_for_timeout(2200)
        assert box.take_all() == []
        eye(page, True)
        change(page, at=page.evaluate('Date.now()') - 40 * MIN)
        eye(page, False)
        page.wait_for_timeout(2200)
        assert box.take_all() == [{'t': 'open', 'd': 0, 'n': 0}]

        # つながらない時は何も出さず、次に開いた時に数える
        for down, status in ((True, 204), (False, 503)):
            gap(45)
            box.down, box.status = down, status
            visit(page)
            assert box.take_all() == [{'t': 'open', 'd': 0, 'n': 0}]
            page.locator('#nav [data-tab=plan]').tap()
            expect(page.locator('#vplan')).to_be_visible()
            page.locator('#nav [data-tab=home]').tap()
            ready(page)
            box.down, box.status = False, 204
            visit(page)
            assert box.take_all() == [{'t': 'open', 'd': 0, 'n': 0}]
        after = page.evaluate("JSON.stringify(Object.entries(localStorage).filter(([k])=>k==='lmf_hiden_v1').sort())")
        assert json.loads(after)[0] in json.loads(before), '手持ちの保存が変わった'

        # 見る画面。4回では開かない。番号を認めるまで、数字は出ない
        icon = page.locator('#hd .hdh0>img')

        def five():
            page.wait_for_timeout(4100)  # 前に押した分と続けて数えない
            for _ in range(5):
                assert page.locator('#inInfo[open]').count() == 0
                icon.tap()

        assert icon.get_attribute('role') is None and icon.get_attribute('alt') == ''
        for _ in range(4):
            icon.tap()
        assert page.locator('#inInfo').count() == 0
        box.reply = lambda m: {'state': 'none'} if m['t'] == 'view' else {'state': 'wait', 'code': '048213'}
        icon.tap()
        expect(page.locator('#inInfo .inCode')).to_have_text('048 213')
        assert page.locator('.inNums').count() == 0 and not page.evaluate(FITS), page.evaluate(FITS)
        calls = box.take_all()
        assert [c['t'] for c in calls] == ['view', 'ask'] and calls[0]['k'] == calls[1]['k'] and len(calls[0]['k']) == 64
        if out:
            page.screenshot(path=out/'wait.png')
        page.locator('#inInfo button').tap()
        assert icon.get_attribute('role') is None
        box.down = True
        five()
        expect(page.locator('#inBody')).to_contain_text('つながりませんでした')
        page.locator('#inInfo button').tap()
        box.down, box.reply = False, {'state': 'full'}
        five()
        expect(page.locator('#inBody')).to_contain_text('今は番号を出せません')
        page.locator('#inInfo button').tap()
        box.reply = dict(state='ok', day=today, since='2027-01-03', today=[12, 8], yesterday=[30, 21], total=[512, 140])
        five()
        expect(page.locator('.inNums .n')).to_have_text(['12', '30', '512'])
        expect(page.locator('.inNums .p')).to_have_text(['8人', '21人', '140人'])
        expect(page.locator('#inBody')).to_contain_text('2027/01/03から数えています')
        if out:
            page.screenshot(path=out/'ok.png')
        page.locator('#inInfo button').tap()
        assert {c['k'] for c in box.take_all()} == {calls[0]['k']}
        # 認めた端末は、もう数えない。読み直しても、1回押せば見られる
        gap(90)
        visit(page)
        assert box.take_all() == []
        page.locator('#hd [role=button]').tap()
        expect(page.locator('.inNums .n').first).to_have_text('12')
        page.locator('#inInfo button').tap()
        # やめさせた端末には、番号だけが出る
        box.reply = lambda m: {'state': 'none'} if m['t'] == 'view' else {'state': 'wait', 'code': '999001'}
        page.locator('#hd [role=button]').tap()
        expect(page.locator('#inInfo .inCode')).to_have_text('999 001')
        assert page.locator('.inNums').count() == 0 and not state(page)['ok'] and icon.get_attribute('role') is None
        assert not errors, errors
        context.close()
        print(args.engine, '数え方と見る画面 ok')

        # 日本時間の日付。ほかの国の時計でも、日本の0時で替わる
        for moment, want in (('2027-01-03T14:59:00Z', '2027-01-03'), ('2027-01-03T15:01:00Z', '2027-01-04')):
            context, page, box, errors = fresh()
            page.clock.install(time=moment)
            visit(page)
            assert state(page)['day'] == want, (moment, state(page))
            context.close()

        # 大きさごとに、番号と大きな数が収まる
        for width, height in ((320, 568), (360, 640), (390, 664), (430, 932)):
            context, page, box, errors = fresh(width, height)
            visit(page, 0)
            change(page, k='ab' * 32, ok=True)
            for name, reply in (('wait', {'state': 'wait', 'code': '888888'}),
                                ('small', dict(state='ok', since=None, today=[0, 0], yesterday=[0, 0], total=[0, 0])),
                                ('large', dict(state='ok', since='2027-01-03', today=[1234, 987], yesterday=[88888, 12345], total=[1234567, 234567]))):
                box.reply = reply
                change(page, ok=True)
                page.locator('#hd .hdh0>img').tap()
                page.locator('#inInfo .inCode, #inInfo .inNums').wait_for()
                bad = page.evaluate(FITS)
                assert not bad, (width, name, bad)
                if out:
                    page.screenshot(path=out/f'{name}-{width}.png')
                page.locator('#inInfo button').tap()
            assert not errors, errors
            context.close()
            print(args.engine, width, 'ok')
        browser.close()


if __name__ == '__main__':
    main()
