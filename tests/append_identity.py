"""Use only the public example. Verify that a changed name never bypasses identity review."""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from mobile import ROOT, WIDTHS, serve
from review_corrections import one_row
from saved_append import READ

LONG = '前に自分でつけた長い名前' + 'あ' * 28


def verify(browser, url, width, out):
    page = browser.new_page(locale='ja-JP', has_touch=True, is_mobile=True,
                            viewport={'width':width,'height':WIDTHS[width]},reduced_motion='reduce')
    errors = []
    page.set_default_timeout(12000)
    page.on('pageerror',lambda err:errors.append(str(err)))
    page.route('**/*', lambda r:r.continue_() if r.request.url.startswith((url,'blob:','data:')) else r.abort())
    loc = page.locator
    prefix = f'{browser.browser_type.name}-{width}-'

    def tap(query):
        loc(query).first.tap()

    def snap(stage):
        page.wait_for_timeout(240)
        if out:
            page.screenshot(path=out/(prefix+stage+'.png'),animations='disabled')
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), stage
        assert not errors, errors

    try:
        page.goto(url+'#home')
        photos = [ROOT/'guide/v9'/f'photo-{k}.webp' for k in ('number','a','b')]
        with page.expect_file_chooser() as chooser:
            tap('#home [data-photo-start]')
        chooser.value.set_files(photos)
        loc('[data-quick-save]').wait_for(timeout=120000)
        tap('[data-quick-save]')
        tap('#recentRead [data-view-role="1"]')
        tap('#hsd [data-edit-roster="1"]')
        loc('#he_m1').fill(LONG)
        tap('#setf [data-hsave]')
        loc('#hsd').wait_for()
        original, images = one_row(page), page.evaluate(READ)['images']
        assert original['m'][1]['n'] == LONG
        tap('#hsd [data-hsv=g]')
        with page.expect_file_chooser() as chooser:
            tap('#hsd label:has(#hshot3)')
        chooser.value.set_files(photos[1:])
        loc('[data-append],[data-pick-target]').first.wait_for(timeout=120000)
        if loc('[data-pick-target]').is_visible():
            expect(loc('[data-rvto]')).to_have_attribute('data-id',original['id'])
            tap('[data-rvto]')
        snap('added')
        expect(loc('[data-rvsave]')).to_be_disabled()
        jump = loc('[data-add-next]')
        expect(jump).to_be_in_viewport()
        assert jump.evaluate('''e=>{const b=e.getBoundingClientRect();
          return b.height>=44 && e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))}''')
        jump.tap()
        expect(loc('[data-ux-group]')).to_be_in_viewport()
        expect(loc('.appendCompare tbody tr')).to_have_count(3)
        expect(loc('.appendCompare tbody tr').nth(1)).to_contain_text(LONG)
        expect(loc('.appendCompare tbody tr').nth(1)).to_contain_text('こはく')
        snap('identity')
        expect(loc('#toast.on')).to_have_count(0)
        assert loc('.appendCompare').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        assert loc('[data-uxconfirm]').evaluate('''e=>{
          const r=e.getBoundingClientRect();
          return e.contains(document.elementFromPoint(r.x+r.width/2,r.y+r.height/2))
        }''')
        expect(loc('[data-rvsave]')).to_be_disabled()
        assert one_row(page)==original
        tap('[data-uxconfirm]')
        expect(loc('[data-rvsave]')).to_be_enabled()
        snap('confirmed')
        tap('[data-rvsave]')
        loc('#recentRead').wait_for()
        page.reload()
        assert one_row(page)['id']==original['id']
        assert one_row(page)['m']==original['m']
        assert all(v in after for before,after in zip(images,page.evaluate(READ)['images']) for v in before)
        assert not errors, errors
        print(prefix+'OK',flush=True)
    except Exception:
        if out:
            page.screenshot(path=out/(prefix+'error.png'))
        raise
    finally:
        page.close()


if __name__ == '__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--engine',choices=['chromium','webkit'])
    cli.add_argument('--width',type=int,choices=WIDTHS)
    cli.add_argument('--out',type=Path)
    args=cli.parse_args()
    if args.out:
        args.out.mkdir(exist_ok=True,parents=True)
    server, url=serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ([args.engine] if args.engine else ['chromium','webkit']):
                br=pw[engine].launch(**({'executable_path':shutil.which('chromium')} if engine=='chromium' else {}))
                for width in ([args.width] if args.width else WIDTHS):
                    verify(br,url,width,args.out)
                br.close()
    finally:
        server.shutdown()
        server.server_close()
