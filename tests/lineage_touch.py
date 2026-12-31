"""Verify the four-column view and a fixed-family result via real DOM actions.
Optionally compare against the previous release and export the actual screens.
"""
from pathlib import Path
import argparse
import shutil
from playwright.sync_api import sync_playwright, expect
from compatibility import ROOT, URL, local_page, source_data
from lineage_rank import CHILD, Scores, four, pick_face

def exercise(browser, root, width, height, baseline=False, out=None):
    page, errors = local_page(browser,root,width,height,scale=2)
    page.set_default_timeout(3400)
    page.goto(URL+'#home')
    data = source_data((root/'index.html').read_text())
    scores = Scores(data, {})
    total, pairs = scores.pairs('ドラゴン', **four('ガリ'))
    path = []
    loc = page.locator
    def tap(css, option=None):
        el=loc(css).first
        if option is None:
            el.tap()
        else:
            pick_face(page, css, option)
            path.append((css, None))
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
          for (const e of document.querySelectorAll('#kinRank button,.kinName,.kinPoints,.kinTitle strong,#kinChildFace,.kinKid,#kinGrid,.kinLane,.kinFoot,.kinTools,#kinSum,.kinAlternates .kinFace span,#kinHint')) {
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
        tap(f'#l1 [data-n={pairs[0][0]}]')
        tap('#plan [data-act=g1]')
        tap('#lg [data-g=ガリ]')
        tap('#plan [data-act=p2]')
        tap(f'#l2 [data-n={pairs[0][1]}]')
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
    expect(loc('#res .agNowBadge strong')).to_have_text(f'{total:g}')
    s=page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    assert (s['p1'],s['p2']) in pairs and [s[k] for k in ['c','g1','g2','g3','g4']]==['ドラゴン']+['ガリ']*4
    print(width,'prior' if baseline else 'new',len(path),'actions, fixed family score',total)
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
    expect(loc('#kinBreakdown')).to_contain_text('親①の2位以下')
    frame('breakdown')
    tap('[data-kin-explain]')
    tap('#kinMore [data-sheet=ex]')
    base = scores.pairs('ドラゴン', g1='ガリ', g2='ガリ', g3='ジョーカー', g4='ジョーカー')[0]
    expect(loc('#exRunning b')).to_have_text(f'{base:g} → {base:g}')
    tap('#sh_ex [data-st=a2][data-d="1"]')
    expect(loc('#exRunning b')).to_have_text(f'{base:g} → {base + data.rules.two:g}')
    frame('bonus')
    tap('#sh_ex [data-st=a2][data-d="-1"]')
    tap('#sh_ex .shx')
    tap('[data-kin-detail]')
    fit('custom')
    expect(loc('#kinSum strong')).to_have_text(f'{base:g}')
    page.reload()
    expect(loc('#kinSum strong')).to_have_text(f'{base:g}')
    tap('[data-kin-apply]')
    frame('result')
    expect(loc('#res .agNowBadge strong')).to_have_text(f'{base:g}')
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

    pair_example(browser, root, width, height, out)


def pair_example(browser, root, width, height, out):
    """Second place for one parent can beat first place with both parents (#9)."""
    page, errors = local_page(browser, root, width, height, scale=2)
    page.goto(URL+'#ref')
    loc = page.locator
    data = source_data((root/'index.html').read_text())
    child, grand, rows = Scores(data, {}).second_wins()
    best = f'{rows[1][2]:g}'
    pick_face(page, CHILD, child)
    loc(f'[data-kin-slot=g1][data-kin-name={grand}]').tap()
    expect(loc('[data-kin-link]')).to_have_attribute('aria-pressed', 'true')
    expect(loc('[data-kin-sync]')).to_have_attribute('aria-pressed', 'true')
    parents = loc('[data-kin-slot=p1]')
    one, two = parents.nth(0), parents.nth(1)
    expect(one).to_have_attribute('data-kin-name', rows[0][1])
    expect(two).to_have_attribute('data-kin-name', rows[1][1])
    points = []
    for i, (selected, (_, _, score, partners)) in enumerate(zip((one, two), rows), 1):
        partner, total, mark = partners[0][1], f'{score:g}', data.rules.mark('j2', score)
        if i == 1:
            # Automatic choice maximizes the combined score, even if parent 1 is second.
            expect(two).to_have_attribute('aria-pressed','true')
            expect(loc('#kinSum strong')).to_have_text(best)
        selected.tap()
        expect(loc('[data-mini=p1]')).to_have_attribute('data-fixed','true')
        expect(selected).to_have_attribute('aria-pressed', 'true')
        other = loc('[data-kin-slot=p2]').first
        expect(other).to_have_attribute('data-kin-name', partner)
        expect(other).to_have_attribute('aria-pressed', 'true')
        expect(other).to_have_attribute('data-kin-value', total)
        assert other.get_attribute('aria-label').endswith('点 ' + mark)
        expect(loc('#kinSum strong')).to_have_text(total)
        points.append(float(selected.get_attribute('data-kin-value')))
        assert page.evaluate("""()=>{
            const nav = document.querySelector('#nav').getBoundingClientRect();
            return document.documentElement.scrollWidth <= innerWidth
                && document.documentElement.scrollHeight <= innerHeight+1
                && document.querySelector('[data-kin-apply]').getBoundingClientRect().bottom < nav.top
        }""")
        if out:
            page.screenshot(path=out/f'{width}-pair-{i}.png', animations='disabled')
    assert points == [row[0] for row in rows], points
    loc('[data-kin-apply]').tap()
    expect(loc('#res .agNowBadge strong')).to_have_text(best)
    state = page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    assert [state[k] for k in ('c','p1','p2','g1','g2','g3','g4')] == [
        child, *rows[1][3][0], *([grand]*4)
    ]
    assert not errors, errors
    print(width, 'PASS #9 parent 1 scores', points, 'pair totals', [data.rules.mark('j2', row[2]) + f'{row[2]:g}' for row in rows], 'applied')
    page.close()


def short_viewports(browser, root, out=None):
    """Model a changing address bar and safe-area insets, without shrinking tap targets."""
    page, errors = local_page(browser, root, 320, 436, scale=1)
    page.goto(URL+'#ref')
    loc = page.locator
    pick_face(page, CHILD, 'ユグドラシル')
    loc('[data-kin-slot=g1][data-kin-name=ガリ]').tap()
    loc('[data-kin-slot=p1][data-kin-name=デュラハン]').tap()
    scores = Scores(source_data((root/'index.html').read_text()), {})
    total = f"{scores.pairs('ユグドラシル', p1='デュラハン', **four('ガリ'))[0]:g}"
    expect(loc('#kinSum strong')).to_have_text(total)
    views = [(320,436,0,0), (320,456,0,0), (320,480,0,0), (320,505,0,0),
             (320,568,20,0), (360,512,0,0), (375,548,0,0), (375,553,20,0),
             (375,615,44,34), (390,644,0,34), (390,690,47,34), (390,844,47,34),
             (402,874,62,34), (430,737,59,34), (430,932,59,34)]
    for w,h,top,bottom in views:
        page.set_viewport_size({'width':w, 'height':h})
        page.evaluate("""([t,b])=>{
            const style=document.documentElement.style;
            style.setProperty('--sat', t+'px');
            style.setProperty('--sab', b+'px');
            return new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)));
        }""", [top,bottom])
        issues = page.evaluate("""()=>{
            const root=document.documentElement, bad=[];
            const nav=document.querySelector('#nav').getBoundingClientRect();
            if(root.scrollWidth>innerWidth || root.scrollHeight>innerHeight+1 || scrollY) bad.push('overflow');
            const lists=[...document.querySelectorAll('.kinRows')];
            if(lists.length!==4) bad.push('columns');
            for(const list of lists){
                const row=list.firstElementChild.getBoundingClientRect();
                if(row.height<44 || row.width<44 || list.clientHeight<2*row.height) bad.push(list.id);
            }
            for(const el of document.querySelectorAll('.kinTitle,#kinSum,[data-kin-apply]')){
                const r=el.getBoundingClientRect();
                const hit=document.elementFromPoint(r.left+r.width/2, r.top+r.height/2);
                if(r.bottom>=nav.top || r.left<0 || r.right>innerWidth || !el.contains(hit))
                    bad.push(el.className||el.id);
            }
            return bad;
        }""")
        assert not issues, (w,h,issues)
        if out and w==320 and h==456:
            page.screenshot(path=out/'320-short.png', animations='disabled')
    page.set_viewport_size({'width':320, 'height':436})
    page.evaluate("['--sat','--sab'].forEach(p=>document.documentElement.style.removeProperty(p))")
    loc('[data-kin-apply]').tap()
    expect(loc('#res .agNowBadge strong')).to_have_text(total)
    assert not errors, errors
    print('PASS',len(views),'viewport and inset combinations, four columns, two rows, total, apply')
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
        short_viewports(b,args.root.resolve(),args.out)
        b.close()
