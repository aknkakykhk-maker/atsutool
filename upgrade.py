"""公開中の版の保存を、同じ場所で新しい版が消さずに読むか。新しい版の後で前の版に戻しても読めるか。架空の手持ちだけ"""
import os,json,threading,http.server,functools
from lib import *
from tour import inv
import inspect
class H(http.server.SimpleHTTPRequestHandler):
    root='base'
    def translate_path(self,p):
        self.directory=os.path.abspath(H.root);return super().translate_path(p)
    def log_message(self,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',8123),H);threading.Thread(target=srv.serve_forever,daemon=True).start()
U='http://127.0.0.1:8123/index.html'
DUMP="()=>Object.fromEntries(Object.keys(localStorage).filter(k=>k.startsWith('lmf_')).sort().map(k=>[k,localStorage[k]]))"
with sync_playwright() as pw:
    for eng in ('webkit','chromium'):
        H.root='base';p=open_page(pw,eng,390,U);p.goto(U+'#list')
        units=inv() if not inspect.signature(inv).parameters else inv(29)
        p.evaluate("([u])=>{localStorage.lmf_hiden_v1=JSON.stringify(u);localStorage.lmf_hiden_groups_v1=JSON.stringify(['育成用','保管'])}",[units])
        p.goto(U+'?a=1#plan');p.locator('#lc [data-c=ドラゴン]').tap();p.wait_for_timeout(300);p.goto(U+'?a=2#list');p.wait_for_selector('#hl [data-hopen]');p.wait_for_timeout(400)
        old=p.evaluate(DUMP);n0=p.locator('#hl [data-hopen]').count()
        H.root='app';p.goto(U+'?a=3#list');p.wait_for_selector('#hl [data-hopen]');p.wait_for_timeout(500)
        new=p.evaluate(DUMP);n1=p.locator('#hl [data-hopen]').count();ver=p.content().count('v10-20261228c')
        same={k:old[k]==new.get(k) for k in old if k!='lmf_aisho_v1'};child=p.evaluate("()=>JSON.parse(localStorage.lmf_aisho_v1).c")
        shot(p,f'up_{eng}_list');p.goto(U+'?a=4#plan');p.wait_for_timeout(500);t=p.locator('[data-opt]').first.is_visible();shot(p,f'up_{eng}_plan');p.goto(U+'?a=5#home');p.wait_for_timeout(300);shot(p,f'up_{eng}_home')
        H.root='base';p.goto(U+'?a=6#list');p.wait_for_selector('#hl [data-hopen]');n2=p.locator('#hl [data-hopen]').count();back=p.evaluate(DUMP)
        total=p.evaluate("()=>JSON.parse(localStorage.lmf_hiden_v1).length");print('版',ver,'おまかせ',t,'件',total)
        ok=n0==n1==n2==24 and total==29 and all(same.values()) and back['lmf_hiden_v1']==old['lmf_hiden_v1'] and ver>0 and t and not p.errors
        print('UP',eng,'合格' if ok else '不合格',json.dumps(dict(前=n0,新=n1,戻した後=n2,同じ=same,子=child,消えた名前=[k for k in old if k not in new],足した名前=[k for k in new if k not in old],err=p.errors),ensure_ascii=False),flush=True)
        p.context.browser.close()
