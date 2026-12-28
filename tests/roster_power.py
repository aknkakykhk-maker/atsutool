"""Keep the roster when a selection photo still needs power confirmation.

Use the public illustrated guide inputs, then simulate a partial digit or an
ambiguous reading in a real saved draft. These checks do not score OCR.
"""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, WIDTHS, serve


def check(page, url, widths, out):
    errors = []
    page.on('pageerror', lambda error: errors.append(str(error)))
    page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(
        (url, 'blob:', 'data:')) else r.abort())
    page.set_default_timeout(16000)
    page.goto(url+'#home')
    loc = page.locator

    def tap(selector):
        loc(selector).tap()

    def picture(tag):
        page.wait_for_timeout(120)
        if out:
            page.screenshot(path=out / f'{page.context.browser.browser_type.name}-{width}-{tag}.png',
                            animations='disabled')
        assert not errors, errors
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), tag

    def reachable(selector):
        assert loc(selector).evaluate('''e=>{
          const r=e.getBoundingClientRect();
          return e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2))
        }'''), selector

    width=page.viewport_size['width']
    with page.expect_file_chooser() as fc:
        tap('#home [data-photo-start]')
    # Masked ancestor faces prevent automatic assignment even with legible numbers.
    fc.value.set_files([ROOT/'guide/guide-game-select.png',
                        ROOT/'guide/v9/photo-a.webp', ROOT/'guide/v9/photo-b.webp'])
    loc('[data-intake]').wait_for(timeout=120000)
    expect(loc('[data-qrow]')).to_have_count(3)
    expect(loc('.qrUnassigned')).to_contain_text('12345')
    expect(loc('[data-quick-save]')).to_have_count(0)
    picture('fresh')
    tap('[data-review-number]')
    expect(loc('[data-slotpw]')).to_have_value('12345')
    tap('[data-rvslot]')
    expect(loc('.qiPower')).to_contain_text('12345')
    tap('[data-quick-full=power]')
    tap('[data-reassign]')
    page.wait_for_function("JSON.parse(localStorage.lmf_hiden_draft||'{}').slots?.length===1")
    draft = page.evaluate('JSON.parse(localStorage.lmf_hiden_draft)')
    assert draft['slots'][0]['pw'] == '12345'
    assert not draft['items'][0]['pw']
    # Inject only a candidate list and one pending card in the detached draft.
    # A reload must not make either one confirmed.
    def reopen(slot, pending=False):
        page.goto(url+'#home')
        page.wait_for_timeout(350)
        page.evaluate('''([d,slot,pending])=>{
           Object.assign(d.slots[0],slot);
           if(pending)d.items[0].pendingDetail=[{role:1,k:'ノラモン',guess:'スナイプ',s:1}];
           d.t=Date.now();
           localStorage.lmf_hiden_draft=JSON.stringify(d);
        }''',[draft,slot,pending])
        page.goto(url+'#reg')
        page.reload()
        loc('[data-intake]').wait_for()

    for width in widths:
        page.set_viewport_size({'width':width,'height':WIDTHS[width]})
        reopen(dict(pw='',options=['12345','12845']),True)
        expect(loc('[data-qrow]')).to_have_count(3)
        expect(loc('.qrUnassigned img')).to_be_visible()
        expect(loc('[data-quick-save]')).to_have_count(0)
        picture('overview')
        reachable('[data-review-number]')
        tap('[data-review-number]')
        expect(loc('.qrConfirm .cut')).to_be_visible()
        picture('confirm')
        tap('[data-slot-power][data-power="12345"]')
        expect(loc('[data-slotpw]')).to_have_value('12345')
        expect(loc('[data-quick-save]')).to_have_count(0)
        tap('[data-rvslot]')
        expect(loc('.qiPower')).to_contain_text('12345')
        expect(loc('[data-quick-save]')).to_have_count(0)
        expect(loc('[data-ask]')).to_have_count(1)
        picture('attached')
        print(page.context.browser.browser_type.name, width, 'candidate + unresolved card OK')
    reopen(dict(pw='',partial='12？45'))
    tap('.qrUnassigned .qiPowerEdit')
    tap('.irGap summary')
    tap('[data-slot-power][data-power="12345"]')
    tap('[data-quick-back]')
    expect(loc('.qrUnassigned')).to_contain_text('12345')
    expect(loc('[data-quick-save]')).to_have_count(0)
    tap('.qrUnassigned img')
    tap('[data-rvslotx]')
    expect(loc('.qiPower')).to_contain_text('未入力')
    expect(loc('[data-quick-save]')).to_be_visible()
    assert not page.evaluate('localStorage.lmf_hiden_v1')
    reopen(dict(pw=''))
    tap('[data-review-number]')
    loc('[data-slotpw]').fill('54321')
    tap('[data-rvslot]')
    expect(loc('.qiPower')).to_contain_text('54321')
    tap('[data-quick-save]')
    loc('#recentRead').wait_for()
    page.reload()
    assert page.evaluate("JSON.parse(localStorage.lmf_hiden_v1).map(u=>u.pw)")==['54321']
    assert not page.evaluate('localStorage.lmf_hiden_draft')
    assert not errors, errors
    print('Partial, dismiss, manual, save, reload OK')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--engine', choices=['chromium','webkit'])
    cli.add_argument('--width', type=int, choices=WIDTHS)
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    server, url = serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ([args.engine] if args.engine else ['chromium','webkit']):
                browser = pw[engine].launch(**({'executable_path':shutil.which('chromium')} if engine=='chromium' else {}))
                page = browser.new_page(viewport={'width':390,'height':844},locale='ja-JP',
                                        is_mobile=True,has_touch=True,reduced_motion='reduce')
                try:
                    check(page,url,[args.width] if args.width else WIDTHS,args.out)
                except Exception:
                    if args.out:
                        page.screenshot(path=args.out/'failure.png')
                    raise
                finally:
                    browser.close()
    finally:
        server.shutdown()
        server.server_close()
