# 全部の画面を、架空の手持ちで順に撮る。tour.py 幅,エンジン,前後…
import traceback,sys
from concurrent.futures import ProcessPoolExecutor
from lib import *
SPS=['ライガー','ハム','モッチー','ドラゴン','スエゾー','ピクシー','ゲル','ユグドラシル','ニャー','ディノ','ケンタウロス','キジン','ゴーレム','シンリュウ']
NMS=['風の音','ムー朝','青い星','日の光秘伝','花の種','夜空','白い雲','火の子','赤ノロ秘伝','雪どけ水','海の歌','森のくま','月あかり','そよ風']
CUP=['ウィナーズ杯','桔梗賞制覇','ワールドモンスターズ杯','グレイテスト４']
def inv(n):
    R=[]
    for i in range(n):
        m=[dict(n=x,nb=(i*k+k)%7,t=[CUP[(i+j)%4] for j in range((i+k)%4)]) for k,x in enumerate((NMS[i%14]+(str(i//14+1) if i>13 else ''),'朝露','優しき風'))]
        if i%3==0:
            for x in m:x['t']=list(dict.fromkeys(x['t']+['ウィナーズ杯']))
        if i%5==1:m[0]['bm']=[dict(n='ムー',s=2)];m[1]['ld']=[dict(n='漆黒',s=1)]
        R.append(dict(id='ex%d'%i,n=m[0]['n'],pw='' if i==9 else str(987654-i*3177 if i%6==0 else 7654321-i*91177),sp=[SPS[i%14],SPS[(i*3+1)%14],SPS[(i*5+2)%14]],grp='春の大会用' if i%4==1 else '',m=m))
    return R
V=dict(a3=3,a2=2,an0=3,an1=2,an2=4,b3=2,b2=1,bn0=5,bn1=1,bn2=0)
def load(p,frag,n=29,**st):
    p.goto(p.app+'?t=0#'+frag);p.evaluate('''([r,s])=>{localStorage.clear();if(r.length)localStorage.lmf_hiden_v1=JSON.stringify(r);localStorage.lmf_aisho_v1=JSON.stringify(s)}''',[inv(n),st]);p.goto(p.app+'?t=1#'+frag);p.wait_for_timeout(250)
def job(a):
    engine,w,which=a;log=[];n=f'{which}_{engine[:2]}{w}_'
    with sync_playwright() as pw:
        p=open_page(pw,engine,w,APP if which=='app' else BASE);p.set_default_timeout(9000)
        def S(k,y=0):
            if y is not None:p.evaluate('y=>scrollTo(0,y)',y)
            shot(p,n+k)
        def t(css,i=0):
            if which=='base' and ('pickset' in css or 'faceSize' in css):return
            q=p.locator(css).nth(i);q.scroll_into_view_if_needed();q.tap();p.wait_for_timeout(120)
        def close():p.locator('.sheet:not([hidden]) .shx, .sheet.on .shx').first.tap()
        def part(name,f):
            try:f()
            except Exception:
                log.append(f'NG {n}{name}\n'+traceback.format_exc()[-500:]);shot(p,n+'NG_'+name)
        def home():
            load(p,'home',0);S('h0');load(p,'home');S('h1');S('h1b',99999)
        def hold():
            load(p,'list');S('l1');t('[data-hgv=g]');S('l1z');t('#faceSize [data-tiles="6"]') if w>359 else t('#faceSize [data-tiles="5"]');S('l1six');t('#faceSize [data-tiles="3"]');S('l1big');t('#faceSize [data-tiles="4"]');S('l1four');t('[data-hgv=g]');t('[data-hgv=l]');S('l2');t('[data-hgv=g]')
            t('#hfb');S('l_flt',None);load(p,'list');t('#hsob');S('l_sort',None);load(p,'list');t('#groupToggle');S('l_grp');load(p,'list');t('#ivToggle');S('l_iv')
            load(p,'list');t('#hl [data-hopen]',1);S('l_det',None)
            load(p,'list',3);S('l3');load(p,'list');p.locator('#hq').fill('風');p.wait_for_timeout(200);S('l_find');load(p,'boss');S('boss');load(p,'reg');S('reg');S('regb',99999)
        def plan():
            load(p,'plan');S('p1');t('#lc [data-c=ザン]');S('p2');S('p2b',500);t('#rail .col.act button[data-p]',0);S('p2s');t('[data-opt]');S('p3');S('p3b',99999);t('#res [data-sheet=ex]');S('p_ex',None)
        def rev():
            load(p,'rev',**V);S('r1');t('#rail .col.act button[data-p]',2);S('r1s');t('.handDoor');S('r_hand');load(p,'rev',**V);t('#rail .col.act button[data-p]',2);t('[data-step="2"]');S('r2');S('r2b',400);t('[data-pickset]');S('r2set');t('[data-sheet=flt]');S('r_flt',None)
            load(p,'rev');t('#hd [data-step="2"]');t('[data-pickset]');t('#ph [data-subkey]');S('r_sub',None);load(p,'rev');t('.resetOpen');S('r_reset',None)
        def ref():
            load(p,'ref');S('t_fam');S('t_famb',600)
            for k in ('mon','all','conv','how'):t(f'[data-rt={k}]');S('t_'+k)
        for f in (home,hold,plan,rev,ref):part(f.__name__,f)
        log.append(f'ok {a} {p.errors}')
    return '\n'.join(log)
if __name__=='__main__':
    J=[(e,int(w),x) for e,w,x in (s.split('.') for s in sys.argv[1:])]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job,J):print(r,flush=True)
