# 入口の絵だけを、画面の大きさごとに3倍で撮る
import sys,pathlib
sys.path.insert(0,'app/tests')
from mobile import sample,serve
from playwright.sync_api import sync_playwright
out=pathlib.Path('out')
with sync_playwright() as pw:
    b=pw.webkit.launch()
    for name in ('cur','app'):
        s,url=serve(pathlib.Path(name).resolve())
        for w,h in ((320,568),(320,720),(390,844),(430,932)):
            p=b.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True,locale='ja-JP',device_scale_factor=3)
            p.goto(url);p.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)',sample(29));p.goto(url+'?a=1')
            p.locator('#home .easyChoices').wait_for();p.evaluate('document.fonts.ready')
            a=p.locator('#home .easyChoices').bounding_box();z=p.locator('#home .homePairs').bounding_box()
            p.screenshot(path=out/f'z-{name}-{w}x{h}.png',clip=dict(x=0,y=a['y']-4,width=w,height=z['y']+z['height']-a['y']+12));p.close()
        s.shutdown()
    b.close()
