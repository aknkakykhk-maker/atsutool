"""Exercise the app during a partially received response as well as after navigation."""
from http.server import ThreadingHTTPServer
from threading import Event, Thread

import shutil
from playwright.sync_api import sync_playwright, expect
from mobile import WIDTHS, ROOT, Static


class Paused(Static):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(ROOT), **kwargs)

    def copyfile(self, source, output):
        if self.path != '/':
            return super().copyfile(source, output)
        data = source.read()
        middle = data.index(b'<script>')
        output.write(data[:middle])
        output.flush()
        if self.server.resume.wait(timeout=20):
            try:
                output.write(data[middle:])
            except (BrokenPipeError, ConnectionResetError):
                # The user may already be reading the guide.
                pass


def verify(browser, width):
    server = ThreadingHTTPServer(('127.0.0.1', 0), Paused)
    server.resume = Event()
    url = f'http://127.0.0.1:{server.server_port}/'
    Thread(target=server.serve_forever, daemon=True).start()
    p = browser.new_page(viewport={'width':width,'height':WIDTHS[width]},
                         has_touch=True,is_mobile=True,locale='ja-JP')
    p.set_default_timeout(5000)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.route('https://**', lambda route: route.abort())
    try:
        p.goto(url, wait_until='commit')
        heading = p.locator('#hd h1')
        guide = p.locator('#hd a[data-guide]')
        expect(heading).to_have_text('あつ～る')
        expect(guide).to_be_visible()
        assert p.evaluate("document.readyState==='loading' && document.body.scrollWidth<=innerWidth+1")
        if width == 390:
            guide.tap()
            p.wait_for_url('**/guide.html?v=*')
            expect(p.locator('#menu')).to_be_visible()
            server.resume.set()
            p.goto(url)
        else:
            server.resume.set()
            p.wait_for_load_state('domcontentloaded')
        for tab in ('plan','rev','hold'):
            p.locator(f'#nav [data-tab="{tab}"]').tap()
            p.locator('#nav [data-tab=home]').tap()
            expect(heading).to_have_text('あつ～る')
            expect(guide).to_be_visible()
        assert not errors, errors
        print(width, 'PASS loading and navigation')
    finally:
        server.resume.set()
        p.close()
        server.shutdown()
        server.server_close()


if __name__ == '__main__':
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width in WIDTHS:
            verify(browser, width)
        browser.close()
