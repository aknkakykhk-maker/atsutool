"""Home entry, icon picker, parent secrets and reverse filters with fictional data."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright
from inventory_rank import sets
from mobile import ROOT, WIDTHS, serve


def check(browser, url, width, out):
    prefix = f'{browser.browser_type.name}-{width}'
    p = browser.new_page(viewport={'width':width,'height':WIDTHS[width]}, is_mobile=True,
                         has_touch=True, locale='ja-JP', reduced_motion='reduce')
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.set_default_timeout(12000)
    loc = p.locator

    def tap(sel):
        loc(sel).first.tap()

    def capture(name):
        if out:
            p.screenshot(path=out/f'{prefix}-{name}.png')
        assert p.evaluate("""()=>[document.documentElement,...document.querySelectorAll(
          'dialog[open],#pairPanelBody,#pairList,#pairDetail,#pairPanelActions,.filterSides button,.filterSides small,.pairUnit,.pairSelect button'
        )].filter(x=>x.getClientRects().length).every(e=>e.scrollWidth<=e.clientWidth+1)"""),(prefix,name)

        if name in ('filter', 'noble'):
            assert loc('#pairPanelBody').evaluate('e=>e.scrollHeight<=e.clientHeight+1'),(prefix,name)

    def snapshot():
        return p.evaluate("Object.fromEntries(Object.entries(localStorage).filter(([k])=>k.startsWith('lmf_')))")

    p.goto(url+'#home')
    home='#home [data-pairs-open]'
    tap(home)
    expect(loc('#pairState')).to_contain_text('2セット必要')
    tap('[data-pairs-close]')
    data=sets()
    data[1]['m'][0]['bm']=[dict(n='キジン',s=2)]
    data[1]['m'][1]['ld']=[dict(n='紅華の先導者',s=1)]
    data[1]['m'][2]['dc']=[dict(k='ノラモン',n='スナイプ',s=2)]
    data[0]['m'][0]['dc']=[dict(k='ノーブル',n='高貴なる幻霊',s=2)]
    p.evaluate('rows=>localStorage.lmf_hiden_v1=JSON.stringify(rows)', data)
    p.reload()
    expect(loc(home)).to_be_visible()
    assert loc(home).evaluate("el=>el.getBoundingClientRect().bottom<=document.querySelector('#nav').getBoundingClientRect().top")
    before=snapshot()
    capture('home')
    tap(home)
    tap('#pairChild')
    expect(loc('#speciesGrid [data-kind]')).to_have_count(34)
    capture('faces')
    tap('#speciesGrid [data-kind=ドラゴン]')
    tap('#pairSub')
    expect(loc('#speciesGrid [data-kind]')).to_have_count(35)
    tap('#speciesGrid [data-kind=ピクシー]')
    expect(loc('#pairSub .ic')).to_be_visible()
    capture('child')
    tap('#pairFilters')
    tap('[data-filter-kind=nora]')
    loc('[data-nora-query]').fill('すない')
    expect(loc('[data-perk=nora]:visible')).to_have_count(1)
    tap('[data-perk=nora][value=スナイプ]')
    expect(loc('[data-filter-side="0"]')).to_contain_text('スナイプ')
    capture('nora')
    tap('[data-filter-apply]')
    expect(loc('[data-held-row]')).to_have_count(4)
    expect(loc('[data-left="2"]')).to_have_count(4)
    expect(loc('#pairHelp')).to_contain_text('スナイプ')
    capture('child-limited')
    tap('[data-pairs-mode=reverse]')
    expect(loc('[data-left="2"]')).to_have_count(4)
    tap('#pairFilters')
    tap('[data-filter-clear]')
    tap('[data-filter-apply]')
    rows=loc('[data-held-row]')
    expect(rows).to_have_count(10)
    tap('#pairFilters')
    tap('[data-perk=bm][value=キジン]')
    tap('[data-filter-kind=ld]')
    tap('[data-perk=ld][value=紅華の先導者]')
    capture('filter')
    tap('[data-filter-side="1"]')
    tap('[data-filter-kind=nb]')
    for family in ['獣族','幻霊','魔族','無機','怪物','創造']:
        expect(loc('[data-perk=nb][value=高貴なる'+family+']')).to_be_visible()
    tap('[data-perk=nb][value=高貴なる幻霊]')
    loc('[data-pair-stars]').select_option('3')
    capture('noble')
    tap('[data-filter-apply]')
    expect(rows).to_have_count(1)
    expect(rows).to_have_attribute('data-left','2')
    expect(rows).to_have_attribute('data-right','1')
    child=rows.get_attribute('data-child')
    for label in ['キジン','紅華','幻霊','★3以上']:
        expect(loc('#pairHelp')).to_contain_text(label)
    capture('reverse')
    tap('.pairRow [data-pair-unit="0"]')
    expect(loc('#pairPanelTitle')).to_contain_text('風の花')
    expect(loc('.peekRole')).to_have_count(3)
    expect(loc('.peekRole').first).to_contain_text('キジン')
    expect(loc('.peekRole').nth(1)).to_contain_text('紅華の先導者')
    capture('secrets')
    tap('[data-panel-close]')
    tap('#pairFilters')
    tap('[data-pair-perks] [data-perk=bm][value=キジン]')
    tap('[data-panel-close]')
    expect(rows).to_have_count(1)
    tap('#pairFilters')
    tap('details:has([data-skip-child]) summary')
    tap(f'[data-skip-child="{child}"]')
    tap('[data-filter-apply]')
    assert rows.get_attribute('data-child')!=child
    rows.tap()
    expect(loc('[data-pair-child]')).to_have_count(33)
    expect(loc(f'[data-pair-child="{child}"]')).to_have_count(0)
    tap('#pairDetail [data-pair-unit="1"]')
    expect(loc('#pairPanelTitle')).to_contain_text('水の音')
    tap('[data-panel-close]')
    tap('[data-pairs-back]')
    tap('#pairFilters')
    loc('[data-pair-scope]').select_option('parent')
    tap('[data-filter-apply]')
    expect(rows).to_have_count(0)
    tap('#pairFilters')
    tap('[data-filter-clear]')
    tap('details:has([data-skip-unit]) summary')
    tap('[data-skip-unit="1"]')
    tap('[data-filter-apply]')
    expect(rows).to_have_count(6)
    expect(loc('[data-left="1"],[data-right="1"]')).to_have_count(0)
    tap('[data-pairs-reset]')
    expect(rows).to_have_count(10)
    capture('reset')
    rows.nth(8).scroll_into_view_if_needed()
    scroll=loc('#pairList').evaluate('e=>e.scrollTop')
    loc('.pairRow').nth(8).locator('.pairUnit').last.tap()
    tap('[data-panel-close]')
    assert abs(loc('#pairList').evaluate('e=>e.scrollTop')-scroll)<2
    tap('[data-pairs-close]')
    expect(loc(home)).to_be_visible()
    assert before==snapshot()
    tap('#home [data-go=boss]')
    tap('[data-bsc=all]')
    tap('[data-bl-kind=nora]')
    loc('#bq').fill('すない')
    expect(loc('#bres [data-hopen]')).to_have_count(1)
    expect(loc('#bres')).to_contain_text('スナイプ')
    expect(loc('#bres')).to_contain_text('祖母')
    tap('[data-bl-extra=スナイプ]')
    capture('search')
    loc('#bmin').select_option('3')
    expect(loc('#bres [data-hopen]')).to_have_count(0)
    tap('[data-bclr]')
    tap('[data-bsc=gm]')
    tap('[data-bl-kind=nora]')
    expect(loc('#bres [data-hopen]')).to_have_count(1)
    tap('#bres [data-hopen]')
    tap("#hsd [data-hsv=g]")
    tap('#hsd [data-hlight=nora]')
    expect(loc('#hsd')).to_contain_text('スナイプ')
    assert not errors,errors
    print('PASS',prefix,'home, icons, filters, direction, exclusion, reset, secrets, scroll and storage')
    p.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--width',type=int,choices=WIDTHS)
    args=parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    server,url=(None,args.url) if args.url else serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ('chromium','webkit'):
                b=pw[engine].launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
                for w in ([args.width] if args.width else WIDTHS):
                    check(b,url,w,args.out)
                b.close()
    finally:
        if server:
            server.shutdown()
            server.server_close()
