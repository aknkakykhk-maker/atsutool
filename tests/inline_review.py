"""Run the shipped fictional three-photo example, including a manual addition, via public UI."""
import argparse
import json
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from mobile import ROOT, WIDTHS, serve


def check(page, url, width, out):
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.set_default_timeout(16000)
    page.goto(url)
    loc = page.locator
    def tap(selector):
        loc(selector).first.tap()

    def frame(name):
        page.wait_for_timeout(220)
        if out:
            page.screenshot(path=out / f'{page.context.browser.browser_type.name}-{width}-{name}.png', animations='disabled')
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth+1"), name
        assert not errors, errors

    frame('home')
    with page.expect_file_chooser() as fc:
        tap('#home [data-photo-start]')
    fc.value.set_files([ROOT/'guide/v9'/f'photo-{n}.webp' for n in ('number','a','b')])
    loc('[data-intake]').wait_for(timeout=120000)
    expect(loc('.qiPair')).to_have_count(3)
    expect(loc('.qiKind .autoTag')).to_have_count(3)
    frame('read')
    tap('[data-qtype="1"]')
    tap('.qiTypeEdit [data-type-verified]')
    expect(loc('.qiKind .autoTag')).to_have_count(2)
    tap('[data-quick-full=power]')
    loc('#rvp0').fill('12340')
    tap('[data-quick-back]')
    expect(loc('.qiPower')).to_contain_text('12340')
    tap('[data-quick-full=all]')
    loc('[data-hgr-input]').fill('練習用')
    tap('[data-qcards="2"]')
    expect(loc('[data-quick-save]')).to_be_visible()
    expect(loc('[data-qcards="2"]')).to_have_attribute('aria-expanded','true')
    frame('cards')
    assert loc('[data-rgadd]').evaluate('''e=>{
        const b=e.getBoundingClientRect();
        return b.height>=44 && e.contains(document.elementFromPoint(b.x+b.width/2,b.y+b.height/2))
    }''')
    tap('[data-rgmode="0|source"]')
    expect(loc('[data-dsource] img').first).to_be_visible()
    tap('[data-rgmode="0|result"]')
    tap('[data-rgadd]')
    loc('#readCard [name=category]').select_option('陣営')
    expect(loc('#readCard [name=pick]')).to_be_visible()
    tap('#readCard [data-name-mode]')
    expect(loc('#readCard [name=typed]')).to_be_visible()
    loc('#readCard [name=typed]').fill('交錯する運命・天')
    tap('#readCard label:has([name=star][value="3"])')
    tap('#readCard [type=submit]')
    expect(loc('[data-rgkey="陣営|交錯する運命・天"]')).to_have_count(1)
    tap('[data-rgkey="陣営|交錯する運命・天"]')
    tap('#readCard label:has([name=star][value="2"])')
    tap('#readCard [type=submit]')
    expect(loc('.qiTitle')).to_contain_text('秘伝数 40')
    # No panel exit required. Changes must persist even if a panel is open.
    tap('[data-quick-save]')
    loc('#recentRead').wait_for()
    frame('saved')
    page.reload()
    data = json.loads(page.evaluate('localStorage.lmf_hiden_v1'))
    assert len(data) == 1
    row = data[0]
    assert row['auto'] == [1,0,1] and row['sp']==['ピクシー','ライガー','モッチー']
    assert row['pw']=='12340' and row['grp']=='練習用'
    assert [(e['k'],e['s']) for e in row['m'][2]['dc'] if e['n']=='交錯する運命・天']==[('陣営',2)]
    tap('#nav [data-tab=hold]')
    tap('#hfb')
    loc('[data-uxselect=category]').select_option('陣営')
    tap('#hfg')
    expect(loc('#hl [data-hopen]')).to_have_count(1)
    loc('#hq').fill('こはく')
    expect(loc('#hl [data-hopen]')).to_have_count(0)
    loc('#hq').fill('すず')
    expect(loc('#hl [data-hopen]')).to_have_count(1)
    frame('filter')
    print(page.context.browser.browser_type.name, width, 'PASS', flush=True)


if __name__ == '__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out', type=Path)
    cli.add_argument('--engine', choices=['chromium','webkit'])
    cli.add_argument('--width', type=int, choices=WIDTHS)
    args=cli.parse_args()
    if args.out:
        args.out.mkdir(exist_ok=True,parents=True)
    server, url = serve(ROOT)
    try:
        with sync_playwright() as pw:
            for en in ([args.engine] if args.engine else ['chromium','webkit']):
                browser=getattr(pw,en).launch(**({'executable_path':shutil.which('chromium')} if en=='chromium' else {}))
                for w in ([args.width] if args.width else WIDTHS):
                    page=browser.new_page(viewport={'width':w,'height':WIDTHS[w]},is_mobile=True,has_touch=True,locale='ja-JP',reduced_motion='reduce')
                    try:
                        check(page,url,w,args.out)
                    except Exception:
                        if args.out:
                            page.screenshot(path=args.out/'failure.png')
                        raise
                    finally:
                        page.close()
                browser.close()
    finally:
        server.shutdown()
