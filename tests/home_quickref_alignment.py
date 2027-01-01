"""The four home affinity cards share the same icon slot and text column."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright
from compatibility import ROOT, URL, local_page

VIEWS = [(320,568),(375,667),(390,844),(430,932),(390,600),(844,390)]
METRICS = """() => {
  const rect=e=>{const b=e.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height}};
  return [...document.querySelectorAll('#home .easyChoices .easyIntent')].map(card => {
    const icon=card.firstElementChild,text=card.querySelector('.hct'),
          title=text.querySelector('b'),desc=text.querySelector('span'),
          arrow=card.querySelector('.easyArrow'),art=icon.querySelector('svg')||icon;
    return {type:card.dataset.tab||('tribeOpen' in card.dataset?'tribe':''),card:rect(card),icon:rect(icon),art:rect(art),
            title:rect(title),desc:rect(desc),text:rect(text),arrow:rect(arrow),
            textOverflow:[title,desc,text].some(e=>e.scrollWidth>e.clientWidth+1)};
  });
}"""


def stable(page):
    page.evaluate("document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))")


def geometry(page,tag,out=None):
    stable(page)
    rows=page.evaluate(METRICS)
    assert [r['type'] for r in rows]==['plan','tribe','rev','ref'], (tag,rows)
    for field, positions in [('icon x',[m['icon']['x'] for m in rows]),('icon width',[m['icon']['w'] for m in rows]),
        ('icon height',[m['icon']['h'] for m in rows]),('title x',[m['title']['x'] for m in rows]),
        ('description x',[m['desc']['x'] for m in rows]),('arrow x',[m['arrow']['x'] for m in rows])]:
        assert max(positions)-min(positions)<=.5, (tag,field,positions)
    for r in rows:
        mid=lambda b:b['y']+b['h']/2
        assert abs(mid(r['icon'])-mid(r['card']))<=.5, (tag,r)
        assert abs(mid(r['text'])-mid(r['card']))<=.5, (tag,r)
        assert abs(mid(r['arrow'])-mid(r['card']))<=.5, (tag,r)
        assert not r['textOverflow'], (tag,r)
        assert r['title']['x']>=r['icon']['x']+r['icon']['w']+5, (tag,r)
        assert r['desc']['x']+r['desc']['w']<=r['arrow']['x'], (tag,r)
    assert rows[-1]['art']==rows[-1]['icon'], (tag,rows[-1])
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),tag
    if out:
        page.screenshot(path=out,animations='disabled')
    return rows


def run(browser,root,width,height,out):
    page,errors=local_page(browser,root,width,height)
    loc=page.locator
    page.goto(URL+'?visit=1#home')
    for scale in (100,125,150):
        page.evaluate("(v)=>{document.documentElement.style.webkitTextSizeAdjust=v+'%';document.documentElement.style.textSizeAdjust=v+'%'}",scale)
        rows=geometry(page,f'{width}x{height} scale{scale}',out if scale==100 else None)
    # The stored child/parent adds a continuation label. The text is allowed
    # to grow vertically, but must not change the common start column.
    page.evaluate("""()=>localStorage.setItem('lmf_aisho_v1',JSON.stringify({c:'ドラゴン',p1:'ライガー',lk:{p1:true}}))""")
    # Let the first page's update check finish before navigating. Otherwise
    # WebKit can report a cancelled response as an access-control error.
    page.wait_for_function("performance.getEntriesByType('resource').some(r=>r.name.includes('/version.json?check='))")
    page.goto(URL+'?visit=2#home')
    expect(loc('#home .easyIntent.k-plan em')).to_be_visible()
    geometry(page,f'{width}x{height} saved')
    loc('#home .easyIntent.k-plan').tap()
    expect(loc('#vplan')).to_be_visible()
    loc('#nav [data-tab=home]').tap()
    loc('#home .easyIntent.k-rev').tap()
    expect(loc('#vplan')).to_be_visible()
    loc('#nav [data-tab=home]').tap()
    loc('#home .easyIntent.k-ref').tap()
    expect(loc('#kinGrid')).to_be_visible()
    assert not errors,errors
    print(f'PASS {width}×{height}: icon {rows[0]["icon"]["w"]}px, title x={rows[0]["title"]["x"]}, 3 text sizes, continued choice, 3 original navigation targets',flush=True)
    page.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--engine',choices=('chromium','webkit'),default='chromium')
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.out:args.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        executable=shutil.which('chromium') if args.engine=='chromium' else pw.webkit.executable_path
        browser=pw[args.engine].launch(executable_path=executable)
        for w,h in VIEWS:
            run(browser,args.root.resolve(),w,h,(args.out/f'{w}x{h}.png') if args.out else None)
        browser.close()
