"""迷った札3枚を直すまで。前と後で、押す回数・動かした量・画面。架空の画像だけ"""
import sys,base64,json
from lib import *
sys.path.insert(0,'app/tests')
import importlib.util
src=open('app/tests/ask.py').read()
ns={};exec(compile(src[src.index("SHEET = r'''"):src.index("STATE = '''")],'s','exec'),ns)
def cards():
    out=[list(c) for c in ns['SURE']]
    for i,c in ns['HARD'].items(): out[i]=c
    return out
def run(pw,w,which):
    p=open_page(pw,'webkit',w,APP if which=='app' else BASE);p.set_default_timeout(20000)
    p.goto(p.app+'#reg');p.wait_for_timeout(300)
    data=base64.b64decode(p.evaluate(ns['SHEET'],dict(cards=cards())))
    p.locator('#hshot').set_input_files(dict(name='photo.png',mimeType='image/png',buffer=data))
    p.wait_for_selector('[data-intake], .rvAll, [data-ask], [data-quick-full=check]',timeout=60000);p.wait_for_timeout(600)
    n=f'{which}_we{w}_ask';taps=0;move=0
    shot(p,n+'0')
    y=lambda:p.evaluate('scrollY')
    def tap(q):
        nonlocal taps,move
        a=y();q.scroll_into_view_if_needed();p.wait_for_timeout(60);move+=abs(y()-a);q.tap();taps+=1;p.wait_for_timeout(200)
    if which=='app':
        for i,nm in enumerate(('スナイプ','火山適性','サンドゴーレム')):
            tap(p.locator(f'[data-askname="{nm}"]').first);shot(p,f'{n}{i+1}')
    else:
        tap(p.locator('[data-quick-full=check]').first);shot(p,n+'1');shot(p,n+'1f',full=True) if False else None
        fix={'スナイブ':'スナイプ','火山属性':'火山適性','サンドコーレム':'サンドゴーレム'};i=0
        while p.locator('[data-detailcheck]').count() and i<6:
            box=p.locator('[data-detailcheck]').first
            role=int(box.locator('[data-drole]').input_value());kind=box.locator('select').nth(1).input_value()
            nm=[c for j,c in enumerate(cards()) if j//3==role and c[0]==kind][0][1];nm=fix.get(nm,nm)
            print('CARD',role,kind,nm,flush=True)
            g=box.locator(f'[data-irtext="{nm}"]')
            if g.count(): tap(g.first)
            else:
                q=box.locator('[data-irnames]');a=y();q.scroll_into_view_if_needed();move+=abs(y()-a);q.select_option(nm);taps+=2
            shot(p,f'{n}{i+2}');tap(box.locator('[data-detailuse]'));i+=1
        shot(p,n+'8');tap(p.locator('[data-quick-back]').first)
    shot(p,n+'9')
    print('CMP',which,w,json.dumps(dict(taps=taps,move=round(move),left=p.locator('[data-quick-save]').count(),err=p.errors),ensure_ascii=False),flush=True)
    p.context.browser.close()
with sync_playwright() as pw:
    for w in (390,320):
        for which in ('base','app'):
            try: run(pw,w,which)
            except Exception as e: print('NG',which,w,str(e)[:900],flush=True)
