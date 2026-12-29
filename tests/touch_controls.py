"""Touch hit areas & accidental zoom, in a clean mobile browser (not physical iOS)."""
import argparse
import shutil
from playwright.sync_api import sync_playwright, expect
from mobile import ROOT, WIDTHS, serve


def check(browser, url, width):
    height = WIDTHS[width]
    ctx = browser.new_context(viewport={'width': width, 'height': height}, device_scale_factor=2,
                              has_touch=True, is_mobile=True, locale='ja-JP', reduced_motion='reduce')
    p = ctx.new_page()
    p.route('https://**', lambda r: r.abort())
    p.set_default_timeout(6000)
    errors = []
    p.on('pageerror', lambda e: errors.append(str(e)))

    def controls(location):
        issues = p.evaluate("""() => {
            const live = 'input:not([type=file],[type=radio],[type=checkbox]),select,textarea';
            const visible = [...document.querySelectorAll('html,body,a,button,summary,label,'+live)]
              .filter(e=>e.getClientRects().length);
            const problems = [];
            if (/user-scalable=no|maximum-scale=1/.test(document.querySelector('meta[name=viewport]').content))
              problems.push('pinch zoom blocked');
            for(const e of visible){
              const css = getComputedStyle(e);
              if(css.touchAction!=='manipulation' || (e.matches(live) && parseFloat(css.fontSize)<16))
                 problems.push([e.tagName,e.id,e.className,css.touchAction,css.fontSize]);
            }
            if (document.documentElement.scrollWidth>innerWidth+1) problems.push('overflow');
            return problems;
        }""")
        assert not issues, (width,location,issues[:4])

    def double(sel):
        target = p.locator(sel).first
        target.evaluate("e=>e.scrollIntoView({block:'center'})")
        rect = target.bounding_box()
        x, y = (rect[k]+rect[key]/2 for k,key in [('x','width'), ('y','height')])
        assert 0<x<width and 0<y<height
        assert target.evaluate('(el,xy)=>el.contains(document.elementFromPoint(...xy))', [x,y])
        size = p.evaluate('visualViewport.scale')
        for _ in range(2):
            p.touchscreen.tap(x,y)
        p.wait_for_timeout(320)
        assert p.evaluate('visualViewport.scale') == size == 1, (width,sel)

    def nav(label, i):
        # Even the outermost pixel belongs to the tab, including the top decorative line.
        assert p.evaluate("""() => {
           const nav=document.querySelector('#nav'),b=nav.getBoundingClientRect();
           for(let x=1;x<innerWidth;x++){
             for (const y of [b.top+1,b.top+32,b.top+66]){
               if(!document.elementFromPoint(x,y)?.closest('#nav [data-tab]'))return false;
             }
           }
           return true;
        }"""), (width,label)
        box = p.locator('#nav [data-tab='+label+']').bounding_box()
        p.touchscreen.tap(round(box['x']+(2 if i%2==0 else box['width']-2)),
                          round(box['y']+(2 if i%3==0 else box['height']-2)))
        expect(p.locator('#nav [aria-current=page]')).to_have_attribute('data-tab', label)
        controls(label)

    try:
        p.goto(url)
        for i, name in enumerate(['plan','rev','hold','ref','home']):
            nav(name, i)
        p.locator('#home [data-go=reg]').tap()
        p.locator('#hreg [data-hadd]').tap()
        controls('manual')
        inc = '[data-hnb="0"][data-d="1"]'
        original = p.locator(inc).evaluate("e=>e.parentElement.innerText")
        double(inc)
        changed = p.locator(inc).evaluate("e=>e.parentElement.innerText")
        assert '2' in changed and changed!=original, (width,original,changed)
        p.goto(url+'?probe#plan')
        p.locator('[data-book-open=child]').tap()
        controls('book')
        p.locator('#bookMain').tap()
        p.locator('#speciesGrid [data-kind="ケンタウロス"]').tap()
        controls('book selected')
        p.goto(url+'guide.html#start')
        controls('guide')
        p.locator('figure img.capture').first.tap()
        expect(p.locator('#enlarge')).to_be_visible()
        p.locator('#enlarge button').tap()
        p.wait_for_function('!history.state?.atsuZoom')
        expect(p.locator('#enlarge')).to_be_hidden()
        p.locator('#tocLink').tap()
        expect(p.locator('#menu')).to_be_visible()
        double('#menu .homeGuideTitle')
        assert not errors, errors
        print(width, 'OK tabs, double-tap +2, pinch allowed, 16px inputs, guide enlargement')
    finally:
        ctx.close()


if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args=arg.parse_args()
    server,url=serve(ROOT)
    try:
        with sync_playwright() as pw:
            browser=(pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine=='webkit' else
                     pw.chromium.launch(executable_path=shutil.which('chromium')))
            try:
                for w in WIDTHS:
                    check(browser,url,w)
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
