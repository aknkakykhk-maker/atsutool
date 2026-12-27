# 前(main)と後で、動かさずに見える数と、着くまでの距離を比べる
import json
from concurrent.futures import ProcessPoolExecutor
from tour import *
JS='''()=>{const v=e=>e&&e.getBoundingClientRect().height>0,nav=document.querySelector('#nav').getBoundingClientRect().top,act=document.querySelector('#actb:not([hidden])'),bot=v(act)?act.getBoundingClientRect().top:nav,top=document.querySelector('#top').getBoundingClientRect().bottom;
const L=(s,b=bot)=>[...document.querySelectorAll(s)].filter(v).map(e=>e.getBoundingClientRect()),full=(s,b=bot)=>L(s).filter(r=>r.top>=top-1&&r.bottom<=b+1).length;
return {rows:full('#rail .r'),above:L('#rail .r').length?Math.round(L('#rail .r')[0].top-top):null,sets:full('#hl [data-hopen]'),setAbove:L('#hl [data-hopen]').length?Math.round(L('#hl [data-hopen]')[0].top-top):null,kids:full('#lc .chip'),boss:L('#home .hcs2').length?Math.round(L('#home .hcs2')[0].bottom-nav):null,home:full('#home button,#home a'),bres:full('#bres .hrw'),total:document.documentElement.scrollHeight}}'''
def one(a):
    w,which=a;R={}
    with sync_playwright() as pw:
        p=open_page(pw,'webkit',w,APP if which=='app' else BASE);p.set_default_timeout(15000)
        def put(k):p.evaluate('scrollTo(0,0)');p.wait_for_timeout(120);R[k]={a:b for a,b in p.evaluate(JS).items() if b}
        load(p,'home');put('ホーム');load(p,'list');put('手持ち 顔')
        if which=='app':
            p.locator('[data-hgv=g]').tap()
            p.locator('#faceSize [data-tiles="%d"]'%(5 if w==320 else 6)).tap();p.locator('[data-hgv=g]').tap();put('手持ち 顔 最小')
        p.locator('[data-hgv=l]').tap();put('手持ち 行');load(p,'boss');put('ボスモン');load(p,'plan');put('育てる子');p.locator('#lc [data-c=ザン]').tap();put('組み合わせ 親①')
        load(p,'rev',**V);put('逆引き 1');p.locator('#hd [data-step="2"]').tap();put('逆引き 2')
    return w,which,R
if __name__=='__main__':
    with ProcessPoolExecutor(3) as ex:
        T={(w,x):r for w,x,r in ex.map(one,[(w,x) for w in (390,320,430) for x in ('base','app')])}
    for w in (390,320,430):
        for k in T[w,'app']:print(w,k,'前',json.dumps(T[w,'base'].get(k,{}),ensure_ascii=False),'後',json.dumps(T[w,'app'][k],ensure_ascii=False))
