"""Check three generations of cards and photos using the public tutorial sample."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright
from inventory_rank import sets
from mobile import ROOT, WIDTHS, serve


def check(browser, url, out):
    engine = browser.browser_type.name
    p = browser.new_page(viewport={'width':390,'height':844}, is_mobile=True,
                         has_touch=True, locale='ja-JP', reduced_motion='reduce')
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))
    p.set_default_timeout(15000)
    loc = p.locator

    def tap(sel):
        loc(sel).first.tap()

    def capture(width, name):
        if out:
            p.screenshot(path=out/f'{engine}-{width}-{name}.png')

    p.goto(url+'#home')
    with p.expect_file_chooser() as c:
        tap('#home [data-photo-start]')
    c.value.set_files([ROOT/'guide/v9'/f'photo-{x}.webp' for x in ('a','b')])
    loc('#recentRead').wait_for(timeout=120000)
    p.evaluate("""v=>{
        const u=JSON.parse(localStorage.lmf_hiden_v1)[0];
        u.sp=['ピクシー','ハム','ライガー'];
        localStorage.lmf_hiden_v1=JSON.stringify([u,v])
    }""",sets()[0])
    p.goto(url+'#home')
    p.reload()
    tap('#home [data-pairs-open]')
    tap('#pairChild')
    tap('#speciesGrid [data-kind=ドラゴン]')
    capture(390,'list')
    tap('.pairRow .pairUnit:has-text("さくら")')
    loc('[data-peek=photos]').wait_for()
    for width, height in WIDTHS.items():
        p.set_viewport_size({'width':width,'height':height})
        top,bottom = {320:(0,0),390:(47,34),430:(59,34)}[width]
        p.add_style_tag(content=f':root{{--sat:{top}px!important;--sab:{bottom}px!important}}')
        for mode, selector in [('cards','.rgStars'), ('photos','.albumImage')]:
            tap(f'[data-peek={mode}]')
            p.wait_for_function("""sel=>{
                const v=document.querySelector('.peekViewport'),r=v.getBoundingClientRect();
                const items=[...v.querySelectorAll(sel)];
                return v.scrollHeight<=v.clientHeight+1 && v.scrollWidth<=v.clientWidth+1 &&
                    v.querySelectorAll('.peekRole').length===3 &&
                    [...v.querySelectorAll('.peekRole')].every(e=>e.querySelector(sel)) &&
                    items.every(e=>{
                        const b=e.getBoundingClientRect();
                        return b.height>0&&b.top>=r.top-1&&b.bottom<=r.bottom+1&&
                               b.left>=r.left-1&&b.right<=r.right+1
                    })
            }""",arg=selector)
            count = loc('.peekViewport '+selector).count()
            if mode=='cards':
                assert count==39,(engine,width,count)
            capture(width,mode)
            print('PASS',engine,width,mode,count,flush=True)
            if width==320:
                tap('#peekZoom')
                assert loc('.peekViewport.large').evaluate('e=>e.scrollHeight>e.clientHeight')
                tap('#peekZoom')
                assert loc('#peekZoom').text_content()=='拡大'
    assert not errors,errors
    p.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    server,url=(None,args.url) if args.url else serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ('chromium','webkit'):
                b=pw[engine].launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
                check(b,url,args.out)
                b.close()
    finally:
        if server:
            server.shutdown()
            server.server_close()
