"""Exercise the draft picker using only public guide data in a disposable profile."""
import shutil
from playwright.sync_api import expect, sync_playwright
from mobile import ROOT, serve
from saved_append import READ

# Deliberately add an incompatible crop to one person's draft in IDB. An
# uncertain match must stay separate until the user makes a choice.
EXTRA = """async () => {
 const [other,member]=JSON.parse(localStorage.lmf_hiden_draft).items[0].m;
 const db=await new Promise((resolve,reject)=>{
   const r=indexedDB.open('lmf_shots',1);
   r.onsuccess=()=>resolve(r.result);r.onerror=reject;
 });
 try {
  return await new Promise((resolve,reject)=>{
   const tx=db.transaction('im','readwrite'),s=tx.objectStore('im');
   const extra=s.get(other.gk),photos=s.get(member.gk);
   let all;
   photos.onsuccess=()=>{all=[...photos.result,extra.result[0]];s.put(all,member.gk)};
   tx.oncomplete=()=>resolve(all);tx.onabort=reject;
  })
 }finally{db.close()}
}"""


def check(page, url):
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    page.route('**/*', lambda r: r.continue_() if r.request.url.startswith(
        (url, 'blob:', 'data:')) else r.abort())
    loc = page.locator
    page.set_default_timeout(18000)
    page.goto(url+'#home')
    with page.expect_file_chooser() as fc:
        loc('#home [data-photo-start]').first.tap()
    fc.value.set_files([ROOT/'guide/v9'/f'photo-{n}.webp' for n in ('number', 'a', 'b')])
    loc('[data-intake]').wait_for(timeout=120000)
    page.wait_for_function('!!localStorage.lmf_hiden_draft')
    original = page.evaluate(EXTRA)
    page.reload()
    loc('[data-intake]').wait_for()
    grandfather = loc('[data-qcards="1"]')
    expect(grandfather.locator('.rgPhotoHint')).to_be_visible(timeout=15000)
    grandfather.tap()
    expect(loc('.rgCompare [data-rgcard]')).to_have_count(12)
    choose = loc('.rgChoose')
    checks = loc('#pickerPhotos input')
    choose.tap()
    expect(checks).to_have_count(len(original))
    checks.last.tap()
    loc('#pickerBack').tap()
    choose.tap()
    expect(checks.last).to_be_checked()
    checks.last.tap()
    loc('#pickerApply').tap()
    expect(choose).to_have_text('写真を戻す')
    expect(loc('.rgCompare [data-rgcard]')).to_have_count(12)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
    page.reload()
    loc('[data-intake]').wait_for()
    grandfather.tap()
    expect(choose).to_have_text('写真を戻す')
    loc('[data-quick-save]').first.tap()
    loc('#recentRead').wait_for()
    assert page.evaluate(READ)['images'][1] == original
    loc('[data-read-album]').tap()
    shown = loc('#trioPage .trioPart').nth(1).locator('.albumImage img')
    expect(shown).to_have_count(len(original)-1)
    loc('#trioChoose').tap()
    expect(checks.last).not_to_be_checked()
    checks.last.tap()
    loc('#pickerApply').tap()
    expect(shown).to_have_count(len(original))
    assert page.evaluate(READ)['images'][1] == original
    assert not errors, errors
    print(page.context.browser.browser_type.name, 'ok: cancel, pick, reload, save, restore, all originals intact')


if __name__ == '__main__':
    server, url = serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ('chromium', 'webkit'):
                b = pw[engine].launch(**({'executable_path': shutil.which('chromium')} if engine == 'chromium' else {}))
                try:
                    check(b.new_page(viewport={'width':320,'height':568}, is_mobile=True,
                                     has_touch=True, reduced_motion='reduce', locale='ja-JP'), url)
                finally:
                    b.close()
    finally:
        server.shutdown()
        server.server_close()
