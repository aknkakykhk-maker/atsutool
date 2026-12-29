"""Offline reset checks. The inputs are synthetic. No account or network access."""
import argparse
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from compatibility import ROOT, URL, local_page, source_data

BONUS = ['a3','a2','an0','an1','an2','b3','b2','bn0','bn1','bn2','x1','x2','xt']
VALUES = dict(zip(BONUS, [3,2,1,2,3,4,1,4,5,6,1.5,-2,3]))
SIZES = {320:568, 360:640, 390:844, 430:932, 960:1024}
SLOTS = ['p1','g1','g2','p2','g3','g4']

def run(browser, root, width, out):
    p, errors = local_page(browser, root, width, SIZES[width])
    p.set_default_timeout(9000)
    l = p.locator

    def reload_app():
        # Let WebKit finish the intercepted startup fetch before the next reload.
        with p.expect_response('**/version.json?check=*') as reply:
            p.reload()
        assert reply.value.ok and reply.value.json()['version']

    def tap(css):
        q=l(css).first
        q.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        q.tap()

    def reset(key, selector='#sh_reset'):
        tap(f'{selector} [data-calc-reset="{key}"]')

    def state():
        return p.evaluate("JSON.parse(localStorage.lmf_aisho_v1)")

    def inputs():
        x=state()
        return {k:float(x[k]) for k in BONUS}

    def check(stage):
        assert not errors, (width, stage, errors)
        bad=p.evaluate("""()=>{
        const nodes='html,body,.zeroBar,.zeroPanel,.zeroDetails,.zeroFields,.zeroCorrection,.resetSlots,.resetRow,.resetOptions,#resetUndo,#resetUndo button,#sh_reset,.shb,.shf,.steps,.calcHeading,[data-calc-reset],.resetOpen,.aqCommon,.aqStars,.affQuick,#hd';
        return [...document.querySelectorAll(nodes)].filter(el=>el.getClientRects().length&&(el.scrollWidth>el.clientWidth+2||el.matches('[data-calc-reset],.resetOpen,#resetUndo button')&&el.getBoundingClientRect().height<43.5)).map(el=>[el.id||el.className,el.scrollWidth,el.clientWidth,el.getBoundingClientRect().height]);
        }""")
        assert not bad, (width,stage,bad)
        if out:
            p.screenshot(path=out/f'{width}-{stage}.png', animations='disabled')

    def restore(values):
        tap('[data-reset-undo]')
        assert inputs()==values, (width,'undo',inputs(),values)

    def open_menu():
        tap('.resetOpen')
        expect(l('#sh_reset')).to_be_visible()

    p.goto(URL+'#plan')
    tap('#lc [data-c="ドラゴン"]')
    tap('[data-opt]')
    tap('[data-combo-pick="0"]')
    p.evaluate("""v=>{
       const s=JSON.parse(localStorage.lmf_aisho_v1);
       Object.assign(s,v,{unit:{a:'a1',b:''},own:['ドラゴン','スエゾー'],ov:{'ドラゴン>ガリ':31},sub:{g1:'ハム'},srt:'kid'});
       localStorage.lmf_aisho_v1=JSON.stringify(s);
       localStorage.lmf_hiden_v1=JSON.stringify([{id:'a1',n:'テスト',sp:['','',''],m:[0,1,2].map(()=>({n:'テスト',nb:2,bm:[],ld:[],t:[]}))}])
    }""", VALUES)
    reload_app()
    before=state()
    library=p.evaluate('localStorage.lmf_hiden_v1')
    assert inputs()==VALUES
    check('result')
    open_menu()
    check('menu')
    for key in ('a3','b2','an1','bn2','x1','x2','xt'):
        reset(key)
        assert inputs()=={**VALUES,key:0}, (key,inputs())
        restore(VALUES)
    reset('g1')
    assert not state()['lk'].get('g1') and not state()['lk'].get('g2')
    assert state()['lk'].get('p1') and inputs()==VALUES
    check('one-slot')
    restore(VALUES)
    assert state()['lk']==before['lk']
    reset('c')
    assert state()['c']==state()['lastC']=='' and state()['lk']==before['lk']
    restore(VALUES)
    assert state()['c']==before['c']
    reset('slots')
    assert not state()['lk'] and state()['c']==before['c'] and inputs()==VALUES
    restore(VALUES)
    reset('sub')
    assert state()['sub']=={} and inputs()==VALUES
    restore(VALUES)
    assert state()['sub']==before['sub']
    reset('all')
    a=state()
    assert not a['lk'] and not a['c'] and not a['lastC'] and a['step']==1 and a['unit']=={'a':'','b':''}
    assert not any(inputs().values()) and a['ov']==before['ov'] and a['own']==before['own']
    assert p.evaluate('localStorage.lmf_hiden_v1')==library
    check('cleared')
    restore(VALUES)
    after=state()
    assert all(after[k]==before[k] for k in SLOTS+['lk','c','unit','sub','srt','step','ov','own']), (width,after)
    tap('#res .zeroDetails summary')
    reset('a2','#res')
    assert l('#res .zeroDetails[open]').count()==1 and inputs()=={**VALUES,'a2':0}
    reset('an1','#res')
    assert l('#res .zeroDetails[open]').count()==1 and inputs()=={**VALUES,'a2':0,'an1':0}
    restore({**VALUES,'a2':0})
    tap('#res .aqAll summary')
    l('#res [data-affnum=a2]').select_option('2')
    tap('#res .zeroDetails summary')
    assert inputs()==VALUES
    # Changes from the result panel update the hidden form, both subtotals and storage.
    reset('common','#res')
    assert inputs()=={**VALUES,'a3':0,'a2':0,'b3':0,'b2':0}
    check('without-common')
    restore(VALUES)
    reset('noble','#res')
    assert not float(state()['an']) and not float(state()['bn'])
    assert inputs()=={**VALUES,**{k:0 for k in BONUS if 'n' in k}}
    restore(VALUES)
    reset('bonus','#res')
    assert not any(inputs().values()) and state()['lk']==before['lk']
    restore(VALUES)
    # A new edit invalidates the reset undo before it can overwrite fresh input.
    reset('bonus','#res')
    l('#res [data-affnum=a3]').select_option('3')
    assert l('[data-reset-undo]').count()==0
    tap('#nav [data-tab=rev]')
    tap('#ph [data-pickset]')
    tap('#ph [data-copy-plan]')
    check('reverse')
    tap('.bonusDoor')
    tap('#hsA')
    expect(l('#exReset .zeroNote')).to_be_visible()
    for title, count in [('ウィナーズ杯',3),('グレイテスト4',2)]:
        for i in range(count):
            tap(f'#hdg [data-hd="{title}"][data-i="{i}"]')
    assert inputs()['a3']==inputs()['a2']==1, (width,state()['hd'])
    check('tournaments')
    tap('#exReset summary')
    reset('a3','#exReset')
    assert inputs()['a3']==0 and inputs()['a2']==1 and len(state()['hd']['a'])==1
    assert state()['countMode']['a']=='auto'
    tap('[data-reset-undo]')
    assert inputs()['a3']==inputs()['a2']==1
    reset('common','#exReset')
    assert state()['hd']=={'a':{},'b':{}} and state()['countMode']=={'a':'input','b':'input'}
    assert not any(inputs().values())
    tap('#hsA')
    tap('#directa')
    assert inputs()['a3']==0
    tap('#sh_ex .shx')
    # A single selected slot can be cleared on a short screen without touching the child.
    open_menu()
    reset('p1')
    assert not state()['lk'].get('p1') and state()['lastC']==before['c']
    tap('[data-reset-undo]')
    tap('#sh_reset .shx')
    tap('#actb [data-step="2"]')
    tap('#pick [data-aff-mode]')
    tap('#rvkw [data-rvc]')
    tap('[data-ac-next]')
    tap('#rvkw [data-rvc]:nth-child(2)')
    tap('#affCompareBody [data-ac-adjust]')
    tap('#affCompareBody .aqAll summary')
    for name,number in [('a3',3),('bn1',2),('an0',4)]:
        l(f'#affCompareBody [data-affnum={name}]').select_option(str(number))
    orig=l('.acPreview .acNumbers span:last-child b').all_text_contents()
    check('comparison')
    tap('#affCompareBody .zeroDetails summary')
    reset('an0','#affCompareBody')
    assert l('#affCompareBody .zeroDetails[open]').count()==1 and not inputs()['an0']
    tap('[data-reset-undo]')
    tap('#affCompareBody .zeroDetails summary')
    assert orig==l('.acPreview .acNumbers span:last-child b').all_text_contents()
    reset('bonus','#affCompareBody')
    assert not any(inputs().values()) and l('.acPreview').count()==2
    assert orig!=l('.acPreview .acNumbers span:last-child b').all_text_contents()
    check('comparison-zero')
    tap('[data-reset-undo]')
    assert orig==l('.acPreview .acNumbers span:last-child b').all_text_contents()
    tap('#acDone')
    assert l('.acTotal').count()==2
    tap('#sh_affCompare .shx')
    open_menu()
    reset('all')
    assert state()['rev'] and state()['step']==1 and not state()['lastC']
    reload_app()
    assert not any(inputs().values()) and not state()['lk']
    assert p.evaluate('localStorage.lmf_hiden_v1')==library
    open_menu()
    expect(l('#sh_reset [data-calc-reset=all]')).to_be_disabled()
    p.evaluate("""()=>{
       const s=JSON.parse(localStorage.lmf_aisho_v1);
       Object.assign(s,{gm2:'same',mk1:'◎',gmin:'11',ex:['モッチー'],exs:'g',ownOn:true});
       localStorage.lmf_aisho_v1=JSON.stringify(s)
    }""")
    reload_app()
    open_menu()
    reset('filters')
    f=state()
    assert f['gm2']=='auto' and not f['mk1'] and f['gmin']=='0' and f['ex']==[] and not f['ownOn']
    assert f['own']==before['own'] and l('#gm2').input_value()=='auto'
    tap('[data-reset-undo]')
    assert state()['gm2']=='same' and l('#gm2').input_value()=='same' and l('#ownOn').is_checked()
    reset('all')
    l('#pick [data-aff-find]').fill('も')
    assert l('[data-reset-undo]').count()==0
    if width==390:
        # Inventory may fix both grandparents independently while linking remains on.
        p.evaluate("""()=>{
            const s=JSON.parse(localStorage.lmf_aisho_v1);
            Object.assign(s,{g1:'ガリ',g2:'ハム',lk:{g1:true,g2:true},diff2:false,gm2:'auto'});
            localStorage.lmf_aisho_v1=JSON.stringify(s)
        }""")
        reload_app()
        open_menu()
        reset('g1')
        assert not state()['lk']
        expect(l('#sh_reset [data-calc-reset=g1]')).to_be_disabled()
        expect(l('#sh_reset [data-calc-reset=g2]')).to_be_disabled()
        tap('[data-reset-undo]')
        assert state()['g1']=='ガリ' and state()['g2']=='ハム'
    assert not errors,errors
    print('PASS',width,'result, reverse, comparison, manual, automatic, undo, inventory, reload',flush=True)
    p.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--width',type=int,choices=SIZES)
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args=parser.parse_args()
    if args.out:args.out.mkdir(parents=True,exist_ok=True)
    source_data((args.root/'index.html').read_text())
    with sync_playwright() as pw:
        browser=(pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine=='webkit'
                 else pw.chromium.launch(executable_path=shutil.which('chromium')))
        for width in [args.width] if args.width else SIZES:
            run(browser,args.root.resolve(),width,args.out)
        browser.close()
