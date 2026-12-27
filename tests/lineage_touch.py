"""Verify the four-column view and a fixed-family result via real DOM actions.
Optionally compare against the previous release and export the actual screens.
"""
from pathlib import Path
import argparse
import shutil
from playwright.sync_api import sync_playwright, expect
from compatibility import ROOT, URL, local_page

def exercise(browser, root, width, height, baseline=False, out=None):
    page, errors = local_page(browser,root,width,height,scale=2)
    page.set_default_timeout(3400)
    page.goto(URL+'#home')
    path = []
    loc = page.locator
    def tap(css, option=None):
        el=loc(css).first
        if option is None:
            el.tap()
        else:
            el.select_option(option)
        path.append((css, option))
        assert not errors, (css, errors)

    def frame(name, full=False):
        if out:
            page.screenshot(path=out/(f'{width}-'+name+'.png'),animations='disabled',full_page=full)
    def fit(name):
        problems=page.evaluate("""()=> {
          const rect=e=>e.getBoundingClientRect(), overflow=[];
          const nav=rect(document.querySelector('#nav')).top;
          if(document.documentElement.scrollWidth>innerWidth)overflow.push('horizontal');
          if(document.documentElement.scrollHeight>innerHeight+1)overflow.push('vertical');
          for (const e of document.querySelectorAll('#kinRank button,.kinName,.kinPoints,.kinTitle strong,#kinChildFace,.kinKid,#kinGrid,.kinLane,.kinFoot,.kinTools,#kinSum,.kinAlternates label,#kinHint')) {
            const b=rect(e);
            if(!b.width)continue;
            if(e.scrollWidth>e.clientWidth+1)overflow.push([e.className,e.textContent.trim().slice(0,24),e.scrollWidth,e.clientWidth]);
            if(e.matches('button')&&(b.width<44||b.height<44))overflow.push(['small',e.outerHTML.slice(0,40)]);
          }
          for(const e of document.querySelectorAll('.kinTitle,[data-kin-apply]')){
            const r=rect(e);
            if(r.bottom>=nav || r.right>innerWidth || r.left<0 || !e.contains(document.elementFromPoint(r.left+r.width/2,r.top+r.height/2)))overflow.push(['covered',e.className]);
          }
          if(document.querySelector('#kinChildFace').getBoundingClientRect().right>document.querySelector('.kinKid').getBoundingClientRect().right-8)overflow.push('child width');
          return overflow;
        }""")
        frame(name)
        assert not problems,(width,name,problems)
    if baseline:
        tap('#nav [data-tab=ref]')
        frame('before')
        tap('#nav [data-tab=home]')
        path.clear()
        tap('#home [data-tab=plan]')
        tap('#lc [data-c=ドラゴン]')
        tap('#l1 [data-n=ユグドラシル]')
        tap('#plan [data-act=g1]')
        tap('#lg [data-g=ガリ]')
        tap('#plan [data-act=p2]')
        tap('#l2 [data-n=キジン]')
        tap('#plan [data-act=g3]')
        tap('#lg2 [data-g=ガリ]')
        tap('[data-step="3"]')
    else:
        tap('#home [data-easy-rank]')
        fit('initial')
        tap('[data-kin-child]','ドラゴン')
        fit('dragon')
        tap('[data-kin-slot=g1][data-kin-name=ガリ]')
        fit('gari')
        tap('[data-kin-apply]')
    expect(loc('#res .agNowBadge strong')).to_have_text('482.5')
    s=page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    assert [s[k] for k in ['c','p1','p2','g1','g2','g3','g4']]==['ドラゴン','ユグドラシル','キジン']+['ガリ']*4
    print(width,'prior' if baseline else 'new',len(path),'actions, fixed family score 482.5')
    if baseline:
        page.close()
        return
    tap('#affResultUndo button')
    tap('[data-kin-detail]')
    tap('[data-kin-sync]')
    for k in ['g3','g4']:
        tap('[data-kin-alt='+k+']','ジョーカー')
    fit('detail')
    tap('[data-kin-explain]')
    frame('breakdown')
    tap('[data-kin-explain]')
    tap('#kinMore [data-sheet=ex]')
    expect(loc('#exRunning b')).to_have_text('492.5 → 492.5')
    tap('#sh_ex [data-st=a2][data-d="1"]')
    expect(loc('#exRunning b')).to_have_text('492.5 → 497.5')
    frame('bonus')
    tap('#sh_ex [data-st=a2][data-d="-1"]')
    tap('#sh_ex .shx')
    tap('[data-kin-detail]')
    fit('custom')
    expect(loc('#kinSum strong')).to_have_text('492.5')
    page.reload()
    expect(loc('#kinSum strong')).to_have_text('492.5')
    tap('[data-kin-apply]')
    frame('result')
    expect(loc('#res .agNowBadge strong')).to_have_text('492.5')
    tap('#affResultUndo button')
    tap('[data-kin-child]','ケンタウロス')
    fit('long')
    tap('[data-kin-detail]')
    fit('long-more')
    tap('[data-kin-reset]')
    expect(loc('[data-kin-link]')).to_have_attribute('aria-pressed','true')
    expect(loc('[data-kin-sync]')).to_have_attribute('aria-pressed','true')
    tap('[data-kin-slot=g2][aria-pressed=false]')
    expect(loc('[data-kin-link]')).to_have_attribute('aria-pressed','false')
    tap('[data-kin-slot=g1][data-kin-name=ザン]')
    tap('[data-kin-slot=p1][data-kin-name=アローヘッド]')
    tap('[data-kin-slot=p2][data-kin-name=ユグドラシル]')
    fit('end')
    print(width,'PASS independent selections, alternate pair, bonuses, reload and reset')
    page.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--engine', choices=['chromium','webkit'],default='chromium')
    args=parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        b=(pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine=='webkit'
           else pw.chromium.launch(executable_path=shutil.which('chromium')))
        for width,height in [(320,568),(390,844),(430,932)]:
            if args.baseline:
                exercise(b,args.baseline.resolve(),width,height,True,args.out)
            exercise(b,args.root.resolve(),width,height,False,args.out)
        b.close()
