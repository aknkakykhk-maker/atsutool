# ガイドに足した手順の見え方
import sys,pathlib
sys.path.insert(0,'app/tests')
from mobile import serve
from playwright.sync_api import sync_playwright
with sync_playwright() as pw:
    b=pw.webkit.launch();s,url=serve(pathlib.Path('app').resolve())
    for n in (17,18,19,20):
     for w,h in ((390,844),(320,568)):
         p=b.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True,locale='ja-JP',device_scale_factor=2)
         p.goto(url+'guide.html#plan/%d'%n);p.wait_for_load_state('networkidle');p.wait_for_timeout(400)
         print(w,p.evaluate("[...document.querySelectorAll('article h2,article h3')].map(e=>e.textContent)"),p.evaluate("[...document.images].filter(i=>!i.naturalWidth).map(i=>i.src)"))
         p.screenshot(path=f'out/gstep-{n}-{w}.png');p.screenshot(path=f'out/gstep-full-{n}-{w}.png',full_page=True);p.close()
    b.close()
