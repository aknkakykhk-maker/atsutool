# 「相性＋」「元の相性」「今の相性」が出る画面を、前と後で撮る。架空の手持ちだけ
import sys
from lib import *
from tour import load,inv,V
def go1(engine,w,which):
    n=f'{which}_{engine[:2]}{w}_'
    with sync_playwright() as pw:
        p=open_page(pw,engine,w,APP if which=='app' else BASE);p.set_default_timeout(8000)
        def S(k,y=0):
            if y is not None:p.evaluate('y=>scrollTo(0,y)',y)
            shot(p,n+k)
        def t(css,i=0):
            q=p.locator(css).nth(i);q.scroll_into_view_if_needed();q.tap();p.wait_for_timeout(200)
        def part(name,f):
            try:f()
            except Exception as e:print('NG',n+name,str(e)[:300].replace('\n',' '),flush=True);shot(p,n+'NG_'+name)
        def hold():
            load(p,'list');p.wait_for_timeout(300);S('list5');t('[data-hgv=g]')
            for k in ((3,4,6) if w>359 else (3,5)):t(f'#faceSize [data-tiles="{k}"]');S(f'list{k}')
            t('[data-hgv=l]');S('listrow');t('#hsob');S('sort',None);t('[data-hs="ex"],[data-hsrt="ex"],[data-hso="ex"]');p.wait_for_timeout(200)
        def sortrow():S('sorted')
        def det():load(p,'list');t('#hl [data-hopen]',1);S('det',None)
        def plan():
            load(p,'plan',**V);t('#lc [data-c=ドラゴン]');S('pick');t('[data-opt]');p.wait_for_timeout(700);S('res');S('res2',330);t('#res [data-part=iii]');p.wait_for_timeout(300);S('be',None);t('[data-be-cancel]');t('#res [data-sheet=ex]');p.wait_for_timeout(700);S('ex',None)
        def reset():load(p,'plan',c='ドラゴン',**V);t('.resetOpen');S('reset',None)
        def rev():load(p,'rev',**V);t('[data-step="2"]');S('rev')
        def ref():load(p,'ref',**V);p.wait_for_timeout(400);S('ref');t('[data-kin-detail]');p.locator('#kinBreakdown').scroll_into_view_if_needed();S('refd',None)
        def inv1():load(p,'plan',**V);t('#lc [data-c=ドラゴン]');p.get_by_role('button',name='手持ちから選ぶ').first.tap();p.wait_for_timeout(500);t('#hl [data-inv-total] .ivDetail summary');S('inv',None)
        def comp():
            load(p,'plan',**V);t('#lc [data-c=ドラゴン]');t('[data-ac-open],[data-ac],button:has-text("2候補を比較")');p.locator('[data-ac-pick]').nth(0).tap() if p.locator('[data-ac-pick]').count() else p.locator('#pl .r, #pw .r, #pk .r, .r').nth(0).tap();p.wait_for_timeout(200)
            S('cmpa',None)
        for f in (hold,sortrow,det,plan,reset,rev,ref,inv1,comp):part(f.__name__,f)
        print('ok',n,p.errors,flush=True);p.context.browser.close()
if __name__=='__main__':go1(*[x if i!=1 else int(x) for i,x in enumerate(sys.argv[1].split('.'))])
