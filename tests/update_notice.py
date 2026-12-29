"""Exercise a release while the same tab stays open. Uses a cacheable local HTTP server."""
import argparse
from functools import partial
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import shutil
from threading import Thread
from urllib.parse import urlsplit, parse_qs

from playwright.sync_api import sync_playwright, expect
from mobile import ROOT, Static, WIDTHS, sample

current = json.loads((ROOT/'version.json').read_text())
original = (ROOT/'index.html').read_text()
assert "const APP_UPDATED='%s'" % current['updated'] in original
assert ('href="guide.html?v=%s"' % current['version']) in original
assert '?v=' + current['version'] in (ROOT/'guide.html').read_text()
new = dict(version='v99-test', updated='2099/01/01 00:00', message='テスト用の新しいお知らせです。')
prefix, body = original.split('\nconst RELEASE_LOG=', 1)
log_line, suffix = body.split('\n', 1)
history = json.loads(log_line.removesuffix(';'))
assert history[0] == current
assert len({v['version'] for v in history}) == len(history) >= 2
assert all(a['updated'] > b['updated'] for a,b in zip(history,history[1:]))
changed = (prefix.replace(current['version'], new['version']) + '\nconst RELEASE_LOG=' +
           json.dumps([new, *history], ensure_ascii=False) + ';\n' +
           suffix.replace(current['version'], new['version']).replace(current['updated'], new['updated']))


class Release(Static):
    def do_GET(self):
        url = urlsplit(self.path)
        if url.path == '/version.json':
            self.server.checks.append(url.query)
            if self.server.release is None:
                self.send_error(503)
                return
            return self.payload(json.dumps(self.server.release), 'application/json')
        if url.path == '/' and 'refresh' in parse_qs(url.query):
            self.server.downloads.append(url.query)
            return self.payload(self.server.app, 'text/html; charset=utf-8')
        if url.path == '/' and parse_qs(url.query).get('v') == [new['version']]:
            # Reloading the canonical URL after install also serves the new app.
            return self.payload(self.server.app, 'text/html; charset=utf-8')
        super().do_GET()

    def payload(self, value, kind):
        body = value.encode()
        self.send_response(200)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def exercise(browser, width, srv, out):
    url = 'http://127.0.0.1:%d/' % srv.server_port
    p = browser.new_page(viewport={'width':width,'height':WIDTHS[width]},
                         has_touch=True, is_mobile=True, locale='ja-JP', reduced_motion='reduce')
    tag = f'{browser.browser_type.name}-{width}'
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    l = p.locator
    def tap(selector):
        l(selector).tap()
    def shot(name):
        assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        if out:
            p.screenshot(path=out/f'{tag}-{name}.png', animations='disabled')
    srv.release = current
    srv.app = original
    srv.checks, srv.downloads = [], []
    try:
        with p.expect_response(lambda r:'/version.json?' in r.url):
            p.goto(url+'#list')
        assert not errors, errors
        tap('#nav [data-tab=home]')
        expect(l('#updateNotice')).to_be_hidden()
        p.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)',sample(1))
        stored = p.evaluate('localStorage.lmf_hiden_v1')
        shot('home')
        tap('#updateCheck')
        expect(l('#updateTitle')).to_have_text('最新版を使っています')
        expect(l('#updateApply')).to_be_hidden()
        expect(l('#updateInfo')).to_be_visible()
        expect(l('#updateDone')).to_be_hidden()
        expect(l('#releaseLog article')).to_have_count(len(history))
        expect(l('#releaseLog article').first).to_contain_text(current['message'])
        expect(l('#releaseLog article').nth(1)).to_contain_text(history[1]['message'])
        shot('current')
        l('#updateScroll').evaluate('el=>el.scrollTop=el.scrollHeight')
        expect(l('#releaseLog article').last).to_be_in_viewport()
        expect(l('#updateLater')).to_be_in_viewport()
        shot('past')
        tap('#updateLater')
        srv.release = None
        tap('#updateCheck')
        expect(l('#updateTitle')).to_have_text('更新を確認できませんでした')
        expect(l('#releaseLog article').first).to_contain_text(current['message'])
        shot('offline')
        tap('#updateLater')
        srv.release = dict(new,updated='2000/01/01 00:00')
        with p.expect_response(lambda r:'/version.json?' in r.url):
            p.evaluate("window.dispatchEvent(new Event('online'))")
        expect(l('#updateNotice')).to_be_hidden()
        tap('#nav [data-tab=ref]')
        srv.release = new
        p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
        expect(l('html')).to_have_attribute('data-update','')
        expect(l('#nav [data-tab=ref]')).to_have_attribute('aria-current','page')
        shot('tab')
        tap('#nav [data-tab=home]')
        expect(l('#updateApply')).to_be_in_viewport()
        expect(l('#updateMessage')).to_contain_text(new['message'])
        shot('notice')
        tap('#updateLater')
        with p.expect_response(lambda r:'/version.json?' in r.url):
            p.evaluate("window.dispatchEvent(new Event('pageshow'))")
        expect(l('#updateNotice')).to_be_hidden()
        tap('#updateCheck')
        expect(l('#updateApply')).to_be_visible()
        expect(l('#updateInfo')).to_be_visible()
        expect(l('#updateMessage')).to_contain_text(new['message'])
        shot('available')
        tap('#updateApply')
        expect(l('#updateTitle')).to_have_text('新版を配信中です')
        assert 'refresh=' not in p.url
        srv.app = changed
        with p.expect_navigation():
            tap('#updateApply')
        expect(l('#hd [data-app-version]')).to_contain_text(new['updated'])
        assert parse_qs(urlsplit(p.url).query)['v'] == [new['version']]
        assert len(set(srv.downloads))==2
        assert stored==p.evaluate('localStorage.lmf_hiden_v1')
        expect(l('#updateNotice')).to_be_hidden()
        expect(l('#updateInfo')).to_be_visible()
        expect(l('#updateDone')).to_have_text('更新しました')
        expect(l('#releaseLog article').first).to_contain_text(new['message'])
        assert 'refresh=' not in p.url
        shot('installed')
        tap('#updateLater')
        with p.expect_response(lambda r:'/version.json?' in r.url):
            p.reload()
        expect(l('#updateInfo')).to_be_hidden()
        tap('#updateCheck')
        expect(l('#updateTitle')).to_have_text('最新版を使っています')
        expect(l('#updateDone')).to_be_hidden()
        p.keyboard.press('Escape')
        expect(l('#updateInfo')).to_be_hidden()
        assert len(set(srv.checks))>=6 and not errors, errors
        print(tag, 'PASS latest/offline/older/resume/later/stale HTML/install/retain')
    finally:
        p.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    if args.out:
        args.out.mkdir(exist_ok=True,parents=True)
    server=ThreadingHTTPServer(('127.0.0.1',0),partial(Release,directory=str(ROOT)))
    Thread(target=server.serve_forever,daemon=True).start()
    try:
        with sync_playwright() as pw:
            for engine in ('chromium','webkit'):
                b=pw[engine].launch(**({'executable_path':shutil.which('chromium')} if engine=='chromium' else {}))
                for width in WIDTHS:
                    exercise(b,width,server,args.out)
                b.close()
    finally:
        server.shutdown()
