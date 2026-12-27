"""Race and rollback checks for automatic screenshot registration.

Run from a checkout with Python Playwright and local Chromium. The two illustrated
guide screens are the only image inputs. Set --images FIRST LAST to use a local
copy of those screens. The reader, buttons, storage events and Web Locks are real.
"""
import argparse
from contextlib import contextmanager
from pathlib import Path
import shutil
import sys
from time import monotonic

from playwright.sync_api import expect, sync_playwright

ROOT = Path(__file__).resolve().parents[1]
HK = 'lmf_hiden_v1'
DRAFT = 'lmf_hiden_draft'
CASES = ('stop', 'quota', 'no-images', 'same-name', 'other-draft', 'merge', 'cancel', 'leave')


def start(p, pictures):
    p.locator('#nav [data-tab=home]').tap()
    with p.expect_file_chooser() as chooser:
        p.locator('[data-photo-start]').tap()
    chooser.value.set_files(pictures)


def peer_page(p):
    peer = p.context.new_page()
    # No app scripts or automatic writes in the other tab.
    peer.route('**/*', lambda route: route.fulfill(content_type='text/html', body='<title>peer</title>'))
    peer.goto(p.url.split('#')[0] + '?peer')
    p.bring_to_front()
    return peer


@contextmanager
def until_commit(peer):
    # Acquire the same origin-scoped lock before the reading starts. Our second
    # request on exit runs after the queued registration, without a timing sleep.
    peer.evaluate("""key=>new Promise(ready=>{
      navigator.locks.request(key,()=>new Promise(done=>{window.releaseWrite=done;ready(true)}))
    })""", HK)
    try:
        yield
    finally:
        peer.evaluate("async k=>{releaseWrite();await navigator.locks.request(k,()=>true)}", HK)


def queued(p, peer):
    p.wait_for_function("recHarness.writing()")
    # hWriting is raised synchronously. The lock queue is managed by a separate
    # browser process and may become observable a moment later.
    p.wait_for_function("async k=>(await navigator.locks.query()).pending.some(x=>x.name===k)", arg=HK, timeout=8000)
    assert peer.evaluate("async k=>(await navigator.locks.query()).pending.some(x=>x.name===k)", HK)


def other_row(peer, name='別タブ登録'):
    peer.evaluate("""name=>{
      const m=[name,'テスト祖父','テスト祖母'].map(n=>({n,nb:1,t:[],bm:[],ld:[]}));
      window.other={id:'peer',n:name,m,grp:'検証'};
      localStorage.lmf_hiden_v1=JSON.stringify([other])
    }""", name)


def ids(p):
    return p.evaluate("JSON.parse(localStorage.lmf_hiden_v1||'[]').map(x=>x.id)")


def photos(p, kind):
    # Verify each of the three stored strips, not just the inventory row.
    check="""async kind=>{
       const keys=await recHarness.keys();
       if(kind==='none')return !keys.length;
       const incoming=JSON.parse(localStorage.lmf_hiden_draft||'null');
       const row=JSON.parse(localStorage.lmf_hiden_v1||'[]').find(x=>x.id!=='peer');
       const expected=kind==='draft'?incoming?.items[0]?.m.map(x=>x.gk):row&&[0,1,2].map(i=>row.id+':'+i);
       if(!expected||new Set(expected).size!==3||keys.length!==3)return false;
       const images=await Promise.all(expected.map(k=>recHarness.picture(k)));
       if(!images.every(a=>a?.length>0))return false;
       window.firstImages??=JSON.stringify(images);
       return firstImages===JSON.stringify(images)
    }"""
    # wait_for_function treats a pending Promise as truthy. Await each IndexedDB
    # read before testing its result, including temporary-copy rollback on undo.
    deadline=monotonic()+12
    while not p.evaluate(check,kind):
        assert monotonic()<deadline, f'expected three original images: {kind}'
        p.evaluate('()=>new Promise(requestAnimationFrame)')


