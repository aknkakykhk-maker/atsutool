"""Undo a reviewed registration without losing edits or overwriting another tab.

Runs against local Chromium with fictional data. The tap handlers, browser storage,
image transactions and reloads are real. No external files or user profile needed.
"""
import shutil
import recognition
from playwright.sync_api import expect, sync_playwright

recognition.HARNESS = recognition.HARNESS.replace(
    'SHOT, runShots,', 'SHOT, gGet:k=>gGet(k), gPut:(...a)=>gPut(...a), get gReady(){return gReady}, shotKey:()=>shotKey(), runShots,')
DRAFT = 'lmf_hiden_draft'
INVENTORY = 'lmf_hiden_v1'


def prepare(p, replace):
    p.evaluate("""async replace => {
        const r=recHarness;
        await r.gReady;
        const image=color=>{
            const c=document.createElement('canvas');
            c.width=135;c.height=35;
            const ctx=c.getContext('2d');ctx.fillStyle=color;ctx.fillRect(0,0,c.width,c.height);
            return c.toDataURL()
        };
        const old=image('navy'),current=image('orange');
        const m=['さくら','こはく','すず'].map(n=>({n,raw:n,nb:1,t:['ウィナーズ杯'],ic:'',bm:[],ld:[],fx:[],unk:0}));
        const u={id:'unitA',n:'さくら',m,ic:['','',''],pw:'12345',sp:['ピクシー','ライガー','モッチー']};
        const a={...u,nTouched:true,grp:'対戦',use:true,useT:true,op:true,ed:-1};
        if(replace){
            localStorage.lmf_hiden_v1=JSON.stringify([u]);
            await r.gPut('unitA:0',[old]);
            a.dup=a.choice='unitA';a.mode='over';a.asNew=false;
        }
        const gk=r.shotKey();
        await r.gPut(gk,[current]);
        a.m[0].gk=gk;a.m[0].nb=2;a.m[0].nbT=true;
        localStorage.lmf_hiden_draft=JSON.stringify({t:Date.now(),items:[a],slots:[],bad:[]});
        sessionStorage.testPictures=JSON.stringify({old,current,gk});
    }""", replace)
    p.reload()
    expect(p.locator('[data-rvsave]')).to_be_enabled()
    p.locator('[data-rvsave]').tap()
    expect(p.locator('#toast button')).to_be_visible()
    rows = p.evaluate('JSON.parse(localStorage.lmf_hiden_v1)')
    assert len(rows)==1 and rows[0]['m'][0]['nb']==2 and rows[0]['grp']=='対戦'
    assert p.evaluate('!localStorage.lmf_hiden_draft')
    return rows


def check(p,mode):
    replace=mode=='replace'
    rows=prepare(p,replace)
    if mode in [INVENTORY,DRAFT]:
        p.evaluate("""block=>{
          const orig=Storage.prototype.setItem;
          Storage.prototype.setItem=function(k,v){
            if(k===block)throw new DOMException('simulated full storage','QuotaExceededError');
            return orig.call(this,k,v)
          }
        }""",mode)
    if mode=='other':
        other=p.context.new_page()
        try:
            other.goto(p.url)
            value=other.evaluate("""()=>localStorage.lmf_hiden_draft=JSON.stringify({
              t:Date.now(),items:[],slots:[{pw:'56789',ic:'',c:[]}],bad:[]})""")
        finally:
            other.close()
    p.locator('#toast button').tap()
    if mode in ('other',INVENTORY,DRAFT):
        expect(p.locator('#saveError')).to_be_visible()
        assert p.evaluate('JSON.parse(localStorage.lmf_hiden_v1)')==rows
        assert p.evaluate('localStorage.getItem("lmf_hiden_draft")')==(value if mode=='other' else None)
    else:
        expect(p.locator('#toast')).to_contain_text('元に戻しました')
        assert p.locator('#hrev').is_visible()
        expect(p.locator('#rvm0_0')).to_have_value('さくら')
        p.reload()
        expect(p.locator('#rvm0_2')).to_have_value('すず')
        assert p.evaluate("""()=>{
           const d=JSON.parse(localStorage.lmf_hiden_draft).items[0],u=JSON.parse(localStorage.lmf_hiden_v1);
           return [d.m[0].nb,d.grp,d.pw,d.sp[2],u.map(x=>x.m[0].nb)]
        }""")==[2,'対戦','12345','モッチー',[1] if replace else []]
    assert p.evaluate("""async ([fail,replace,id])=>{
      const r=recHarness,{gk,current,old}=JSON.parse(sessionStorage.testPictures);
      await r.gReady;
      const temp=await r.gGet(gk),saved=await r.gGet(id+':0');
      if(fail)return !temp&&saved?.[0]===current;
      return temp?.[0]===current&&(replace?saved?.[0]===old:!saved)
    }""", [mode not in ('add','replace'),replace,rows[0]['id']])
    print('PASS',mode,flush=True)


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for mode in ['add','replace','other',INVENTORY,DRAFT]:
            with recognition.site(browser,recognition.ROOT,mobile=True) as p:
                check(p,mode)
        browser.close()
