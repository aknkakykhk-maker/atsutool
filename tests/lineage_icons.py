"""Check icon density, per-lane scroll, scores and restored display settings."""
import argparse
import shutil
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from compatibility import ROOT, URL, local_page, source_data
from lineage_density import VIEWS
from lineage_rank import Scores, four, pick_face


def check(browser, url, out):
    engine = browser.browser_type.name
    if url:
        page = browser.new_page(viewport={'width':398,'height':640}, is_mobile=True,
                                has_touch=True, locale='ja-JP', reduced_motion='reduce')
        errors = []
        page.on('pageerror',lambda e: errors.append(str(e)))
    else:
        page,errors = local_page(browser,ROOT,398,640,scale=2)
    page.goto((url or URL)+'#home')
    loc = page.locator
    loc('#home [data-easy-rank]').tap()
    switch = loc('#kinDisplay')
    expect(switch).to_have_attribute('aria-pressed','false')
    pick_face(page,'#kinChild','カワズモー')
    loc('[data-kin-slot=g1][data-kin-name=ガリ]').tap()
    loc('[data-kin-slot=p1][data-kin-name=ゴーレム]').tap()
    scores = Scores(source_data((ROOT/'index.html').read_text()), {})
    total = f"{scores.pairs('カワズモー', p1='ゴーレム', **four('ガリ'))[0]:g}"
    expect(loc('#kinSum strong')).to_have_text(total)

    def settle():
        page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')

    def ranks():
        return loc('.kinRow').evaluate_all("""items=>items.map(row=>[
          row.dataset.kinSlot,row.dataset.kinName,row.dataset.kinValue,
          row.getAttribute('aria-pressed'),row.getAttribute('aria-label')])""")

    def counts(icons):
        settle()
        return page.evaluate("""icons=>{
          const lists=[...document.querySelectorAll('.kinRows')];
          const box=e=>e.getBoundingClientRect();
          if(box(document.querySelector('.kinFoot')).bottom>box(document.querySelector('#nav')).top+1)
              throw Error('footer hidden');
          for(const b of document.querySelectorAll('.kinTools button,.kinTitle,#kinChildFace')){
            if(box(b).width && b.scrollWidth>b.clientWidth+1)throw Error(b.outerHTML.slice(0,100));
          }
          return lists.map(list=>{
            let full=0;
            const rect=box(list), images=new Set();
            for(const row of list.children){
              const r=box(row), img=row.querySelector('.rankIcon'), score=box(row.querySelector('.kinPoints b'));
              if(r.top>=rect.top-1&&r.bottom<=rect.bottom+1)full++;
              if(row.scrollWidth>row.clientWidth+1||r.height<(icons?30:44))
                  throw Error(row.outerHTML.slice(0,130));
              if(icons){
                const pic=box(img);
                images.add(getComputedStyle(img).backgroundImage);
                if(!pic.width||pic.right>score.left+1||pic.top<r.top||pic.bottom>r.bottom||
                   !row.getAttribute('aria-label').includes(row.dataset.kinName))
                    throw Error('bad icon '+row.dataset.kinName);
              }else if(box(img).width||!box(row.querySelector('.kinName')).width)throw Error('name');
            }
            if(icons&&images.size!==34)throw Error('missing faces');
            return full
          })
        }""",icons)

    original=ranks()
    assert len(original)==136
    for w,h,t,b,_ in [(398,640,0,0,8),*VIEWS]:
        page.set_viewport_size(dict(width=w,height=h))
        page.evaluate("""([t,b])=>{
            document.documentElement.style.setProperty('--sat', t+'px');
            document.documentElement.style.setProperty('--sab', b+'px')
        }""",[t,b])
        before=counts(False)
        if out and w==398:
            page.screenshot(path=out/f'{engine}-names.png')
        switch.tap()
        after=counts(True)
        if out and w==398:
            page.screenshot(path=out/f'{engine}-icons.png')
        assert min(after)>max(before) and len(set(after))==1,(engine,w,t,before,after)
        assert ranks()==original
        expect(loc('#kinSum strong')).to_have_text(total)
        print(engine,w,h,t,before[0],after[0],flush=True)
        switch.tap()
    switch.tap()
    loc('[data-kin-page]').tap()
    loc('[data-kin-slot=g3][data-kin-name=ガリ] .rankIcon').tap()
    expect(loc('[data-mini=g3]')).to_have_attribute('data-fixed','true')
    loc('[data-kin-slot=g4][data-kin-name=グジラ] .rankIcon').tap()
    expect(loc('#king4 [aria-pressed=true]')).to_have_attribute('data-kin-name','グジラ')
    expect(loc('#king3 [aria-pressed=true]')).to_have_attribute('data-kin-name','ガリ')
    loc('[data-kin-page]').tap()
    loc('#king1 .kinRow').last.tap()
    selected=loc('#king1 [aria-pressed=true]')
    expect(selected).to_be_in_viewport(ratio=.98)
    switch.tap()
    expect(selected).to_be_in_viewport(ratio=.98)
    switch.tap()
    saved=ranks()
    with page.expect_response('**/version.json?check=*', timeout=20000) as reply:
        page.reload()
    assert reply.value.ok and reply.value.json()['version']
    expect(switch).to_have_attribute('aria-pressed','true')
    expect(selected).to_be_in_viewport(ratio=.98)
    assert ranks()==saved
    switch.tap()
    with page.expect_response('**/version.json?check=*', timeout=20000) as reply:
        page.reload()
    assert reply.value.ok and reply.value.json()['version']
    expect(switch).to_have_attribute('aria-pressed','false')
    assert ranks()==saved and not errors,errors
    print('PASS',engine,'icons, scores, opposite grandparents, last row, reload')
    page.close()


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
