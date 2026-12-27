"""Chromium/touch in an isolated origin, serving local files only.
python tests/guide_tabs.py              # installed in a project
python /path/to/guide_tabs.py --site /path/to/site [--output /path/to/results]
"""
import argparse
from pathlib import Path
from urllib.parse import unquote, urlsplit
import mimetypes, shutil
from playwright.sync_api import expect, sync_playwright

WIDTHS={320:568,390:844,430:932}
BASE='https://nav.invalid/atsutool/'
TABS=('home','plan','rev','hold','ref')
TARGETS=('home','plan','rev','list','ref')
TAB_LAYOUT="""selector=>[...document.querySelectorAll(selector+' [data-tab]')].map(a=>{
 const span=a.querySelector('span'),s=span.getBoundingClientRect(),svg=a.querySelector('svg'),b=svg.getBoundingClientRect(),st=getComputedStyle(span);
 return [a.dataset.tab,span.textContent,svg.innerHTML,st.fontSize,st.letterSpacing,
         ...[s.x,s.y,s.width,s.height,b.x,b.y,b.width,b.height].map(x=>Math.round(x))]
})"""
# Inspect actual targets at the corners (including the thin ornamental border).
HIT="""()=> {
 const n=document.querySelector('#guideTabs'),nav=n.getBoundingClientRect(),aa=[...n.querySelectorAll('a')],issues=[];
 const occupied=(e,x,y)=>e.contains(document.elementFromPoint(x,y));
 if(getComputedStyle(n).position!=='fixed'||nav.bottom!==innerHeight||nav.left!==0||nav.right!==innerWidth||aa.length!==5)issues.push('nav');
 if(document.documentElement.scrollWidth>innerWidth+1)issues.push('page width');
 for(const a of aa){
  const b=a.getBoundingClientRect(),r=a.querySelector('span').getBoundingClientRect();
  if(b.height<44||b.width<44||r.left<b.left||r.right>b.right||r.bottom>b.bottom)issues.push(['size',a.dataset.tab,b,r]);
  for(const x of [b.left+1,b.right-1])for(const y of [b.top+1,b.bottom-1])if(!occupied(a,x,y))issues.push(['corner',a.dataset.tab,x,y]);
 }
 for(const k of ['#prev','#next','#film'].map(q=>document.querySelector(q)).filter(e=>e?.offsetHeight)){
  const b=k.getBoundingClientRect();
  if(b.top<0||b.bottom>nav.top-2||!occupied(k,b.left+b.width/2,b.bottom-8))issues.push([k.id,b.top,b.bottom,nav.top])
 }
 return issues
}"""
def snap(p,name):
    if output:
        p.screenshot(path=output/f'{name}-{p.viewport_size["width"]}.png',animations='disabled')

def tab(p,which,corner=False):
    a=p.locator('#guideTabs [data-tab='+which+']')
    b=a.bounding_box()
    if corner:
        p.touchscreen.tap(round(b['x']+b['width']-2),round(b['y']+b['height']-2))
    else:
        p.touchscreen.tap(round(b['x']+2),round(b['y']+2))
    expect(p.locator('#nav [aria-current=page]')).to_have_attribute('data-tab',which)
    if which=='hold':
        expect(p.locator('#hvl')).to_be_visible()

def return_to(p,where,which):
    p.go_back()
    if two_back and which!='home':
        expect(p.locator('#nav [aria-current=page]')).to_have_attribute('data-tab','home')
        p.go_back()
    expect(p.locator('#guideTabs')).to_be_visible()
    assert p.url==where, (p.url,where)

