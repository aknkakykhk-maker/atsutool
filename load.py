import time
from lib import *
with sync_playwright() as pw:
    for n in range(3):
        for name,url in (('前',BASE),('後',APP)):
            for e in ('webkit','chromium'):
                p=open_page(pw,e,390,url);t=time.time();p.goto(url+'#plan');a=time.time()-t;p.locator('#lc [data-c=ドラゴン]').tap();b=time.time()-t;p.locator('[data-opt]').first.tap();p.locator('#res .affGraph').wait_for();print(name,e,f'開く {a:.2f} 1回目の押し {b:.2f} 結果 {time.time()-t:.2f}',flush=True);p.context.browser.close()