def receipt(p, auto=True):
    expect(p.locator('[data-read-undo]')).to_be_visible(timeout=90000)
    assert p.evaluate("recHarness.autoReceipt()") is auto
    assert p.evaluate("""()=>{
        const r=recHarness,u=r.library().find(x=>x.id!=='peer');
        return !localStorage.lmf_hiden_draft && u?.m.length===3 &&
          u.m.every(m=>m.n.trim()&&r.rgCards(m,r.ucnt(u)).length)
    }""")
    photos(p,'saved')


def stop(p, pictures):
    # Stall one real screenshot decode so the stop button cannot miss a fast run.
    p.evaluate("""()=>{
      const decode=HTMLImageElement.prototype.decode;
      HTMLImageElement.prototype.decode=async function(){
        if(this.src.startsWith('blob:')){
          HTMLImageElement.prototype.decode=decode;
          await new Promise(ok=>{window.resumeDecode=ok})
        }
        return decode.call(this)
      }
    }""")
    start(p,pictures)
    p.wait_for_function("!!window.resumeDecode")
    p.locator('[data-rvstop]').tap()
    p.evaluate('resumeDecode()')
    p.wait_for_function('recHarness.idle()')
    assert not ids(p) and not p.evaluate('localStorage.lmf_hiden_draft')
    photos(p,'none')
    start(p,pictures)
    receipt(p)
    assert len(ids(p))==1


def no_images(p, pictures):
    p.evaluate("""()=>{
      window.failedStrips=0;
      const put=IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put=function(value,key){
        if(String(key).startsWith('rv-')){
          failedStrips++;
          throw new DOMException('test','QuotaExceededError')
        }
        return put.call(this,value,key)
      }
    }""")
    start(p,pictures)
    p.wait_for_function('failedStrips && recHarness.idle() && !!localStorage.lmf_hiden_draft')
    assert not ids(p)
    expect(p.locator('#hrev')).to_be_visible()
    expect(p.locator('[data-read-undo]')).to_be_hidden()
    photos(p,'none')


def quota(p, pictures):
    peer=peer_page(p)
    other_row(peer)
    p.wait_for_function("recHarness.library().some(x=>x.id==='peer')")
    p.evaluate("""()=>{
      const add=IDBObjectStore.prototype.add;
      IDBObjectStore.prototype.add=function(value,key){
        if(window.blocked==='image'&&String(key).startsWith('rv-'))return this.transaction.abort();
        return add.call(this,value,key)
      }
      const write=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){
        if(this===localStorage&&k===window.blocked)throw new DOMException('test','QuotaExceededError');
        return write.call(this,k,v)
      }
    }""")
    p.evaluate('k=>window.blocked=k', HK)
    start(p,pictures)
    error=p.locator('#saveError')
    expect(error).to_contain_text('容量', timeout=90000)
    assert ids(p)==['peer']
    photos(p,'draft')
    p.locator('[data-safe-close]').tap()
    p.evaluate('window.blocked=null')
    p.locator('[data-quick-save]').tap()
    receipt(p,False)
    assert len(ids(p))==2
    p.evaluate('()=>{window.saved=localStorage.lmf_hiden_v1}')
    for key in ('image',DRAFT,HK):
        p.evaluate('k=>window.blocked=k',key)
        p.locator('[data-read-undo]').tap()
        expect(error).to_contain_text('元画像' if key=='image' else '容量')
        assert p.evaluate('saved===localStorage.lmf_hiden_v1&&!localStorage.lmf_hiden_draft')
        photos(p,'saved')
        p.locator('[data-safe-close]').tap()
    p.evaluate('window.blocked=null')
    p.locator('[data-read-undo]').tap()
    expect(p.locator('[data-quick-save]')).to_be_visible()
    assert ids(p)==['peer']
    photos(p,'draft')
    p.reload()
    expect(p.locator('#hrev')).to_be_visible()
    assert ids(p)==['peer']
    photos(p,'draft')


