# 直す前と後を、同じ選択で撮る。見本の組だけで、手持ちは空
from lib import *
SK=['p1','g1','g2','p2','g3','g4']
def plan(c,f,**o):
    return dict(v3=1,gsame1=1,view='plan',step=3,c=c,lastC=c,lk={k:True for k in SK},countMode={'a':'input','b':'input'},**dict(zip(SK,f)),**o)
N=dict(a3=3,a2=2,b3=2,b2=2,an0=3,an1=2,an2=1,bn0=2,bn1=1,bn2=0)
CASES={'dragon':plan('ドラゴン',['ユグドラシル','ガリ','ガリ','キジン','ジョーカー','ジョーカー']),
 'dragonplus':plan('ドラゴン',['ユグドラシル','ガリ','ガリ','キジン','ジョーカー','ジョーカー'],**N),
 'nendoro':plan('ネンドロ',['メタルナー','ガリ','ガリ','ニャー','ピクシー','ピクシー'],**N)}
with sync_playwright() as pw:
    for name,url in (('before',BASE),('after',APP)):
        p=open_page(pw,'webkit',390,url);p.set_default_timeout(30000)
        for k,v in CASES.items():
            go(p,'plan',**v);p.locator('#res .affGraph').wait_for();p.wait_for_timeout(300);shot(p,f'{name}-{k}')
            print(name,k,p.locator('#res .affGraph').get_attribute('aria-label'))
        go(p,'ref');tap(p,'#hd [data-rt=conv]');shot(p,f'{name}-conv');tap(p,'#hd [data-rt=how]');p.locator('#zan').scroll_into_view_if_needed();p.evaluate("document.querySelector('#zan').closest('.scroll').previousElementSibling.scrollIntoView()");p.evaluate('scrollBy(0,-130)');shot(p,f'{name}-zan')
        tap(p,'#hd [data-rt=mon]')
        if not p.locator('#rpick [data-rm=デュラハン]').is_visible(): tap(p,'#rpick [data-rmo]')
        tap(p,'#rpick [data-rm=デュラハン]');p.evaluate('scrollTo(0,0)');shot(p,f'{name}-mon')
        tap(p,'#hd [data-rt=all]');shot(p,f'{name}-all')
        print(name,p.errors);p.context.browser.close()
    p=open_page(pw,'webkit',390,APP.replace('index','guide'))
    for t in ('numbers/1','plan/3','mechanism/2','mechanism/3','mechanism/4','mechanism/5','mechanism/6','match/5','match/6','plan/9','plan/10','plan/14','plan/15','table/1','table/2','table/3','set/1'):
        p.goto(APP.replace('index','guide')+'?x='+t.replace('/','_')+'#'+t);p.wait_for_timeout(1500);shot(p,'guide-'+t.replace('/','_'));p.screenshot(path='out/guidefull-'+t.replace('/','_')+'.png',full_page=True)
    print('guide',p.errors)
