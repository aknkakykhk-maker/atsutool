"""前の公開版(base)を使っていた人が、今の版(app)に更新した時に、手持ち・✎・固定・写真が残るか。架空の手持ちだけ"""
import functools,http.server,json,os,sys,threading,traceback
from lib import *
from tour import inv
FROM=sys.argv[2] if len(sys.argv)>2 else 'base'
class H(http.server.SimpleHTTPRequestHandler):
    root='base'
    def translate_path(self,p):
        self.directory=os.path.abspath(H.root);return super().translate_path(p)
    def end_headers(self):
        self.send_header('Cache-Control','max-age=600');super().end_headers()
    def log_message(self,*a):pass
srv=http.server.ThreadingHTTPServer(('127.0.0.1',0),H);threading.Thread(target=srv.serve_forever,daemon=True).start()
U='http://127.0.0.1:%d/'%srv.server_port
OLDV=json.load(open(FROM+'/version.json'));NEWV=json.load(open('app/version.json'))
DUMP="()=>Object.fromEntries(Object.keys(localStorage).sort().map(k=>[k,localStorage[k]]))"
SHOTS="""()=>new Promise((ok,ng)=>{const r=indexedDB.open('lmf_shots',1);r.onupgradeneeded=()=>r.result.createObjectStore('im');r.onerror=()=>ng(r.error);r.onsuccess=()=>{const s=r.result.transaction('im').objectStore('im'),k=s.getAllKeys(),v=s.getAll();v.onsuccess=()=>{r.result.close();ok(JSON.stringify([k.result,v.result]))}}})"""
PUTS="""([ids,url])=>new Promise((ok,ng)=>{const r=indexedDB.open('lmf_shots',1);r.onupgradeneeded=()=>r.result.createObjectStore('im');r.onerror=()=>ng(r.error);r.onsuccess=()=>{const t=r.result.transaction('im','readwrite'),s=t.objectStore('im');ids.forEach((id,i)=>[0,1,2].forEach(k=>s.put([url+'#'+i+k],id+':'+k)));t.oncomplete=()=>{r.result.close();ok(ids.length*3)}}})"""
DOT='data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=='
SIX=dict(p1='ライガー',g1='ハム',g2='モッチー',p2='ゲル',g3='スエゾー',g4='ニャー')
N=dict(a3='3',a2='2',an0='3',an1='2',an2='4',an='9',b3='2',b2='1',bn0='5',bn1='1',bn2='0',bn='6',x1='0',x2='0',xt='0')
CM=dict(countMode=dict(a='input',b='input'),v3=1,view='plan',step=3,rev=False,sub={},subMode='レア等',act='p1',kinVersion=1,gsame1=1,diff2=True,diff=True)
CASES={
 '固定なし':dict(CM,c='ドラゴン',lk={},ov={}),
 '親①だけ固定':dict(CM,c='ドラゴン',p1='ライガー',lk=dict(p1=True),ov={}),
 '6体固定':dict(CM,c='ドラゴン',**SIX,lk={k:True for k in SIX},ov={}),
 '6体固定と✎':dict(CM,c='ドラゴン',**SIX,lk={k:True for k in SIX},ov={'ドラゴン>ライガー':33.5,'ライガー>ゲル':12}),
 'サブも同じ':dict(CM,c='ザン',**SIX,lk={k:True for k in SIX},ov={},subMode='same'),
}
SL=['c','p1','g1','g2','p2','g3','g4']
def state(p):
    s=json.loads(p.evaluate("localStorage.lmf_aisho_v1"));return s
def result(p):
    q=p.locator('#res .affGraph').first
    return q.get_attribute('aria-label') if q.count() else None
