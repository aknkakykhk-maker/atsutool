"""Make round trips from the quick table without sharing unrelated calculations."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright, expect
from compatibility import ROOT, URL, local_page, source_data
from lineage_rank import Scores, FAMILY, MIXED, corrections, AUTO, pick_face


def check(browser, url, out):
    engine = browser.browser_type.name
    if url:
        page = browser.new_page(viewport=dict(width=390, height=844), has_touch=True, is_mobile=True,
                                locale='ja-JP', reduced_motion='reduce', device_scale_factor=2)
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
    else:
        page, errors = local_page(browser, ROOT, 390, 844, scale=2)
    data = source_data((ROOT/'index.html').read_text())
    loc = page.locator
    def tap(css):
        loc(css).tap()
    def read():
        return page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    def shot(name):
        if out:
            page.screenshot(path=out/f'{engine}-{name}.png', animations='disabled')
    def visit(reload=False):
        with page.expect_response('**/version.json?check=*',timeout=20000) as resp:
            if reload:
                page.reload()
            else:
                page.goto((url or URL)+'#home')
        assert resp.value.ok and resp.value.json()['version']
    def change(item,key):
        tap(f'#res [data-part={item}]')
        tap(f'#bonusDialog [data-id={key}][data-be-step="1"]')
        tap('#bonusDialog [data-be-ok]')
        expect(loc('[data-kin-back]')).to_be_visible()
    def choose(k,name):
        tap(f'[data-kin-slot={k}][data-kin-name={name}]')
    def step(k):
        tap(f'#sh_ex [data-st={k}][data-d="1"]')
    def check_values(expected):
        snapshot=read()
        for k,v in expected.items():
            assert float(snapshot[k])==v,(k,snapshot[k],v)
    def family():
        return dict(c=loc('#kinChild').get_attribute('value'),
                    **loc('.kinMiniFace').evaluate_all('es=>Object.fromEntries(es.map(e=>[e.dataset.mini,e.dataset.name]))'))
    def points(css, f, opts):
        actual=float(loc(css).inner_text())
        expected=Scores(data,opts).family(f)[3]
        assert abs(actual-expected)<.051,(actual,expected,f,opts)
    def result(f,opts):
        tap('[data-kin-apply]')
        expect(loc('[data-kin-back]')).to_be_in_viewport()
        assert {k:read()[k] for k in FAMILY}==f
        points('#res .agNowBadge strong',f,opts)
    visit()
    tap('#home [data-easy-rank]')
    pick_face(page,'#kinChild','ドラゴン')
    choose('g1','ガリ')
    choose('p1','ユグドラシル')
    tap('[data-kin-page]')
    choose('g3','ジョーカー')
    choose('g4','ジョーカー')
    tap('#kinConditions')
    opts=dict(a3=1,b2=1,an0=1,bn2=1)
    for k in opts:
        step(k)
    tap('#sh_ex .shx')
    first=family()
    points('#kinSum strong',first,opts)
    result(first,opts)
    for item,k in [('iii','a3'),('ii','b2'),('nb','bn1')]:
        change(item,k)
        opts[k]=opts.get(k,0)+1
    points('#res .agNowBadge strong',first,opts)
    shot('result')
    visit(True)
    expect(loc('[data-kin-back]')).to_be_visible()
    tap('[data-kin-back]')
    expect(loc('#king3')).to_be_visible()
    assert first==family()
    check_values(opts)
    points('#kinSum strong',first,opts)
    expect(loc('#kinConditions small')).to_have_text('Ⅲ2 Ⅱ2 ★3')
    shot('kept')
    # Reopening the same result from the nav should keep the newest details.
    tap('#kinConditions')
    step('bn0')
    opts['bn0']=1
    tap('#sh_ex .shx')
    tap('#nav [data-tab=plan]')
    expect(loc('[data-kin-back]')).to_be_visible()
    points('#res .agNowBadge strong',first,opts)
    change('nb','bn0')
    opts['bn0']+=1
    tap('[data-kin-back]')
    check_values(opts)
    choose('g4','ハム')
    second=family()
    assert second['g4']=='ハム' and second['p1']==first['p1'] and second['g1']==first['g1']
    check_values(opts)
    points('#kinSum strong',second,opts)
    tap('#kinConditions')
    step('an1')
    opts['an1']=1
    tap('#sh_ex .shx')
    result(second,opts)
    change('nb','an0')
    opts['an0']+=1
    tap('#nav [data-tab=ref]')
    check_values(opts)
    points('#kinSum strong',second,opts)
    result(second,opts)
    change('ii','a2')
    opts['a2']=1
    tap('#nav [data-tab=home]')
    tap('#nav [data-tab=rev]')
    assert float(read()['a2'])==0
    tap('#nav [data-tab=ref]')
    check_values(opts)
    points('#kinSum strong',second,opts)
    tap('[data-kin-page]')
    pick_face(page,'#kinChild','ピクシー')
    check_values(opts)
    for w,h in [(320,568),(390,844),(430,932)]:
        page.set_viewport_size(dict(width=w,height=h))
        page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
        assert page.evaluate("""()=>{
          const nav=document.querySelector('#nav').getBoundingClientRect();
          return [...document.querySelectorAll('.kinFoot,.kinFoot button,#kinSum')].every(e=>{
            const r=e.getBoundingClientRect();
            return r.bottom<=nav.top+1&&r.right<=innerWidth&&e.scrollWidth<=e.clientWidth+1
          })
        }"""),w
        shot(str(w))
    tap('[data-ref-reset]')
    check_values(dict.fromkeys(opts,0))
    tap('#toast button')
    check_values(opts)
    print(engine,'PASS edits, reload, return, reselection, second result, navigation, reset/undo',flush=True)

    # Automatic tournament counts, subs, corrections and a separate reverse search.
    prefs=dict(v3=1,kinVersion=1,view='ref',rt='family',calcArea='ref',kin=dict(c='ドラゴン'),
               calcPages=dict(rev=dict(a2='7')),directCounts=dict(a={'3':'2','2':'4'}),**AUTO,**MIXED,**corrections(data))
    page.evaluate('v=>localStorage.lmf_aisho_v1=JSON.stringify(v)',prefs)
    visit(True)
    f=family()
    opts={**AUTO,**MIXED,**corrections(data)}
    result(f,opts)
    change('nb','an2')
    opts['an2']=1
    tap('[data-kin-back]')
    snap=read()
    assert snap['hd']==AUTO['hd'] and snap['countMode']==AUTO['countMode']
    assert snap['directCounts']==prefs['directCounts'] and snap['sub']==MIXED['sub']
    assert snap['calcPages']['rev']['a2']=='7'
    points('#kinSum strong',f,opts)
    result(f,opts)
    change('iii','a3')
    tap('[data-kin-back]')
    snap=read()
    assert snap['countMode']['a']=='input' and int(snap['a3'])==2 and int(snap['a2'])==1
    # An independent plan opened outside this flow must not update the table.
    prefs.update(calcArea='plan',view='plan',step=3,c=f['c'],a2=8,
                 calcPages=dict(ref=dict(a2='4')),lk={k:True for k in FAMILY[1:]},
                 countMode=dict(a='input',b='input'))
    prefs.update(f)
    page.evaluate('v=>localStorage.lmf_aisho_v1=JSON.stringify(v)',prefs)
    visit(True)
    expect(loc('[data-kin-back]')).to_have_count(0)
    tap('#nav [data-tab=ref]')
    check_values({'a2':4})
    assert not errors,errors
    print(engine,'PASS tournament selection, manual counts, per-slot subs, corrections, reverse isolation',flush=True)
    page.close()


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--url')
    ap.add_argument('--out', type=Path)
    args=ap.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for engine in ('chromium','webkit'):
            browser=pw[engine].launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
            check(browser,args.url,args.out)
            browser.close()