def verify(browser,w):
    ctx=browser.new_context(viewport={'width':w,'height':WIDTHS[w]},has_touch=True,is_mobile=True,
                            locale='ja-JP',reduced_motion='reduce',service_workers='block')
    p=ctx.new_page()
    errors=[]
    def route(r):
        url=r.request.url
        file=(site/(unquote(urlsplit(url).path)[len('/atsutool/'):] or 'index.html')).resolve()
        if not url.startswith(BASE) or not file.is_relative_to(site) or not file.is_file():
            errors.append(('unexpected request',url[:100]))
            r.abort()
            return
        r.fulfill(path=file,content_type=mimetypes.guess_type(file)[0] or 'application/octet-stream')
    ctx.route('**/*',route)
    p.on('pageerror',lambda exc:errors.append(str(exc)))
    p.set_default_timeout(6500)
    try:
        p.goto(BASE)
        app=p.evaluate(TAB_LAYOUT,'#nav')
        p.locator('#hd a[data-guide]').tap()
        expect(p.locator('#guideTabs')).to_be_visible()
        guide=p.url
        version=urlsplit(guide).query
        print('guide',w,guide)
        ref=p.evaluate(TAB_LAYOUT,'#guideTabs')
        assert app==ref,(app,ref)
        assert [a[0] for a in ref]==list(TABS)
        assert p.locator('#guideTabs a').evaluate_all('aa=>aa.map(a=>a.href)')==[BASE+'?'+version+'#'+k for k in TARGETS]
        assert not p.evaluate(HIT)
        snap(p,'menu')
        # Try each tab from a different kind of guide page and return via browser history.
        for i,(where,key) in enumerate(zip(('toc','detail/22','faq','watch','mechanism/6'),TABS)):
            url=guide+'#'+where
            p.goto(url)
            p.wait_for_function("!document.querySelector('[aria-busy=true]')")
            expect(p.locator('#guideTabs')).to_be_visible()
            check=p.evaluate(HIT)
            assert not check,(w,url,check)
            snap(p,where.replace('/','-'))
            tab(p,key,i%2)
            return_to(p,url,key)
            print('return',w,key,url)
        # Sheet depth, explicit Home, subsequent ordinary application history.
        tab(p,'hold')
        if not two_back:
            p.go_back()
            expect(p.locator('#guideTabs')).to_be_visible()
            p.go_forward()
            expect(p.locator('#hvl')).to_be_visible()
            p.reload()
            expect(p.locator('#hvl')).to_be_visible()
        p.locator('#hd [data-hv=reg]').tap()
        p.locator('#hreg [data-hadd]').tap()
        expect(p.locator('#he_m0')).to_be_visible()
        p.locator('#setf [data-hcancel]').tap()
        p.wait_for_function('history.state?.level===1')
        expect(p.locator('#hreg [data-hadd]')).to_be_visible()
        p.locator('#nav [data-tab=home]').tap()
        expect(p.locator('#home')).to_be_visible()
        p.locator('#nav [data-tab=plan]').tap()
        expect(p.locator('#vplan')).to_be_visible()
        p.go_back()
        expect(p.locator('#home')).to_be_visible()
        p.locator('#hd a[data-guide]').tap()
        expect(p.locator('#guideTabs')).to_be_visible()
        # An enlarged image makes background tabs inert. Tap their former coordinates.
        p.goto(guide+'#detail/22')
        p.locator('figure img.capture').first.tap()
        expect(p.locator('#enlarge')).to_be_visible()
        expect(p.locator('#guideTabs')).to_be_hidden()
        p.touchscreen.tap(12,WIDTHS[w]-9)
        expect(p.locator('#enlarge')).to_be_visible()
        p.locator('#enlarge button').tap()
        p.wait_for_function("!history.state?.atsuZoom")
        expect(p.locator('#guideTabs')).to_be_visible()
        p.locator('#prev').tap()
        expect(p.locator('#step')).to_have_text('5 / 9')
        p.locator('#next').tap()
        expect(p.locator('#step')).to_have_text('6 / 9')
        expect(p.locator('#title')).to_have_text('続きの名前や★が違ったら')
        # All guide pages, initial view and final scroll position.
        chapters=p.evaluate('Object.entries(topics).map(([k,t])=>[k,t.steps.length])')
        total=0
        for key,count in chapters:
            for n in range(1,count+1):
                target=f'{key}/{n}'
                p.evaluate('t=>{history.replaceState(null,"","#"+t);render()}',target)
                if key=='mechanism':p.wait_for_function("!document.querySelector('[aria-busy=true]')")
                top=p.evaluate('''async ()=>{await Promise.all([...document.querySelectorAll("figure img")].map(i=>i.decode()));return ('''+HIT+''')()}''')
                assert not top,(w,target,top)
                bottom=p.evaluate('''()=>{scrollTo(0,document.body.scrollHeight);return ('''+HIT+''')()}''')
                assert not bottom,(w,target,bottom)
                total+=1
        print('steps',w,len(chapters),total)
        # Simulate a 34px inset at the bottom, plus 47px at the top.
        p.goto(guide+'#watch')
        p.evaluate("""()=>{for (const rule of [...document.styleSheets[0].cssRules]) {
            if (!rule.style)continue;
            for(const name of [...rule.style]){
             const val=rule.style.getPropertyValue(name);
             if(val.includes('safe-area-inset-top'))rule.style.setProperty(name,val.replace(/env\\(safe-area-inset-top[^)]*\\)/g,'47px'))
            }
           }
           document.documentElement.style.setProperty('--guide-bottom','34px')
        }""")
        assert p.locator('#guideTabs').bounding_box()['height']==102
        assert p.locator('#guideTabs a').first.bounding_box()['height']==68
        assert not p.evaluate(HIT)
        snap(p,'watch-safe')
        first=p.locator('.filmParts [data-time]').first
        if first.count():
            b=first.bounding_box()
            assert b['y']+b['height']<=p.locator('#guideTabs').bounding_box()['y'],(w,b)
            first.tap()
            p.wait_for_function("!document.querySelector('#film').paused && document.querySelector('#film').currentTime>0.1",timeout=12000)
            p.locator('#film').evaluate('v=>v.pause()')
        p.evaluate('location.hash="#detail/22"')
        expect(p.locator('#step')).to_have_text('6 / 9')
        expect(p.locator('#title')).to_have_text('続きの名前や★が違ったら')
        assert not p.evaluate(HIT)
        snap(p,'detail-safe')
        # Manual draft is per tab. Simulate an interruption while the edit sheet is open.
        p.goto(BASE)
        p.locator('#home [data-direct-manual]').first.tap()
        p.locator('#he_m0').fill('試しの親')
        p.locator('#he_pw').fill('３１２５６')
        p.goto(guide+'#faq')
        tab(p,'home')
        p.locator('#home .resume[data-direct-manual]').tap()
        expect(p.locator('#he_m0')).to_have_value('試しの親')
        expect(p.locator('#he_pw')).to_have_value('31256')
        # Seed a fictional recognition result, then edit the name using the UI.
        p.goto(guide)
        p.evaluate("""()=>localStorage.setItem('lmf_hiden_draft',JSON.stringify({t:Date.now(),slots:[],bad:[],
         items:[{mode:'new',op:true,pw:'27890',n:'桃',m:['桃','あお','きいろ'].map(n=>({n,nb:1,t:[],ic:''}))}]}))""")
        p.goto(BASE+'?'+version+'#reg')
        p.locator('#rvm0_0').fill('あかい桃')
        p.goto(guide+'#detail/5')
        drafts=p.evaluate('[sessionStorage.lmf_manual_tab_v1,localStorage.lmf_hiden_draft]')
        assert 'あかい桃' in drafts[1] and '試しの親' in drafts[0]
        tab(p,'hold',True)
        p.locator('#hd [data-hv=reg]').tap()
        expect(p.locator('#rvm0_0')).to_have_value('あかい桃')
        assert drafts==p.evaluate('[sessionStorage.lmf_manual_tab_v1,localStorage.lmf_hiden_draft]')
        assert p.evaluate("JSON.parse(localStorage.lmf_hiden_v1||'[]')")==[]
        assert not errors,errors
        print('PASS',w,'safe area, playback, modal, both drafts')
    except Exception:
        print('FAIL',w,p.url,errors)
        snap(p,'error')
        raise
    finally:
        ctx.close()

if __name__=='__main__':
    args=argparse.ArgumentParser()
    args.add_argument('--site',type=Path,default=Path(__file__).resolve().parents[1])
    args.add_argument('--output',type=Path)
    args.add_argument('--width',type=int,choices=list(WIDTHS))
    args.add_argument('--two-back',action='store_true',help='when testing a guide-only change against the previous application')
    opt=args.parse_args()
    site=opt.site.resolve()
    output=opt.output
    two_back=opt.two_back
    if output:output.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--disable-background-networking'])
        for width in ([opt.width] if opt.width else WIDTHS):
            verify(browser,width)
        browser.close()