def ver(p):return p.evaluate("new URL(document.querySelector('a[data-guide]').href).searchParams.get('v')")
def run(pw,eng,w):
    bad=[];ok=lambda c,m:None if c else bad.append(m)
    H.root=FROM;p=open_page(pw,eng,w,U);p.set_default_timeout(10000)
    p.goto(U+'#home');units=inv(29)
    p.evaluate("([u,n,s])=>{localStorage.clear();localStorage.lmf_hiden_v1=JSON.stringify(u);localStorage.lmf_hiden_groups_v1=JSON.stringify(['春の大会用','保管']);localStorage.lmf_tiles_v1='5';localStorage.lmf_aisho_v1=JSON.stringify({...s,...n,ex:['ワーム'],own:['ハム','ゲル']})}",[units,N,CASES['6体固定と✎']])
    print(eng,w,'写真',p.evaluate(PUTS,[[u['id'] for u in units],DOT]))
    p.goto(U+'?a=1#plan');p.wait_for_timeout(500);ok(ver(p)==OLDV['version'],'前の版で始まっていない '+str(ver(p)))
    p.goto(U+'?a=2#list');p.wait_for_selector('#hl [data-hopen]');p.wait_for_timeout(400)
    before=p.evaluate(DUMP);photos=p.evaluate(SHOTS);r0=None
    p.locator('#nav [data-tab=plan]').tap();p.wait_for_timeout(400);r0=result(p)
    # 本体を開いたまま、配信だけ新しくなる
    H.root='app'
    p.evaluate("document.dispatchEvent(new Event('visibilitychange'))")
    p.locator('html[data-update]').wait_for(state='attached')
    ok(result(p)==r0,'更新前の画面が変わった')
    p.locator('#nav [data-tab=home]').tap();p.locator('#updateApply').wait_for()
    msg=p.locator('#updateMessage').inner_text();ok(NEWV['message'] in msg.replace('\n',''),'お知らせの文 '+msg[:80]);shot(p,f'u_{FROM}_{eng}{w}_notice')
    with p.expect_navigation():p.locator('#updateApply').tap()
    p.wait_for_timeout(900);ok(ver(p)==NEWV['version'],'更新後の版 '+str(ver(p)))
    shot(p,f'u_{FROM}_{eng}{w}_done')
    after=p.evaluate(DUMP);A,B=json.loads(before['lmf_aisho_v1']),json.loads(after['lmf_aisho_v1'])
    for k in before:
        if k!='lmf_aisho_v1':ok(after.get(k)==before[k],'保存が変わった '+k)
    ok(p.evaluate(SHOTS)==photos,'写真が変わった')
    dif={k:(A.get(k),B.get(k)) for k in {*A,*B} if A.get(k)!=B.get(k)};print(eng,w,'設定の違い',json.dumps(dif,ensure_ascii=False)[:400]);ok(not {k for k in dif if k in ('ov','lk','c','ex','own','sub','subMode',*SIX,*N)},'設定が変わった '+str(dif))
    if p.locator('#updateDone').count() and p.locator('#updateLater').is_visible():p.locator('#updateLater').tap()
    p.goto(U+'?v='+NEWV['version']+'#list');p.wait_for_selector('#hl [data-hopen]');n=p.locator('#hl [data-hopen]').count();print(eng,w,'一覧',n)
    # 写真つきのセットを開く
    p.locator('#hl [data-hopen]').first.tap();p.wait_for_timeout(500);shot(p,f'u_{FROM}_{eng}{w}_set')
    p.goto(U+'?b=1#plan');p.wait_for_timeout(500);print(eng,w,'✎6体',r0,'→',result(p));shot(p,f'u_{FROM}_{eng}{w}_plan')
    ok('2件編集中' in p.locator('#calc').inner_text() if p.locator('#calc').count() else False,'✎の件数が出ない '+(p.locator('#calc').text_content() or '')[:60]) if p.locator('#calc').is_visible() else ok('2件編集中' in (p.locator('#calc').text_content() or ''),'✎の件数が無い')
    # 4通りの保存を、前の版で開いてから今の版で開く
    for name,s in CASES.items():
        H.root=FROM;p.goto(U+'?c=%s0#home'%hash(name));p.evaluate("([s,n])=>{localStorage.lmf_aisho_v1=JSON.stringify({...s,...n})}",[s,N])
        p.goto(U+'?c=%s1#plan'%hash(name));p.wait_for_timeout(500);s0,x0=state(p),result(p)
        H.root='app';p.goto(U+'?c=%s2#plan'%hash(name));p.wait_for_timeout(500);s1,x1=state(p),result(p)
        print(eng,w,name,'\n   前',[s0.get(k) for k in SL],x0,'\n   今',[s1.get(k) for k in SL],x1)
        for k in s['lk']:ok(s1[k]==s[k] and s1['lk'].get(k),name+' 固定が変わった '+k)
        ok(s1['ov']==s['ov'],name+' ✎が変わった');ok(s1['c']==s['c'],name+' 子が変わった');ok(bool(x1),name+' 結果が出ない');shot(p,f'u_{FROM}_{eng}{w}_{list(CASES).index(name)}')
    # ✎を1つ戻すと、今の版の値になる
    p.evaluate("([s,n])=>{localStorage.lmf_aisho_v1=JSON.stringify({...s,...n})}",[CASES['6体固定と✎'],N]);p.goto(U+'?d=1#plan');p.wait_for_timeout(400)
    print(eng,w,'戻すボタン',p.locator('[data-ovr]').count(),'全部戻す',p.locator('[data-ovall]').count())
    # 前の版に戻しても読める
    H.root=FROM;p.goto(U+'?e=1#list');p.wait_for_selector('#hl [data-hopen]');ok(p.locator('#hl [data-hopen]').count()==n,'前の版に戻すと数が違う');ok(p.evaluate('localStorage.lmf_hiden_v1')==before['lmf_hiden_v1'],'前の版に戻すと手持ちが違う');ok(p.evaluate(SHOTS)==photos,'前の版に戻すと写真が違う')
    ok(not p.errors,'画面の失敗 '+str(p.errors[:3]))
    print('UPD',eng,w,'合格' if not bad else '不合格',bad,flush=True);p.context.browser.close()
if __name__=='__main__':
    with sync_playwright() as pw:
        for w in (320,390,430):
            try:run(pw,sys.argv[1],w)
            except Exception:print('UPD',sys.argv[1],w,'止まった',traceback.format_exc()[-900:],flush=True)
