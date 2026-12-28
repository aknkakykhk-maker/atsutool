"""3体の写真で、下の方や端を押しても見たい秘伝が拡大後に見えること。"""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page
from trio_album import SETUP

BOUNDS = """(node,[x,y])=>{
 const r=node.getBoundingClientRect(),v=document.querySelector('#trioView'),a=v.getBoundingClientRect();
 const left=r.left-a.left+x*r.width,top=r.top-a.top+y*r.height;
 return [left,top,a.width,a.height,v.scrollTop,v.scrollLeft];
}"""


def exercise(browser, width, height, out):
    page, errors = local_page(browser, ROOT, width, height, scale=2)
    loc = page.locator
    try:
        page.goto(URL+'#home')
        fixture = SETUP.replace("n:'雪灯り',nb:0", "n:'雪灯り',mpw:'76543',nb:0").replace(
            "pw:'45210'", "pw:'45210',sub:['ユグドラシル','ウンディーネ','キジン']")
        # A taller last owner makes both axes scroll, even in a tall viewport.
        fixture = fixture.replace('jpg(d,.96)', "jpg([...d,a[2],a[3],"
                                  "[['砂漠適性','適性'],['ちから','能力'],['遠距離適性','適性']]],.96)")
        saved = page.evaluate(fixture)
        page.goto(URL+'?focus#list')
        loc('[data-hopen="sample-three"]').first.tap()
        loc('#hsd button.trioOpen').tap()
        buttons = loc('#trio .trioFocus')
        expect(buttons).to_have_count(3)
        expect(loc('#trioKey .III')).to_have_text('3体共通')
        expect(loc('#trioKey .II')).to_have_text('2体共通')
        expect(loc('#trioKey .II')).to_be_visible()
        expect(loc('.albumIdentity').last).to_contain_text('76543')
        assert page.evaluate("""()=>{
          const bar=[...document.querySelectorAll('#trio .trioBar>*')].map(e=>e.getBoundingClientRect());
          return bar.every((r,i)=>r.left>=0&&r.right<=innerWidth&&(!i||r.left>=bar[i-1].right-1))
            && [...document.querySelectorAll('#trio .albumIdentity')].every(e=>e.scrollWidth<=e.clientWidth+1);
        }""")
        if out:
            out.mkdir(exist_ok=True, parents=True)
            page.screenshot(path=out/f'{width}-all.png', animations='disabled')
        for role,x,y in [(2,.83,.73),(1,.5,.54),(0,.16,.1)]:
            button = buttons.nth(role)
            r = button.bounding_box()
            page.touchscreen.tap(r['x']+x*r['width'],r['y']+y*r['height'])
            expect(loc('#trioZoom')).to_have_attribute('aria-pressed','true')
            px,py,w,h,top,left = button.evaluate(BOUNDS,[x,y])
            assert 0 < px < w and 0 < py < h, (width, role, px, py, w, h)
            if role == 2:
                assert left > 0 and top > 0, (width,left,top)
                tag = loc('#trio .albumIdentity').last.bounding_box()
                assert tag['x'] >= 0 and tag['x']+tag['width'] <= width+1, tag
                if out:
                    page.screenshot(path=out/f'{width}-last.png', animations='disabled')
            at = loc('#trioView').bounding_box()
            page.touchscreen.tap(at['x']+px,at['y']+py)
            expect(loc('#trioZoom')).to_have_attribute('aria-pressed','false')
            assert loc('#trioView').evaluate('e=>!e.scrollTop&&!e.scrollLeft&&e.scrollHeight<=e.clientHeight+1')
        buttons.last.focus()
        page.keyboard.press('Enter')
        expect(loc('#trioZoom')).to_have_attribute('aria-pressed','true')
        px,py,w,h,*_ = buttons.last.evaluate(BOUNDS,[.5,.5])
        assert 0 < px < w and 0 < py < h, (px,py,w,h)
        loc('#trioZoom').tap()
        loc('#trioClose').tap()
        assert page.evaluate('localStorage.lmf_hiden_v1') == saved and not errors, errors
        print('PASS',width)
    finally:
        page.close()


def corrected_labels(browser):
    """Use confirmed names even when the old photo disagrees. Never draw a speculative frame."""
    page, errors = local_page(browser, ROOT, 320, 568, scale=2)
    loc = page.locator
    try:
        page.goto(URL+'#home')
        page.evaluate(SETUP)
        for n, owners in enumerate((3, 2, 1)):
            saved = page.evaluate("""owners=>{
              const [row]=JSON.parse(localStorage.lmf_hiden_v1);
              row.m.forEach((unit,i)=>unit.t=i<owners?['ルビー記念']:[]);
              return localStorage.lmf_hiden_v1=JSON.stringify([row]);
            }""", owners)
            page.goto(URL+'?edited='+str(n)+'#list')
            loc('[data-hopen="sample-three"]').first.tap()
            loc('#hsd button.trioOpen').tap()
            expect(loc('#trio .trioPart')).to_have_count(3)
            expect(loc('#trio .albumMark')).to_have_count(0)
            expect(loc('#trioShared')).to_be_hidden()
            if owners == 1:
                expect(loc('#trioKey')).to_be_hidden()
                expect(loc('#trioShared')).to_be_empty()
            else:
                expect(loc('#trioKey i:visible')).to_have_text(str(owners)+'体共通')
                loc('#trioKey').tap()
                expect(loc('#trioShared li b')).to_have_text('ルビー記念')
                if owners == 2:
                    expect(loc('#trioShared li small')).to_have_text('親・祖父')
                page.keyboard.press('Escape')
                expect(loc('#trioShared')).to_be_hidden()
                expect(loc('#trio')).to_be_visible()
                loc('#trioKey').tap()
            loc('#trioClose').tap()
            expect(loc('#trioShared')).to_be_empty()
            assert page.evaluate('localStorage.lmf_hiden_v1') == saved and not errors, errors
        print('PASS registered names without visual matches, 3/2/1 owners')
    finally:
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    parser.add_argument('--out',type=Path)
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = (pw.chromium.launch(executable_path=shutil.which('chromium'))
                   if args.engine=='chromium' else pw.webkit.launch())
        for width,height in ((320,568),(390,844),(430,932)):
            exercise(browser,width,height,args.out)
        corrected_labels(browser)
        browser.close()
