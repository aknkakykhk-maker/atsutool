"""Exercise the guide's video fallback with a delayed local response.

Run python tests/film_interrupt.py. The ordinary MP4 is served without Range
support. Keep the fallback pending until the test has made its next choice.
"""
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import shutil
from threading import Event, Thread
from urllib.parse import parse_qs, urlsplit

from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, WIDTHS


def whole_request(url):
    target = urlsplit(url)
    return target.path.endswith('.mp4') and parse_qs(target.query).get('full') == ['1']


class DelayedMovie(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        try:
            if whole_request(self.path):
                self.server.pending.set()
                if self.server.fail_whole or not self.server.release.wait(20):
                    self.send_error(503)
                    return
            elif urlsplit(self.path).path.endswith('.mp4') and self.server.fail_source:
                self.send_error(503)
                return
            super().do_GET()
        except (BrokenPipeError, ConnectionResetError):
            # Leaving or choosing another chapter intentionally cancels the transfer.
            pass
        finally:
            if whole_request(self.path):
                self.server.finished.set()


@contextmanager
def player(browser, fragment='#watch', fail_source=False, fail_whole=False):
    handler = partial(DelayedMovie, directory=str(ROOT))
    server = ThreadingHTTPServer(('127.0.0.1', 0), handler)
    server.pending, server.release, server.finished = Event(), Event(), Event()
    server.fail_source, server.fail_whole = fail_source, fail_whole
    Thread(target=server.serve_forever, kwargs={'poll_interval': .05}, daemon=True).start()
    page = browser.new_page(viewport={'width': 390, 'height': WIDTHS[390]},
                            is_mobile=True, has_touch=True, locale='ja-JP')
    page.set_default_timeout(10000)
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    try:
        page.goto(f'http://127.0.0.1:{server.server_port}/')
        guide = page.locator('#hd a[data-guide]').first.evaluate('a => a.href')
        page.goto(guide + fragment, wait_until='domcontentloaded')
        expect(page.locator('#film')).to_be_visible()
        if not fail_source:
            page.wait_for_function("document.querySelector('#film').readyState >= 1")
        yield page, server
        assert not errors, errors
    finally:
        server.release.set()
        page.close()
        server.shutdown()
        server.server_close()


def pending(p, server):
    assert server.pending.wait(8), 'expected a fallback request'
    expect(p.locator('#filmStatus')).to_be_visible()


def chapter(p, seconds):
    p.locator(f'.filmParts [data-time="{seconds}"]').tap()


def cancellation(p):
    return p.expect_event('requestfailed', predicate=lambda r: whole_request(r.url))


def playing(p, seconds):
    p.wait_for_function("""start => {
        const v = document.querySelector('#film');
        return !v.paused && !v.seeking && v.currentTime > start + .1 && v.currentTime < start + 3;
    }""", arg=seconds)
    expect(p.locator(f'.filmParts [data-time="{seconds}"]')).to_have_attribute('aria-current', 'time')
    expect(p.locator('#filmError')).to_be_hidden()
    expect(p.locator('#filmStatus')).to_be_hidden()


def jump_during_load(browser):
    with player(browser, '#watch/203') as (p, server):
        pending(p, server)
        p.locator('#jumpNotes').tap()
        row = p.locator('.filmNotes button[data-time="203"]')
        expect(row).to_be_focused()
        expect(row).to_be_visible()
        expect(row).to_have_attribute('aria-current', 'time')
        server.release.set()
        p.wait_for_function("""() => {
            const v = document.querySelector('#film');
            return v.paused && !v.seeking && v.readyState >= 2 && Math.abs(v.currentTime - 203.625) < .1;
        }""")
        expect(row).to_be_visible()
        expect(row).to_have_attribute('aria-current', 'time')
        expect(p.locator('#filmStatus')).to_be_hidden()


def native_pause(browser):
    with player(browser) as (p, server):
        chapter(p, 188)
        pending(p, server)
        video = p.locator('#film')
        # Operate the native player directly, without depending on the toolbar layout.
        with cancellation(p):
            video.evaluate('v => v.play()')
            playing(p, 0)
            video.evaluate('v => v.pause()')
        paused_at = video.evaluate('v => v.currentTime')
        server.release.set()
        assert server.finished.wait(8), 'pending response did not finish'
        assert video.evaluate('(v,t) => v.paused && Math.abs(v.currentTime-t)<.1', paused_at)


def change_selection(browser):
    with player(browser) as (p, server):
        chapter(p, 188)
        pending(p, server)
        chapter(p, 224)
        chapter(p, 32)
        server.release.set()
        playing(p, 32)
        expect(p.locator('.filmNotes button[data-time="32"]')).to_have_attribute('aria-current', 'time')


def leave_during_load(browser):
    with player(browser) as (p, server):
        chapter(p, 188)
        pending(p, server)
        with cancellation(p):
            p.locator('#tocLink').tap()
        expect(p.locator('#menu')).to_be_visible()
        server.release.set()
        p.go_back()
        expect(p.locator('#film')).to_be_visible()
        expect(p.locator('#filmStatus')).to_be_hidden()
        assert p.locator('#film').evaluate('v => v.paused && v.currentTime < .1')


def back_during_load(browser):
    with player(browser) as (p, server):
        original = p.url
        p.goto(original + '/224')
        pending(p, server)
        with cancellation(p):
            p.go_back()
        server.release.set()
        expect(p).to_have_url(original)
        expect(p.locator('#filmStatus')).to_be_hidden()
        expect(p.locator('.filmParts [data-time="0"]')).to_have_attribute('aria-current', 'time')
        assert p.locator('#film').evaluate('v => v.paused && v.currentTime < .1')


def recover_start(browser):
    for full_failed in (False, True):
        with player(browser, '#watch/203', fail_source=True, fail_whole=full_failed) as (p, server):
            if full_failed:
                expect(p.locator('#filmError')).to_be_visible()
            else:
                pending(p, server)
            server.fail_source = server.fail_whole = False
            chapter(p, 0)
            server.release.set()
            playing(p, 0)


def reopen_error(browser):
    with player(browser, fail_source=True) as (p, server):
        original = p.url
        expect(p.locator('#filmError')).to_be_visible()
        p.locator('#tocLink').tap()
        expect(p.locator('#menu')).to_be_visible()
        server.fail_source = False
        server.release.set()
        # Same document, same video element. A reload here would hide the failure.
        p.goto(original + '/203')
        p.wait_for_function("""() => {
            const v = document.querySelector('#film');
            return v.paused && !v.seeking && v.readyState >= 2 && Math.abs(v.currentTime - 203.625) < .1;
        }""")
        expect(p.locator('#filmError')).to_be_hidden()
        expect(p.locator('.filmNotes button[data-time="203"]')).to_have_attribute('aria-current', 'time')


def direct_links(browser):
    with player(browser, '#watch/203') as (p,server):
        server.release.set()
        p.wait_for_function('Math.abs(document.querySelector("video").currentTime-203.625)<.1')
        guide=p.url.split('#')[0]
        cues=p.locator('.filmNotes button').evaluate_all('''bs=>bs.map(e=>[
            +e.dataset.time,e.querySelector('time').dateTime,e.querySelector('time').textContent,
            +e.closest('details').querySelector('button').dataset.time])''')
        assert len(cues) == 62
        for index,(second,iso,mm,chapter) in enumerate(cues[::-1]):
            assert iso=='PT%dS'%second and mm=='%d:%02d'%divmod(second,60),(second,iso,mm)
            width=list(WIDTHS)[index%3]
            p.set_viewport_size({'width':width,'height':WIDTHS[width]})
            p.goto(guide+'#watch/'+str(second),wait_until='domcontentloaded')
            p.wait_for_function('''t=>{const x=document.querySelector('#film');
              return x.paused&&x.readyState>=2&&!x.seeking&&Math.abs(x.currentTime-t-.625)<.1}''',arg=second)
            expect(p.locator('.filmNotes button[aria-current]')).to_have_attribute('data-time',str(second))
            expect(p.locator('.filmParts [aria-current]')).to_have_attribute('data-time',str(chapter))
            assert p.evaluate('''()=>{const b=document.querySelector('#film').getBoundingClientRect(),n=document.querySelector('#guideTabs').getBoundingClientRect();
                return b.top>=-1 && b.bottom<n.top && document.documentElement.scrollWidth<=innerWidth+1}''')
            if index%3==0 or second==0:
                p.locator('#jumpNotes').tap()
                row=p.locator(f'.filmNotes button[data-time="{second}"]')
                expect(row).to_be_focused()
                assert row.evaluate('''e=>{const r=e.getBoundingClientRect(),nav=document.querySelector('#guideTabs').getBoundingClientRect();return r.top>=0&&r.bottom<nav.top}'''),(second,row.bounding_box())


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for test in (jump_during_load, native_pause, change_selection, leave_during_load,
                         back_during_load, recover_start, reopen_error, direct_links):
                test(browser)
                print('PASS', test.__name__, flush=True)
        finally:
            browser.close()
