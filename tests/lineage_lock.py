"""Pin arbitrary family slots and check the result independently of the app optimizer."""
import argparse
from itertools import product
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright
from compatibility import ROOT, URL, local_page, source_data
from lineage_rank import Scores, FAMILY, pick_face, MIXED, BONUS


def check(browser, url, out):
    engine=browser.browser_type.name
    if url:
        p=browser.new_page(viewport=dict(width=390,height=844),is_mobile=True,
                           has_touch=True,locale='ja-JP',reduced_motion='reduce')
        errors=[]
        p.on('pageerror',lambda e: errors.append(str(e)))
    else:
        p,errors=local_page(browser,ROOT,390,844,scale=2)
    data=source_data((ROOT/'index.html').read_text())
    score=Scores(data,{})
    loc=p.locator
    tap=lambda s: loc(s).first.tap()
    state=lambda: p.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    def visit(reload=False,query=''):
        with p.expect_response('**/version.json?check=*',timeout=20000) as req:
            if reload:
                p.reload()
            else:
                p.goto((url or URL)+query+'#home')
        assert req.value.ok and req.value.json()['version']
    def select(k,name):
        tap(f'[data-kin-slot={k}][data-kin-name={name}]')
    def best(pins):
        # The other side follows the pinned grandparents until it is given its own.
        grand={k:pins.get(k) or pins['g'+str(int(k[1])-2)] for k in ('g1','g2','g3','g4')}
        total,pairs=score.pairs(loc('#kinChild').get_attribute('value'),p1=pins.get('p1'),p2=pins.get('p2'),**grand)
        assert len(pairs)==1,(pins,pairs)
        return total,pairs[0][1]
    def expect_family(pins,points=None):
        rows=loc('.kinMiniFace').evaluate_all('es=>es.map(e=>[e.dataset.mini,e.dataset.name,e.dataset.fixed])')
        expect(loc('#kinMini')).to_be_visible()
        assert len(rows)==6
        family=dict(c=loc('#kinChild').get_attribute('value'),**{k:n for k,n,_ in rows})
        assert {k:n for k,n,locked in rows if locked=='true'}==pins,(rows,pins)
        for k in loc('.kinRows').evaluate_all("es=>es.map(e=>e.id.slice(3))"):
            assert loc(f'#kin{k} [aria-pressed=true]').get_attribute('data-kin-name')==family[k]
            assert loc(f'.kin{k} .kinFixed').count()==int(k in pins)
        result=float(loc('#kinSum strong').inner_text())
        assert result==score.family(family)[3],(family,result,score.family(family))
        if points is not None:
            assert result==points,(family,points,result)
        return family
    def capture(name):
        if out:
            p.screenshot(path=out/f'{engine}-{name}.png')
    visit()
    tap('#home [data-easy-rank]')
    tap('#kinDisplay')
    expect(loc('#kinLock')).to_have_count(0)
    expect_family({})
    capture('start')
    # No switch: an automatically chosen value can be pinned and released.
    auto=expect_family({})
    for slot in ['p2','p1','g1']:
        select(slot,auto[slot])
        expect_family({slot:auto[slot]})
        select(slot,auto[slot])
        assert expect_family({})==auto
    select('g1','ザン')
    select('g2','キュービ')
    select('p1','ヘンガー')
    pins=dict(g1='ザン',g2='キュービ',p1='ヘンガー')
    first,partner=best(pins)
    assert expect_family(pins,first)['p2']==partner
    capture('before')
    select('g2','ジョーカー')
    pins['g2']='ジョーカー'
    second,other=best(pins)
    assert second!=first and other!=partner
    assert expect_family(pins,second)['p2']==other
    for k in ('g2','g4','p2'):
        expect(loc(f'[data-mini={k}]')).to_have_attribute('data-changed','true')
    expect(loc('[data-mini=p1]')).to_have_attribute('data-changed','false')
    expect(loc('[data-mini=g2]')).to_have_attribute('data-picked','true')
    capture('after')
    select('p2',partner)
    pins['p2']=partner
    kept=best(pins)[0]
    assert kept<second
    expect_family(pins,kept)
    select('g2','キュービ')
    pins['g2']='キュービ'
    expect_family(pins,first)
    select('g2','ジョーカー')
    pins['g2']='ジョーカー'
    expect_family(pins,kept)
    capture('both')
    select('p2',partner)
    del pins['p2']
    expect_family(pins,second)
    # Pin even the automatic selection, then switch the two grandparent lanes.
    select('p2',other)
    pins['p2']=other
    tap('[data-kin-page]')
    select('g4','ニャー')
    pins['g4']='ニャー'
    expect_family(pins)
    select('g3','ゲル')
    pins['g3']='ゲル'
    expect_family(pins)
    tap('#kinDisplay')
    pick_face(p,'#kinChild','ケンタウロス')
    family=expect_family(pins)
    capture('six')
    visit(True)
    expect(loc('#kinMini')).to_be_visible()
    assert expect_family(pins)==family
    for width,height in [(320,568),(398,640),(390,844),(430,932)]:
        p.set_viewport_size(dict(width=width,height=height))
        p.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
        capture(str(width))
        assert p.evaluate("""()=>{
            const box=e=>e.getBoundingClientRect(), nav=box(document.querySelector('#nav'));
            const nodes=document.querySelectorAll('#kinMini,#kinMini>div,.kinMiniFace,#kinPins,.kinTitle,.kinTools button,.kinFoot button');
            return document.documentElement.scrollWidth<=innerWidth && [...nodes].every(e=>{
               const r=box(e);
               return !r.width||(r.right<=innerWidth&&r.bottom<=nav.top&&e.scrollWidth<=e.clientWidth+1)
            })
        }"""),(engine,width)
    tap('[data-kin-apply]')
    assert all(state()[k]==family[k] for k in FAMILY)
    tap('#affResultUndo button')
    expect_family(pins)
    tap('[data-ref-reset]')
    expect(loc('#kinLock')).to_have_count(0)
    expect_family({})
    tap('#toast button')
    expect_family(pins)
    # Replacing a pinned value keeps the five other locks, a repeat releases just one.
    for k in ('p2','g4','g3','p1','g2','g1'):
        if not loc(f'#kin{k}').count():
            tap('[data-kin-page]')
        select(k,'ライガー')
        pins[k]='ライガー'
        expect_family(pins)
        select(k,'ライガー')
        del pins[k]
        expect_family(pins)
    assert state()['kin']['p1']==state()['kin']['p2']==''
    print('PASS',engine,f'{first:g} → {second:g} / {kept:g}, six pins, reload, apply/undo, reset, replace and release in all six slots',flush=True)

    # With filters and bonuses, enumerate every allowed family on a small roster.
    names=['ピクシー','ヘンガー','ニャー','ザン','グジラ']
    options=dict(**MIXED,**BONUS,ownOn=True,own=names,ownScope='all')
    score=Scores(data,options)
    prefs=dict(v3=1,gsame1=1,kin=dict(c='ピクシー',lock=False,link=False,sync=False),**options)
    p.evaluate('v=>{localStorage.clear();localStorage.lmf_aisho_v1=JSON.stringify(v)}',prefs)
    visit(query=('&' if '?' in (url or URL) else '?')+'roster=5')
    tap('#home [data-easy-rank]')
    slots=FAMILY[1:]
    scenarios=[(dict(zip(slots,seq)),score.family(dict(zip(FAMILY,['ピクシー',*seq])))[3])
               for seq in product(names,repeat=6)]
    pins={}
    def verify_best():
        high=max(value for values,value in scenarios if all(values[k]==n for k,n in pins.items()))
        expect_family(pins,high)
    verify_best()
    for k,n in [('p2','ザン'),('g2','グジラ'),('p1','ヘンガー'),('g1','ニャー'),('g2','グジラ')]:
        select(k,n)
        if pins.get(k)==n:
            del pins[k]
        else:
            pins[k]=n
        verify_best()
    assert not errors,errors
    print('PASS',engine,'best among',len(scenarios),'families, reversed order, mixed sub and bonuses',flush=True)
    p.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        for engine in ('chromium','webkit'):
            browser=pw[engine].launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
            check(browser,args.url,args.out)
            browser.close()
