"""Run against a separate checkout of commit 1919529, with an actual Chromium HTTP cache."""
import argparse
import hashlib
import shutil
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from mobile import WIDTHS, ROOT, Static, sample

V = '?v=v7-20261227b'


class Switch(Static):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.current), **kwargs)

    def do_GET(self):
        self.requests.append(self.path)
        super().do_GET()


def verify(browser, old, url, width):
    p = browser.new_page(viewport=dict(width=width,height=WIDTHS[width]),locale='ja-JP',is_mobile=True,has_touch=True)
    p.set_default_timeout(5000)
    errors = []
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.on('response',lambda r: errors.append(str(r.status)+' '+r.url) if r.status>=400 else None)
    cdp = p.context.new_cdp_session(p)
    cdp.send('Network.enable')
    cdp.send('Network.setBlockedURLs',{'urls':['https://*']})
    Switch.current = old
    Switch.requests = []
    p.goto(url)
    p.evaluate("data=>localStorage.setItem('lmf_hiden_v1',JSON.stringify(data))",sample())
    raw=p.evaluate("localStorage.lmf_hiden_v1")
    p.goto(url+'guide.html')
    p.goto(url+'guide.html?v=v6-20261227a#shot/5')
    p.goto(url+'index.html?v=v6-20261227a')
    p.goto(url+'guide/guide-home-reg.png?v=v6-20261227a')
    Switch.current = ROOT
    Switch.requests.clear()
    p.goto(url+'guide.html')
    assert '/guide.html' not in Switch.requests, ('old guide should still be cached',Switch.requests)
    assert p.locator('.fgAction a').first.get_attribute('href')=='#shot'
    p.goto(url+V)
    p.locator('#home [data-go=reg]').tap()
    p.locator('.shootChoices a').first.tap()
    expect(p.locator('#topic')).to_be_visible()
    assert V in p.url
    p.locator('#tocLink').tap()
    p.locator('.fgAction a').first.tap()
    expect(p.locator('#topic')).to_have_attribute('data-page','start')
    p.locator('figure img.capture').first.tap()
    expect(p.locator('#enlarge')).to_be_visible()
    p.locator('#enlarge button').tap()
    expect(p.locator('#enlarge')).to_be_hidden()
    for i in range(6):
        expect(p.locator('#title')).to_have_attribute('data-num',str(i+1))
        p.locator('#next').tap()
    expect(p.locator('#hvl')).to_be_visible()
    assert p.url==url+V and p.evaluate("localStorage.lmf_hiden_v1")==raw
    p.locator('#nav [data-tab=home]').tap()
    p.locator('#hd a[data-guide]').tap()
    p.wait_for_url(url+'guide.html'+V)
    expect(p.locator('.fgAction')).to_be_visible()
    steps = p.evaluate("Object.entries(topics).map(([k,v])=>[k,v.steps.length])")
    assert p.evaluate("Object.values(topics).every(t=>t.steps.every(Array.isArray))")
    total=0
    for key,count in steps:
        for i in range(1,count+1):
            total+=1
            p.goto(url+"guide.html"+V+f"#{key}/{i}")
            try:
                p.wait_for_function("a=>document.querySelector('#topic').dataset.page===a[0] && document.querySelector('#title').dataset.num==a[1]",arg=[key,i])
            except Exception:
                print(p.url,p.evaluate("[document.title,document.querySelector('#topic').dataset.page,document.querySelector('#title').dataset.num]"),errors,flush=True)
                raise
            p.wait_for_function("!document.querySelector('[aria-busy=true]')")
            issues=p.evaluate("""async ()=> {
             let issues=[];
             await Promise.all([...document.querySelectorAll('figure img')].map(async img=>{
              try{await img.decode()}catch{issues.push(img.src)}
              if(img.classList.contains('capture')&&!img.src.includes(location.search))issues.push('mixed version')
             }));
             if(document.documentElement.scrollWidth>innerWidth+1)issues.push('overflow');
             for(const a of document.querySelectorAll('#topic a[href]')){
              const link=new URL(a.href);
              if(link.pathname!==location.pathname){
               if(link.searchParams.get('v')!==new URL(location.href).searchParams.get('v')) issues.push(a.href);
               continue
              }
              const [to,k]=link.hash.slice(1).split('/');
              if(to!=='toc'&&(!Object.hasOwn(topics,to)||k&&Number(k)>topics[to].steps.length))issues.push(a.href);
             }
             if(document.querySelector('#familyDiagram')?.textContent.includes('開けません'))issues.push('diagram');
             return issues
            }""")
            assert not issues, (width,key,i,issues)
        assert V in p.locator('#next').get_attribute('href')
    # A guide example has its own values. Leaving it must reopen the
    # previously saved result, even when the guide was reached via home.
    p.goto(url+V+'#plan')
    p.locator('#lc [data-c=ハム]').tap()
    p.locator('#actb [data-opt]').tap()
    score=p.locator('#res .agNowBadge strong').inner_text()
    p.locator('#nav [data-tab=home]').tap()
    p.locator('#hd [data-guide]').tap()
    p.locator('.topics [href="#mechanism"]').tap()
    p.locator('#guideJump summary').tap()
    p.locator('#jumpRows a').last.tap()
    p.locator('#next').tap()
    expect(p.locator('#endExample')).to_be_visible()
    expect(p.locator('#res .agNowBadge strong')).to_have_text('625')
    p.locator('#endExample').tap()
    expect(p.locator('#endExample')).to_be_hidden()
    expect(p.locator('#res .agNowBadge strong')).to_be_visible()
    expect(p.locator('#res .agNowBadge strong')).to_have_text(score)
    assert p.evaluate("JSON.parse(localStorage.lmf_aisho_v1).c")=='ハム'
    assert '/index.html'+V in Switch.requests
    assert '/guide/v7/guide-home-reg.webp'+V in Switch.requests
    assert not errors,errors
    assert raw==p.evaluate("localStorage.lmf_hiden_v1")
    print(width,len(steps),'topics',total,'steps, warm cache OK',flush=True)
    p.close()


if __name__ == '__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('before',type=Path)
    args=arg.parse_args()
    assert hashlib.sha256((args.before/'index.html').read_bytes()).hexdigest()=='5d8021bb2a3bdcc568632068f240ade89e5df45fdac6fca4a904d2fe714731c3'
    server=ThreadingHTTPServer(('127.0.0.1',0),Switch)
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for w in WIDTHS:
            verify(browser,args.before.resolve(),'http://127.0.0.1:%d/'%server.server_port,w)
        browser.close()
    server.shutdown()
