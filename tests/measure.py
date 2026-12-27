"""Compare two unmodified local sites in fresh, interleaved mobile Chromium contexts."""
import argparse
import json
import shutil
import statistics
from pathlib import Path
from playwright.sync_api import sync_playwright
from mobile import ROOT, sample, serve


def count_steps(browser, url):
    """Count one action per button, field, selection or checkbox, excluding scrolling."""
    p = browser.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,locale='ja-JP')
    p.set_default_timeout(6000)
    p.route('https://**', lambda r:r.abort())
    counts = {}
    def perform(name, actions):
        for selector, action, value in actions:
            el = p.locator(selector).first
            getattr(el,action)(*value)
        counts[name]=len(actions)
    def tap(selector):
        return (selector,'tap',[])
    p.goto(url)
    register = tap('#home [data-go=reg]')
    perform('manual', [tap('#home [data-direct-manual]')] if p.locator('#home [data-direct-manual]').count()
            else [register,tap('#hreg [data-hadd]')])
    p.locator('#he_m0').wait_for()
    p.evaluate("localStorage.clear();sessionStorage.clear()")
    p.goto(url+'?steps=2#home')
    with p.expect_file_chooser():
        perform('photo_picker',[register] if p.locator('#home [data-photo-start]').count()
                else [register,tap('#hreg .hpFile')])
    p.evaluate("data=>localStorage.setItem('lmf_hiden_v1',JSON.stringify(data))",sample(104))
    p.goto(url+'?steps=3#list')
    p.locator('#hl [data-hopen]').first.wait_for()
    entry=[tap('[data-hgr-multi]')] if p.locator('[data-hgr-multi]').count() else [
        tap('#hvl [data-hgr-manage]'),tap('[data-hgr-op=tab][data-name=records]')]
    if p.locator('#groupToggle').count():
        entry.insert(0,tap('#groupToggle'))
    perform('move_two',entry+[
        ('[data-hgr-check] >> nth=2','check',[]),
        ('[data-hgr-check] >> nth=3','check',[]),
        ('#hgrMove','select_option',['g:育成用']),
        tap('[data-hgr-op=move]'),tap('[data-hgr-op=move-confirm]')])
    p.wait_for_function("JSON.parse(localStorage.lmf_hiden_v1).slice(2,4).every(u=>u.grp==='育成用')")
    p.close()
    return counts


def run(browser, url, output=None):
    p=browser.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,locale='ja-JP')
    p.set_default_timeout(6000)
    errors=[]
    p.on('pageerror',lambda e:errors.append(str(e)))
    cdp=p.context.new_cdp_session(p)
    cdp.send('Network.enable')
    cdp.send('Network.setBlockedURLs',{'urls':['https://*']})
    p.goto(url)
    p.wait_for_function("performance.getEntriesByName('first-contentful-paint').length>0")
    timing=p.evaluate("""()=>({
      dom:performance.getEntriesByType('navigation')[0].domContentLoadedEventEnd,
      fcp:performance.getEntriesByName('first-contentful-paint')[0].startTime
    })""")
    def shot(name):
        if output:
            p.wait_for_timeout(300)
            p.screenshot(path=output/(name+'.png'))
    def action(sel):
        return p.evaluate("""sel=>{
           const e=document.querySelector(sel);if(!e?.getClientRects().length)throw Error(sel);
           const start=performance.now();
           e.click();void document.body.offsetHeight;return performance.now()-start
        }""",sel)
    shot('home')
    timing['register']=action('#home [data-go=reg]')
    shot('reg')
    p.evaluate("data=>localStorage.setItem('lmf_hiden_v1',JSON.stringify(data))",sample(104))
    p.goto(url+'?sample=104#home')
    p.locator('#home [data-go=list]').wait_for()
    timing['list104']=action('#home [data-go=list]')
    shot('list')
    count=p.locator('#hl [data-hopen]').count()
    assert count==24, count
    if p.locator('#sh_hflt #huxquick').count():
        timing['filter104']=sum(action(s) for s in ('#hfb','#huxquick [data-uxfilter=min3]','#hfg'))
    else:
        timing['filter104']=action('#hvl [data-uxfilter=min3]')
    p.locator('#hl [data-hopen]').first.wait_for()
    timing['detail']=action('#hl [data-hopen]')
    p.locator('#sh_set .shx').tap()
    p.locator('#hcnt [data-hfc]').tap()
    if p.locator('#groupToggle').count():
        p.locator('#groupToggle').tap()
    if p.locator('[data-hgr-multi]').count():
        p.locator('[data-hgr-multi]').tap()
    else:
        p.locator('#hvl [data-hgr-manage]').tap()
        p.locator('[data-hgr-op=tab][data-name=records]').tap()
    for i in [2,3]:
        p.locator('[data-hgr-check]').nth(i).check()
    p.locator('#hgrMove').select_option('g:育成用')
    shot('move')
    p.locator('[data-hgr-op=move]').tap()
    p.locator('[data-hgr-op=move-confirm]').tap()
    p.wait_for_function("JSON.parse(localStorage.lmf_hiden_v1)[3].grp==='育成用'")
    assert not errors,errors
    p.close()
    return timing


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('before',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--runs',type=int,default=9)
    args=parser.parse_args()
    servers=dict(before=serve(args.before.resolve()),after=serve(ROOT))
    results={k:[] for k in servers}
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for name,(_,url) in servers.items():
            print(name,'actions',count_steps(browser,url),flush=True)
        print(browser.version,flush=True)
        for i in range(args.runs):
            for name in list(servers)[::(-1 if i%2 else 1)]:
                output=None
                if args.out and not i:
                    output=args.out/name
                    output.mkdir(exist_ok=True,parents=True)
                times=run(browser,servers[name][1],output)
                results[name].append(times)
                print(name,i+1,json.dumps(times),flush=True)
        browser.close()
    for name,rows in results.items():
        servers[name][0].shutdown()
        print(name,'median',{k:round(statistics.median(r[k] for r in rows),2) for k in rows[0]})
