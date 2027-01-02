"""Check an earlier release in a real Chromium HTTP cache. See the allowed hashes below."""
import argparse
import hashlib
import re
import shutil
from pathlib import Path
from threading import Thread
from http.server import ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect
from compatibility import source_data
from lineage_rank import Scores
from score_rules import literal
from mobile import WIDTHS, ROOT, Static, sample

V = '?v=v13-20270103a'
MOVIE = 'guide/v9/steps.mp4'
EXAMPLES = {'2026-12-27': 625, '2026-12-31': 603.5}


def photo(key, version):
    # ガイドの実装とは別に、画像を移した範囲を固定する。
    if key in {'compare', 'reread', 'reread-result', 'hand-add'}:
        return '/guide/v14/' + key + '.webp' + V
    if key in {'tribe', 'tribe-pick', 'tribe-choose', 'tribe-free'}:
        return '/guide/v17/' + key + ('-20261231' if version == '2026-12-31' else '') + '.webp' + V
    if version == '2026-12-31' and key in {
            'overview', 'info', 'member', 'changed', 'individual', 'shared', 'power-reference',
            'pair-list', 'pair-result', 'combo-family', 'combo-fixed', 'tree-right', 'tree-icons',
            'kin-pins', 'kin-result', 'kin-kept'}:
        return '/guide/v13/' + key + '.webp' + V
    return '/guide/v12/' + key + '.webp' + V


class Switch(Static):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(self.current), **kwargs)

    def do_GET(self):
        # WebKit can preconnect before a release and send the GET after it.
        # Choose the actual document root for each request, not at socket accept.
        self.directory = str(self.current)
        self.requests.append(self.path)
        if self.ranges and self.path=='/'+MOVIE+V and 'Range' in self.headers:
            match = re.fullmatch(r'bytes=(\d+)-(\d*)', self.headers['Range'])
            if match:
                media = self.current / MOVIE
                size = media.stat().st_size
                start = int(match[1])
                end = min(int(match[2]) if match[2] else size-1, size-1)
                assert 0 <= start <= end
                self.send_response(206)
                self.send_header('Content-Type','video/mp4')
                self.send_header('Accept-Ranges','bytes')
                self.send_header('Content-Range',f'bytes {start}-{end}/{size}')
                self.send_header('Content-Length',str(end-start+1))
                self.end_headers()
                self.served_ranges.append((start,end))
                with media.open('rb') as f:
                    f.seek(start)
                    try:
                        self.wfile.write(f.read(end-start+1))
                    except (ConnectionResetError, BrokenPipeError):
                        pass
                return
        super().do_GET()


