"""Check the movie in a mobile browser.

python tests/player.py --ranges --continuous
python tests/player.py --engine webkit --repeat
"""
import argparse
from http.server import ThreadingHTTPServer
import os
from pathlib import Path
import shutil
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from guide_cache import Switch, V
from mobile import WIDTHS, ROOT, serve

ap=argparse.ArgumentParser()
ap.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
ap.add_argument('--ranges',action='store_true',help='Test with local HTTP 206 responses, instead of whole-file fallback')
ap.add_argument('--site',help='Read-only root for the published version')
ap.add_argument('--out',type=Path)
ap.add_argument('--continuous',action='store_true',help='Also play the complete movie once at 390px')
ap.add_argument('--repeat',action='store_true',help='Seek backwards and forwards between the second and last chapters')
args=ap.parse_args()
CHAPTERS=[0,31,74,111,134,179,217]

def check(browser,w,h,url):
    page=browser.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True,locale='ja-JP',reduced_motion='reduce')
    page.set_default_timeout(45000 if args.site else 18000)
    errors=[]
    req=[]
    def verify_request(r):
        if not r.url.startswith((url,'blob:','data:')) or r.method not in ('GET','HEAD'):
            errors.append((r.method, r.url[:120]))
        if '.mp4' in r.url: req.append(r.url)
    page.on('request',verify_request)
    page.on('pageerror', lambda e: errors.append(str(e)))
    page.on('response',lambda r:errors.append((r.status,r.url)) if r.status>=400 else None)
    guide=url+'guide.html'+V
    page.goto(guide,wait_until='domcontentloaded')
    loc=page.locator
    def tap(sel):loc(sel).first.tap()
    def shot(tag):
        if args.out:
            args.out.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=args.out/f'{tag}-{w}.png',animations='disabled')
    def fit(caption=False):
        box=loc('#film').bounding_box()
        nav=loc('#guideTabs').bounding_box()
        assert box['y']>=-1 and box['y']+box['height']<=nav['y']-1,(box,nav)
        assert box['width']<=w and page.evaluate("document.documentElement.scrollWidth <=innerWidth+1")
        if caption:
            btn=loc('.filmParts [data-time]').first.bounding_box()
            assert btn['y']+btn['height']<=nav['y'],(btn,nav)
        return round(box['height'])
    assert not req
    shot('menu')
    tap('.fgWatch')
    expect(loc('#film')).to_be_visible()
    print(w,'video area',fit(True),'codec',page.evaluate("""document.querySelector('#film').canPlayType('video/mp4; codecs="avc1.64001F, mp4a.40.2"')"""),flush=True)
    page.wait_for_function("document.querySelector('#film').readyState>=1||document.querySelector('#film').error",timeout=30000)
    page.wait_for_timeout(300)
    shot('poster')
    v=loc('#film')
    assert v.evaluate('v=>v.paused && v.videoWidth===720 && v.videoHeight===1280 && Math.abs(v.duration-231)<.05'),v.evaluate('v=>[v.error?.message,v.videoWidth,v.duration]')
    expect(loc('.filmNotes button')).to_have_count(62)
    if args.continuous and w==390:
        v.evaluate("""v=>{
            window.seenCues=new Set();
            v.addEventListener('timeupdate',()=>{
                seenCues.add(document.querySelector('.filmNotes [aria-current]').dataset.time)
            })
        }""")
        tap('.filmParts [data-time="0"]')
        page.wait_for_function('document.querySelector("#film").ended',timeout=300000)
        assert page.evaluate('Array.from(seenCues)')==loc('.filmNotes button').evaluate_all('bs=>bs.map(b=>b.dataset.time)')
        assert v.evaluate('v=>!v.error&&Math.abs(v.duration-v.currentTime)<.1')
        print(w,'PASS uninterrupted playback, all captions advanced in order',flush=True)
    sequence=CHAPTERS+([CHAPTERS[1],CHAPTERS[-1]]*3 if args.repeat else [])
    for t in sequence:
        tap(f'.filmParts [data-time="{t}"]')
        page.wait_for_function('''t=>{
            const v=document.querySelector('#film');
            return !v.paused&&!v.seeking&&v.currentTime>t+.19&&v.currentTime<t+3
        }''',arg=t)
        expect(loc(f'.filmParts [data-time="{t}"]')).to_have_attribute('aria-current','time')
        fit()
    tap('#jumpNotes')
    expect(loc('.filmNotes button[aria-current]')).to_be_visible()
    shot('jumpNotes')
    v.evaluate('v=>v.pause()')
    tap('.filmNotes [data-time="223"]')
    page.wait_for_function("""()=>{
        const v=document.querySelector('#film');
        return !v.seeking && !v.paused && v.currentTime>223.1 && v.currentTime<226
    }""")
    fit()
    tap('#tocLink')
    expect(loc('#menu')).to_be_visible()
    assert v.evaluate('v=>v.paused')
    for target in ([15,63,108,163,196,227] if w==390 else [179]):
        page.goto(guide+'#watch/'+str(target),wait_until='domcontentloaded')
        page.wait_for_function('''t=>{
           const v=document.querySelector('#film');
           return v.readyState>=2 && v.paused && !v.seeking && Math.abs(v.currentTime-t-.625)<0.1
        }''',arg=target)
        expect(loc(f'.filmNotes button[data-time="{target}"]')).to_have_attribute('aria-current','time')
        fit(True)
    page.goto(guide+'#watch/192',wait_until='domcontentloaded')
    page.wait_for_function("""()=>{
        const v=document.querySelector('#film')
        return v.paused && v.readyState>=2 && !v.seeking && Math.abs(v.currentTime-192.625)<.1
    }""")
    v.evaluate("v=>v.play()")
    page.wait_for_function("document.querySelector('#film').currentTime>=193.75")
    shot('playing')
    tap('#guideTabs [data-tab=ref]')
    expect(loc('#kinGrid')).to_be_visible()
    page.go_back(wait_until='domcontentloaded')
    expect(v).to_be_visible()
    assert v.evaluate('v=>v.paused')
    if not args.site:
        fallback=any('&full=1' in link for link in req)
        if args.ranges:
            assert Switch.served_ranges and not fallback,req
        else:
            assert fallback,req
    assert not errors,errors
    print(w,'PASS all seven chapters, transcript, deep links, no autoplay, back, requests',len(req),flush=True)
    page.close()

if __name__=='__main__':
    http=None
    if args.site:base=args.site.rstrip('/')+'/'
    elif args.ranges:
        Switch.current=ROOT
        Switch.ranges=True
        Switch.served_ranges=[]
        Switch.requests=[]
        http=ThreadingHTTPServer(('127.0.0.1',0),Switch)
        Thread(target=http.serve_forever,daemon=True).start()
        base='http://127.0.0.1:%d/'%http.server_port
    else:http,base=serve(ROOT)
    try:
        with sync_playwright() as pw:
            engine = pw.webkit if args.engine=='webkit' else pw.chromium
            executable = engine.executable_path if args.engine=='webkit' else shutil.which('chromium')
            proxy = os.environ.get('https_proxy') if args.site else None
            browser = engine.launch(executable_path=executable, proxy={'server':proxy} if proxy else None)
            try:
                for w,h in WIDTHS.items():
                    check(browser,w,h,base)
            finally:
                browser.close()
    finally:
        if http:
            http.shutdown()
            http.server_close()
