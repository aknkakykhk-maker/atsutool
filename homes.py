# 公開版と、数える仕組みを入れた版で、5つの画面を画素で比べる
import sys,pathlib
sys.path.insert(0,'app/tests')
from mobile import sample,serve
from playwright.sync_api import sync_playwright
out=pathlib.Path('out');pics={}
with sync_playwright() as pw:
    for eng in ('webkit','chromium'):
        b=getattr(pw,eng).launch()
        for name in ('cur','app'):
            s,url=serve(pathlib.Path(name).resolve())
            for w,h in ((320,568),(390,844),(430,932)):
                p=b.new_page(viewport=dict(width=w,height=h),is_mobile=True,has_touch=True,locale='ja-JP',device_scale_factor=2)
                p.goto(url);p.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)',sample(5));p.goto(url+'?a=1')
                p.locator('#home .easyChoices').wait_for();p.evaluate('document.fonts.ready')
                if w==390 and eng=='webkit':p.screenshot(path=out/f'home-{name}.png')
                # 更新の日時だけは変わるので、同じ字にそろえて比べる
                print(p.evaluate("""()=>{let n=0;const w=document.createTreeWalker(document.querySelector('#hd'),4);while(w.nextNode()){const t=w.currentNode;if(/\\d{4}\\/\\d\\d\\/\\d\\d/.test(t.data)){t.data=t.data.replace(/\\d{4}\\/\\d\\d\\/\\d\\d \\d\\d:\\d\\d/,'2027/01/01 00:00');n++}}return n}"""),end=' ')
                for t in ('home','plan','rev','mine','table'):
                    n=p.locator(f'#nav [data-tab={t}]')
                    if not n.count():print('無い',t);continue
                    n.tap();p.wait_for_timeout(700);pics[eng,name,w,t]=p.screenshot(animations='disabled')
                p.close()
            s.shutdown()
        b.close()
print()
for (e,n,w,t),v in pics.items():
    if n=='app':
        same=v==pics[e,'cur',w,t];print(e,w,t,'同じ' if same else '違う')
        if not same:(out/f'd-{e}-{w}-{t}-app.png').write_bytes(v);(out/f'd-{e}-{w}-{t}-cur.png').write_bytes(pics[e,'cur',w,t])