def locked(p, pictures, mode):
    peer=peer_page(p)
    with until_commit(peer):
        start(p,pictures)
        queued(p,peer)
        if mode=='same-name':
            other_row(peer,p.evaluate('recHarness.review().items[0].m[0].n'))
        elif mode=='other-draft':
            peer.evaluate("""()=>{
              window.newDraft=JSON.stringify({t:Date.now(),items:[],slots:[{pw:'',ic:'',c:[]}],bad:[]});
              localStorage.lmf_hiden_draft=newDraft
            }""")
        elif mode=='merge':
            other_row(peer)
        elif mode=='leave':
            p.locator('#nav [data-tab=plan]').tap()
        elif mode=='cancel':
            p.locator('[data-rvcancel]:visible,[data-rvstop]:visible,[data-auto-cancel]:visible').first.tap()
            if p.evaluate('!!recHarness.review()?.ask'):
                p.locator('[data-rvcancel]').tap()
    p.wait_for_function('recHarness.idle()')
    if mode=='merge':
        receipt(p)
        assert len(ids(p))==2
        assert peer.evaluate('JSON.stringify(JSON.parse(localStorage.lmf_hiden_v1).find(x=>x.id==="peer"))===JSON.stringify(other)')
        # A later change to the *new* row must also outrank a stale Undo.
        with until_commit(peer):
            p.locator('[data-read-undo]').tap()
            queued(p,peer)
            peer.evaluate("""()=>{
              const rows=JSON.parse(localStorage.lmf_hiden_v1);
              rows.find(x=>x.id!=='peer').n='別タブで修正';
              window.updated=JSON.stringify(rows);
              localStorage.lmf_hiden_v1=updated
            }""")
        p.wait_for_function('recHarness.idle()')
        assert peer.evaluate('localStorage.lmf_hiden_v1===updated&&!localStorage.lmf_hiden_draft')
        expect(p.locator('[data-read-undo]')).to_be_hidden()
        photos(p,'saved')
        return
    assert ids(p)==(['peer'] if mode=='same-name' else []), mode
    expect(p.locator('[data-read-undo]')).to_be_hidden()
    if mode=='other-draft':
        assert peer.evaluate('localStorage.lmf_hiden_draft===newDraft')
        expect(p.locator('#saveError')).to_contain_text('下書き')
    elif mode=='same-name':
        assert peer.evaluate('localStorage.lmf_hiden_v1===JSON.stringify([other])')
        expect(p.locator('#hrev')).to_be_visible()
        photos(p,'draft')
    elif mode=='leave':
        expect(p.locator('#nav [data-tab=plan]')).to_have_attribute('aria-current','page')
        photos(p,'draft')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=ROOT)
    parser.add_argument('--images',type=Path,nargs=2,metavar=('FIRST','LAST'))
    parser.add_argument('--case',choices=CASES,action='append')
    args=parser.parse_args()
    root=args.root.resolve()
    photos_in=args.images or [root/'guide'/'v9'/name for name in ('photo-a.webp','photo-b.webp')]
    if not all(f.is_file() for f in photos_in):
        parser.error('Provide both guide screens with --images FIRST LAST')
    sys.path.insert(0,str(root/'tests'))
    import recognition
    recognition.HARNESS=recognition.HARNESS.replace('SHOT, runShots,',"""SHOT, runShots,
      idle:()=>!readingShots&&!hWriting, writing:()=>hWriting, autoReceipt:()=>recentRead?.auto,
      keys:()=>gTx('readonly',s=>s.getAllKeys()), picture:k=>gGet(k),""")
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for case in args.case or CASES:
                with recognition.site(browser,root,mobile=True,warm=False) as page:
                    page.set_default_timeout(90000)
                    if case=='stop':stop(page,photos_in)
                    elif case=='quota':quota(page,photos_in)
                    elif case=='no-images':no_images(page,photos_in)
                    else:locked(page,photos_in,case)
                print('PASS',case,flush=True)
        finally:
            browser.close()
