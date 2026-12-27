import json,os,sys
from playwright.sync_api import sync_playwright
APP='http://127.0.0.1:8000/index.html';BASE='http://127.0.0.1:8001/index.html'
SIZES={320:(568,0,0),375:(667,20,0),390:(844,47,34),430:(932,59,34)}
def open_page(pw,engine,width,url=APP,insets=True,motion=False,scale=2,video=None):
    h,t,b=SIZES[width]
    br=getattr(pw,engine).launch()
    kw=dict(viewport={'width':width,'height':h},device_scale_factor=scale,is_mobile=True,has_touch=True,locale='ja-JP',timezone_id='Asia/Tokyo',reduced_motion='no-preference' if motion else 'reduce')
    if video: kw.update(record_video_dir=video,record_video_size={'width':width,'height':h})
    c=br.new_context(**kw)
    if insets: c.add_init_script("document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');s.textContent=':root{--sat:%dpx!important;--sab:%dpx!important}';document.head.append(s)})"%(t,b))
    p=c.new_page();p.set_default_timeout(6000);p.errors=[];p.on('pageerror',lambda e:p.errors.append(str(e)))
    p.app=url
    return p
def go(p,frag,**state):
    p.goto(p.app+'?t=0#'+frag);p.evaluate('localStorage.clear()')
    if state:
        p.evaluate("v=>{const s=JSON.parse(localStorage.lmf_aisho_v1||'{}');Object.assign(s,v);localStorage.lmf_aisho_v1=JSON.stringify(s)}",state)
    p.goto(p.app+'?t=1#'+frag)
def tap(p,css,n=0):
    q=p.locator(css).nth(n);q.scroll_into_view_if_needed();q.tap()
def shot(p,name):
    p.wait_for_timeout(120);p.screenshot(path=f'out/{name}.png')