def verify(browser, old, url, width):
    html = (ROOT / 'index.html').read_text()
    data = source_data(html)
    version = data.rules.version
    expected = EXAMPLES[version]
    p = browser.new_page(viewport=dict(width=width,height=WIDTHS[width]),locale='ja-JP',is_mobile=True,has_touch=True)
    p.set_default_timeout(5000)
    errors = []
    p.on('pageerror',lambda e: errors.append(str(e)))
    p.on('response',lambda r: errors.append(str(r.status)+' '+r.url) if r.status>=400 else None)
    cdp = p.context.new_cdp_session(p)
    cdp.send('Network.enable')
    cdp.send('Network.setBlockedURLs',{'urls':['https://*']})
    Switch.current = old
    Switch.ranges = width==390
    Switch.served_ranges = []
    Switch.requests = []
    p.goto(url)
    p.evaluate("data=>localStorage.setItem('lmf_hiden_v1',JSON.stringify(data))",sample())
    raw=p.evaluate("localStorage.lmf_hiden_v1")
    p.goto(url+'guide.html')
    old_video=re.search(r'(guide/(?:v7/start|v8/steps|v9/steps))\.mp4(\?v=[\w-]+)',(old/'guide.html').read_text())
    v6=not old_video and (old/'guide/guide-home-reg.png').is_file()
    if old_video:
        stem,prev=old_video.groups()
        assert prev != V
        home = 'guide/v9/start.webp' if stem=='guide/v9/steps' else 'guide/v8/home-reg.webp' if (old/'guide/v8/home-reg.webp').exists() else 'guide/v7/guide-home-reg.webp'
        for path in ('','guide.html','index.html',home):
            p.goto(url+path+prev)
        p.goto(url+'guide.html'+prev+'#watch')
        p.wait_for_function("document.querySelector('#film').readyState >= 1",timeout=20000)
        duration=231 if stem=='guide/v9/steps' else 238 if stem=='guide/v8/steps' else 223
        assert p.locator('#film').evaluate("(v,t)=>Math.abs(v.duration-t)<.1",duration)
        assert '/'+stem+'-cover.webp'+prev in Switch.requests
    elif v6:
        p.goto(url+'guide.html?v=v6-20261227a#shot/5')
        p.goto(url+'index.html?v=v6-20261227a')
        p.goto(url+'guide/guide-home-reg.png?v=v6-20261227a')
    else:
        p.goto(url+'guide.html#shot/5')
        p.goto(url+'index.html')
        p.goto(url+'guide/reg.webp')
    Switch.current = ROOT
    Switch.requests.clear()
    p.goto(url+'guide.html')
    assert '/guide.html' not in Switch.requests, ('old guide should still be cached',Switch.requests)
    if old_video:
        expect(p.locator('#filmFile')).to_have_attribute('href',stem+'.mp4'+prev)
    elif v6:
        assert p.locator('.fgAction a').first.get_attribute('href')=='#shot'
    else:
        expect(p.locator('#menu h2')).to_have_text('何をしたいですか？')
        assert not p.locator('.fgAction').count()
    p.goto(url+V)
    with p.expect_file_chooser():
        p.locator('#home [data-photo-start]').tap()
    p.locator('.shootChoices a').first.tap()
    expect(p.locator('#topic')).to_be_visible()
    assert V in p.url
    p.locator('#tocLink').tap()
    p.locator('.fgAction a').first.tap()
    expect(p.locator('#topic')).to_have_attribute('data-page','start')
    p.locator('figure img.capture').first.tap()
    expect(p.locator('#enlarge')).to_be_visible()
    start_url = p.url
    p.go_back()
    expect(p.locator('#enlarge')).to_be_hidden()
    assert p.url==start_url
    p.go_forward()
    expect(p.locator('#enlarge')).to_be_visible()
    p.locator('#enlarge button').tap()
    expect(p.locator('#enlarge')).to_be_hidden()
    p.wait_for_function("!history.state?.atsuZoom")
    assert p.url==start_url
    for i in range(6):
        expect(p.locator('#title')).to_have_attribute('data-num',str(i+1))
        p.locator('#next').tap()
    expect(p.locator('#hvl')).to_be_visible()
    assert p.url==url+V and p.evaluate("localStorage.lmf_hiden_v1")==raw
    p.locator('#nav [data-tab=home]').tap()
    p.locator('#hd a[data-guide]').tap()
    p.wait_for_url(url+'guide.html'+V)
    expect(p.locator('#menu .fgAction')).to_be_visible()
    assert not any('.mp4' in rq or '-cover.webp' in rq for rq in Switch.requests)
    p.locator('.fgWatch').tap()
    expect(p.locator('#film')).to_be_visible()
    assert p.url==url+'guide.html'+V+'#watch'
    p.wait_for_function("document.querySelector('#film').readyState >= 1", timeout=20000)
    assert p.locator('#film').evaluate(
        "v=>v.paused && v.videoWidth===720 && v.videoHeight===1280 && Math.abs(v.duration-231)<0.1")
    assert '/'+MOVIE+V in Switch.requests
    assert '/guide/v9/steps-cover.webp'+V in Switch.requests
    assert not any('guide/v7/start' in req or 'guide/v8/steps' in req for req in Switch.requests)
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    chapters=p.locator('.filmParts [data-time]').evaluate_all('bs=>bs.map(b=>+b.dataset.time)')
    assert chapters==[0,31,74,111,134,179,217]
    for start in chapters+[0]:
        target = p.locator(f'.filmParts [data-time="{start}"]')
        target.tap()
        p.wait_for_function("""start=>{
             const video=document.querySelector('#film');
             return !video.paused && !video.seeking && video.currentTime > start + .1 && video.currentTime < start + 5
           }""",arg=start,timeout=10000)
        expect(target).to_have_attribute('aria-current','time')
    p.locator('#jumpNotes').tap()
    expect(p.locator('.filmNotes details[open]')).to_have_count(1)
    expect(p.locator('.filmNotes button:focus')).to_be_visible()
    times=p.locator('.filmNotes button').evaluate_all('buttons=>buttons.map(b=>+b.dataset.time)')
    assert len(times)==62 and times==sorted(set(times)) and times[0]==0 and times[-1]==227
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    for start in (times if width==390 else [12,63,88,118,163,196,227]):
        btn=p.locator(f'.filmNotes button[data-time="{start}"]')
        section=btn.locator('..')
        if not section.evaluate('e=>e.open'):
            section.locator('summary').tap()
        btn.tap()
        p.wait_for_function("""start=>{
            const v=document.querySelector('#film');
            return !v.paused && !v.seeking && v.currentTime>start+.08 && v.currentTime<start+3
        }""",arg=start,timeout=10000)
        expect(btn).to_have_attribute('aria-current','time')
    if Switch.ranges:
        assert Switch.served_ranges and not any('full=1' in req for req in Switch.requests)
    else:
        assert any(MOVIE+V+'&full=1' in req for req in Switch.requests)
    p.go_back()
    expect(p.locator('#menu')).to_be_visible()
    assert p.locator('#film').evaluate("v=>v.paused")
    assert p.evaluate("localStorage.lmf_hiden_v1")==raw
    p.goto(url+'guide.html'+V+'#watch/179')
    p.wait_for_function("""()=>{
        const v=document.querySelector('#film');
        return !v.seeking && v.paused && Math.abs(v.currentTime-179.625)<0.08 && v.readyState>=2
    }""",timeout=15000)
    expect(p.locator('.filmParts [aria-current]')).to_have_text('2:59早引き表')
    p.locator('.filmParts [data-time="179"]').tap()
    p.wait_for_function('''()=>{
        const v=document.querySelector('#film');
        return !v.seeking && !v.paused && v.currentTime>179.1 && v.currentTime<183
    }''')
    p.locator('#tocLink').tap()
    expect(p.locator('#menu')).to_be_visible()
    assert p.locator('#film').evaluate("v=>v.paused")
    # The 780px example overflows on all three phones, even the widest one.
    p.goto(url+'guide.html'+V+'#detail/22')
    expect(p.locator('#title')).to_have_text('続きの名前や★が違ったら')
    p.locator('figure img.capture').first.tap()
    expect(p.locator('#enlarge')).to_be_visible()
    p.locator('#enlarge img').evaluate('async e=>await e.decode()')
    p.locator('#enlarge').evaluate("e=>{e.scrollTop=e.scrollHeight;e.scrollLeft=e.scrollWidth}")
    p.wait_for_function("""()=>{
        const e=document.querySelector('#enlarge'),btn=e.querySelector('button').getBoundingClientRect();
        return e.scrollLeft>0&&btn.left>=0&&btn.right<=innerWidth&&btn.top>=0&&btn.bottom<=innerHeight
    }""")
    p.locator('#enlarge button').tap()
    expect(p.locator('#enlarge')).to_be_hidden()
    p.wait_for_function("!history.state?.atsuZoom")
    assert p.url.endswith('#detail/22')
    p.goto(url+'guide.html'+V+'#app/4')
    for device, topic in [('android','backup'), ('ios','move')]:
        p.locator(f'[data-os="{device}"]').tap()
        expect(p.locator('#copy a:visible')).to_have_attribute('href','#'+topic)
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
            if key=='table' and i==3:
                expect(p.locator('#copy')).to_contain_text('今選んだ親①との合算順')
                expect(p.locator('#copy')).to_contain_text('親①の2位以下')
            issues=p.evaluate("""async ()=> {
             let issues=[];
             await Promise.all([...document.querySelectorAll('figure img')].map(async img=>{
              try{await img.decode()}catch{issues.push(img.src)}
              if(img.classList.contains('capture')&&!img.src.includes(location.search))issues.push('mixed version')
             }));
             for(const el of document.querySelectorAll('.guide-window')){
              const img=el.querySelector('img'), r=el.getBoundingClientRect(), b=img.getBoundingClientRect();
              if(b.y>r.y+1.1||b.bottom<r.bottom-1.1||Math.abs(b.width+2-r.width)>.8||
                 Math.abs(b.height/b.width-844/390)>.004)issues.push('cropped wrong '+img.src);
              if(!img.contains(document.elementFromPoint(b.left+b.width/2,r.top+10))&&
                 r.top+10<document.querySelector('#prev').getBoundingClientRect().top-22)issues.push('not tappable');
             }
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
    p.locator('[data-combo-pick="0"]').tap()
    score=p.locator('#res .agNowBadge strong').inner_text()
    p.locator('#nav [data-tab=home]').tap()
    p.locator('#hd [data-guide]').tap()
    p.locator('.topics [href="#mechanism"]').tap()
    p.locator('#guideJump summary').tap()
    p.locator('#jumpRows a').last.tap()
    expect(p.locator('#familyDiagram svg').first).to_have_attribute(
        'aria-label', re.compile(r'＝' + re.escape(f'{expected:g}') + '、判定☆。'))
    p.locator('#next').tap()
    expect(p.locator('#endExample')).to_be_visible()
    example = literal(html, 'AISHO_EXAMPLE')
    counts = dict(a3=example['common'], b3=example['common'], sub=example['sub'])
    assert Scores(data, counts).family(example['main'])[3] == expected
    expect(p.locator('#res .agNowBadge strong')).to_have_text(f'{expected:g}')
    p.locator('#endExample').tap()
    expect(p.locator('#endExample')).to_be_hidden()
    expect(p.locator('#res .agNowBadge strong')).to_be_visible()
    expect(p.locator('#res .agNowBadge strong')).to_have_text(score)
    assert p.evaluate("JSON.parse(localStorage.lmf_aisho_v1).c")=='ハム'
    assert '/index.html'+V not in Switch.requests  # 図のために本体を再取得しない
    assert '/guide/v9/start.webp'+V in Switch.requests
    for key in ('read', 'saved', 'cards', 'overview', 'compare', 'reread', 'reread-result', 'hand-add', 'info', 'proof', 'differences', 'member', 'edit', 'trio', 'species', 'ask',
                'auto', 'power-reference', 'changed', 'find', 'identity', 'individual', 'name', 'partial', 'power', 'shared', 'source'):
        assert photo(key, version) in Switch.requests, key
    directory = 'v13' if version == '2026-12-31' else 'v9'
    assert f'/guide/{directory}/kinDragon.webp'+V in Switch.requests
    assert not errors,errors
    assert raw==p.evaluate("localStorage.lmf_hiden_v1")
    print(width,len(steps),'topics',total,'steps, warm cache OK',flush=True)
    p.close()


if __name__ == '__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('before',type=Path)
    args=arg.parse_args()
    assert hashlib.sha256((args.before/'index.html').read_bytes()).hexdigest() in {
        '85d02001311bd68dc487b915d5e74045e502483943c00eac5752470546efba1d',  # a2228ae
        '7a9d4f0057a9ef7b22261e4f1549a3c7854cd2247d332568e7cf9ae364b51313',  # 83bfd5e
        '02282bdbab8b08bc6bac61aec6276e43156cb90c63a983c442dc2e3c5d17be39',  # 4dbc0bd
        '287cdaa5f18a90dbf6bdecc78835bdb59b5361fad22e8b13f6626cae894a7714',  # f79d075
        '5a9c281ac01676df7345e4c9b91f9f9dc9fbc6d74371395f8750bc176970570e',  # ed8f0c4
        'fc32137dd772c28c395d75920f2f05dc9084f47d36d6ee719f514917a311fd56',  # d125a79
        '9ef951696632948e1606d9bdf0ef2dcb110d28fa66a4df0eec2d21eae88fed2f',  # a688c68
        '0775d2d36496757180d00e7e52f903d7fca0a8d7df914ea56e19a2ae4b87d8b3',  # 5c8d3df
        '75a23d69f190702b61238b2eea4bbb19f31434e9e51776300301d432adac316d',  # b43c044
        'b2aed877e81068b18be3fd31dd9f9c0994fb287416088708828cfbbd3b7edd5a',  # c7a100b
        'aeb24f0386319b18538de1946d008e50cecccfa1a393328b3d35d2259a676353',  # 66770e7
        'cd51f51d55aed49d8dfb9a6b4e77ed6a5550c59994dd85a418275046e982c27b',  # 277064e
        '174c5e37cf421c2dc98371a08c5049939d74ff26a3929823832ca3bcefa2b41b',  # 9a72cd2
        'e7719b36419cf21578dc5382541d6707a1ac348f777bf6eb149d7f4823dc1b1d',  # 2735d00
        '1b26067504fb19970bb7689d2ff2da304a5c003168e51160a97454bb52bfb816',  # a153a2a
        'f10bb71705e5965a30b5b19d629247a5c819ba1bc29e9797e353a927397e44d5',  # b7e3116
        '05bfd1129cbcb0368283040c219ef3331e17cf2990ba6fd40b0eef3a32387a49',  # b24a279
        '5d8021bb2a3bdcc568632068f240ade89e5df45fdac6fca4a904d2fe714731c3'  # 1919529
    }
    server=ThreadingHTTPServer(('127.0.0.1',0),Switch)
    Thread(target=server.serve_forever,daemon=True).start()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for w in WIDTHS:
            verify(browser,args.before.resolve(),'http://127.0.0.1:%d/'%server.server_port,w)
        browser.close()
    server.shutdown()
