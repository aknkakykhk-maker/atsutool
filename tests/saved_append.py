"""Later screenshots: actual public fictional guide inputs, real browser/UI/IDB.
No player screenshots or saved player data. Run python3 tests/saved_append.py.
"""
import shutil
from playwright.sync_api import sync_playwright, expect
import recognition as rec
import intake

rec.HARNESS=rec.HARNESS.replace('SHOT, runShots,','SHOT, runShots,idle:()=>!readingShots&&!hWriting&&!quickRead&&!pendingIntake,')
READ="""async()=>{
 const units=JSON.parse(localStorage.lmf_hiden_v1||'[]');
 const read=await new Promise((ok,no)=>{const r=indexedDB.open('lmf_shots',1);r.onsuccess=()=>{
  const d=r.result,t=d.transaction('im'),s=t.objectStore('im'),k=s.getAllKeys(),v=s.getAll();
  t.oncomplete=()=>{d.close();ok(Object.fromEntries(k.result.map((x,i)=>[x,v.result[i]])))}
 };r.onerror=no});
 return {count:units.length,id:units[0]?.id,images:[0,1,2].map(i=>read[units[0]?.id+':'+i]||[]),keys:Object.keys(read)}
}"""


def pending(page):
    for selector in ['[data-uxskip]','[data-uxwarn]','[data-uxconfirm]']:
        for j in range(page.locator(selector).count()):
            el=page.locator(selector).nth(j)
            if el.is_visible() and el.is_enabled():
                el.click()


def save(page):
    button=page.locator('[data-rvsave]')
    if not button.is_visible():
        button=page.locator('[data-quick-save]')
    expect(button.first).to_be_enabled(timeout=15000)
    button.first.click()
    page.wait_for_function('recHarness.idle()',timeout=120000)


def run(browser,mode):
    with rec.site(browser,rec.ROOT,warm=True,mobile=True) as page:
        page.set_default_timeout(120000)
        page.set_viewport_size({'width':390,'height':844})
        guide=rec.ROOT/'guide'/'v9'
        top,bottom=guide/'photo-a.webp',guide/'photo-b.webp'
        page.locator('#nav [data-tab=home]').tap()
        intake.choose(page,[bottom,top],'#home [data-photo-start]')
        intake.receipt(page,auto=True)
        first=page.evaluate(READ)
        assert [len(x) for x in first['images']]==[1,2,1]
        if mode in ('later','retry'):
            # An earlier save lacked the last part of the grandfather and grandmother.
            page.evaluate("""async id=>new Promise((ok,no)=>{
              const r=indexedDB.open('lmf_shots',1);r.onsuccess=()=>{const d=r.result,t=d.transaction('im','readwrite'),s=t.objectStore('im');
              const old=s.get(id+':1');old.onsuccess=()=>s.put(old.result.slice(0,1),id+':1');s.delete(id+':2');t.oncomplete=()=>{d.close();ok()};t.onerror=no}
            })""",first['id'])
        old=page.evaluate(READ)
        page.goto(page.url.split('#')[0]+'#list');page.reload()
        page.locator('[data-hopen]').first.click()
        page.locator('#hsd [data-hsv=g]').click()
        page.locator('#hshot3').set_input_files(str(top if mode=='repeat' else bottom))
        page.wait_for_function('recHarness.idle()',timeout=120000)
        pending(page)
        if mode=='replace':
            ctrl=page.locator('[data-photo-replace="0|1"]')
            ctrl.locator('xpath=ancestor::details/summary').click()
            expect(ctrl).to_contain_text('全体を撮り直したので入れ替える')
            ctrl.click()
            expect(ctrl).to_contain_text('追加に戻す')
        if mode=='retry':
            source=page.evaluate('recHarness.review().items[0].m.map(m=>m.gk).filter(Boolean)')
            assert source
            page.evaluate("""id=>{const put=IDBObjectStore.prototype.put;let once=true;IDBObjectStore.prototype.put=function(v,k){
             const r=put.call(this,v,k);if(once&&this.name==='im'&&k===id+':1'){once=false;this.transaction.abort()}return r
            }}""",old['id'])
        save(page)
        now=page.evaluate(READ)
        assert now['id']==old['id'] and now['count']==1
        if mode=='retry':
            expect(page.locator('#saveError')).to_contain_text('下書きに残しました')
            assert now['images']==old['images'] and all(k in now['keys'] for k in source)
            assert page.evaluate('!!localStorage.lmf_hiden_draft')
            page.locator('[data-safe-close]').click()
            # Reopen after reload: this is an update to the SAME set, not a duplicate.
            page.reload()
            pending(page)
            save(page)
            now=page.evaluate(READ)
            assert now['id']==old['id'] and now['count']==1
        if mode=='replace':
            assert now['images'][1]==[first['images'][1][1]]
            assert now['images'][0]==old['images'][0] and now['images'][2]==old['images'][2]
        else:
            assert all(v in got for before,got in zip(old['images'],now['images']) for v in before)
            assert [len(x) for x in now['images']]==[1,2,1]
            assert all(len(x)==len(set(x)) for x in now['images'])
        if mode in ('later','replace'):
            page.get_by_role('button',name='元に戻す',exact=True).click()
            page.wait_for_function('recHarness.idle()',timeout=120000)
            page.wait_for_timeout(350)
            assert page.evaluate(READ)['images']==old['images']
            assert page.evaluate('!!localStorage.lmf_hiden_draft')
        else:
            page.goto(page.url.split('#')[0]+'#list');page.reload()
            page.locator('[data-hopen]').first.click()
            page.locator('#hsd button.trioOpen').click()
            expect(page.locator('#trio .trioPart')).to_have_count(3)
            # Grandfather's short photo has the same header and a clipped final row;
            # the larger original provides the entire row including its stars.
            groups=page.locator('#trio .trioPart').evaluate_all('es=>es.map(e=>e.querySelectorAll(".albumImage").length)')
            assert groups==[1,1,1],groups
        print('PASS later screenshots',mode,flush=True)


if __name__=='__main__':
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for mode in ('repeat','later','replace','retry'):
            run(browser,mode)
        browser.close()
