# ホームの前（公開中）と後。Safariで見える高さと、ホーム画面に追加した時の高さ
import sys,pathlib
sys.path.insert(0,'app/tests')
from mobile import sample,serve
from playwright.sync_api import sync_playwright
out=pathlib.Path('out')
with sync_playwright() as pw:
    b=pw.webkit.launch()
    for name in ('cur','app'):
        s,url=serve(pathlib.Path(name).resolve())
        for w,h in ((320,568),(375,667),(390,664),(390,844),(430,932)):
            for n in (0,29):
                p=b.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True,locale='ja-JP',device_scale_factor=2)
                p.goto(url)
                if n:
                    p.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)',sample(n));p.goto(url+'?a=1')
                p.locator('#home .easyChoices').wait_for()
                print(name,w,h,n,p.evaluate("""()=>{const y=s=>{const e=document.querySelector(s);return e?Math.round(e.getBoundingClientRect().bottom):null};return {選ぶ:y('#home .easyChoices'),一覧:y('#home [data-go=list]'),ボス:y('#home .hcs2'),手持ち:y('#home .hcg'),全体:document.documentElement.scrollHeight,ナビ:Math.round(document.querySelector('#nav').getBoundingClientRect().top)}}"""))
                p.screenshot(path=out/f'home-{name}-{w}x{h}-{n}.png');p.close()
        s.shutdown()
    b.close()
