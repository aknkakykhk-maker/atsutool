"""Mobile registration from the file picker through saving and rereading.
Run python tests/intake.py [--webkit] [--case home]. Only guide/v9 is selected.
"""
import argparse
import shutil

from playwright.sync_api import expect, sync_playwright

import recognition

GUIDE = recognition.ROOT / 'guide' / 'v9'
TOP, BOTTOM, NUMBER = [GUIDE / f'photo-{part}.webp' for part in ('a', 'b', 'number')]
NAMES = ['さくら', 'こはく', 'すず']


def choose(page, files, button='#hreg .hpFile'):
    with page.expect_file_chooser() as dialog:
        page.locator(button).tap()
    assert dialog.value.is_multiple()
    dialog.value.set_files(files)
    page.wait_for_function('recHarness.idle()', timeout=120000)
    expect(page.locator('#saveError')).to_be_hidden()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')


def stored(page):
    return page.evaluate("localStorage.getItem('lmf_hiden_v1')")


def receipt(page, auto=False, names=NAMES, power=''):
    box = page.locator('#recentRead')
    expect(box).to_be_visible()
    assert ('自動で登録しました' in box.inner_text()) == auto
    expect(box).to_contain_text('秘伝数 39')
    expect(box.locator('.qiSaved b')).to_have_text(names)
    assert page.evaluate('!recHarness.review() && !localStorage.lmf_hiden_draft')
    rows = page.evaluate("""()=>recHarness.library().map(u=>[
      u.n,u.m.map(m=>m.n),u.pw,u.m.map(m=>recHarness.rgCards(m,{II:[],III:[]}).length)
    ])""")
    assert rows == [[names[0], names, power, [15, 12, 12]]], rows


def review(page, title):
    expect(page.locator('#hrev .qiTitle h2')).to_have_text(title)
    expect(page.locator('#recentRead')).to_be_hidden()
    assert not page.evaluate('recHarness.library().length')


def home(page):
    page.locator('#nav [data-tab=home]').tap()
    choose(page, [BOTTOM, TOP], '#home [data-photo-start]')
    receipt(page, auto=True)
    expect(page.locator('#recentRead .powerWarn')).to_contain_text('親の総合力が未入力')
    original = stored(page)
    assert original
    choose(page, [TOP, BOTTOM], '[data-next-photo]')
    expect(page.locator('#hrev')).to_contain_text('すでに登録されています')
    expect(page.locator('[data-quick-save]')).to_have_count(0)
    page.locator('[data-same-close]').tap()
    page.reload()
    assert stored(page) == original and page.evaluate('!localStorage.lmf_hiden_draft')


def names(page):
    page.set_viewport_size({'width': 320, 'height': 568})
    page.locator('#beforeSave').check()
    choose(page, [TOP, BOTTOM])
    review(page, '読み取りました')
    parent = page.locator('.qiName[data-qi-name="0"]')
    parent.tap()
    page.locator('[data-qinput="0"]').fill('取り消す名前')
    page.locator('.qiEdit:visible [data-qclose]').tap()
    expect(parent).to_have_text(NAMES[0])
    parent.tap()
    page.locator('[data-qinput="0"]').fill('はな')
    page.locator('[data-qdone="0"]').tap()
    page.locator('.qiCards[data-qcards="1"]').tap()
    page.locator('[data-quick-back]').tap()
    expect(parent).to_have_text('はな')
    page.locator('.qiName[data-qi-name="1"]').tap()
    page.locator('[data-qinput="1"]').fill('もも')
    # The save tap also commits the name still being edited.
    page.locator('[data-quick-save]').tap()
    receipt(page, names=['はな', 'もも', 'すず'])


def uncertain_faces(page):
    """図鑑より先に、登録を2件とも確かめた同一顔へ別血統を教える。"""
    choose(page, [TOP, BOTTOM])
    receipt(page, auto=True)
    example = page.evaluate("""()=> JSON.parse(localStorage.lmf_hiden_v1)[0].ic[0]""")
    assert example
    page.evaluate("""ic=>{
      const row=(id,sp)=>({id,n:id,pw:'23450',sp:[sp,'',''],sub:['ライガー','レア等','レア等'],
        ic:[ic,'',''],m:[id,'甲','乙'].map(n=>({n,t:[],nb:0,bm:[],ld:[]}))});
      localStorage.lmf_hiden_v1=JSON.stringify([row('見本甲','ハム'),row('見本乙','ディノ')])
    }""",example)
    page.reload()
    page.locator('#nav [data-tab=home]').tap()
    choose(page, [TOP, BOTTOM], '#home [data-photo-start]')
    box=page.locator('.qiPerson').first
    proof=box.locator('.typeEvidence')
    expect(proof.locator('.teSource img')).to_have_attribute('src',example)
    expect(proof.locator('.tePick').first).to_contain_text('自動で選択中')
    expect(proof.locator('.tePick').nth(1)).to_contain_text('ほかの候補')
    assert page.evaluate('recHarness.library().length')==2
    expect(box.locator('.qiKind .autoTag')).to_have_count(1)
    now=box.locator('.qiKind').inner_text()
    other='ディノ' if 'ハム' in now else 'ハム'
    proof.locator('[data-autopick]').filter(has_text=other).tap()
    expect(box.locator('.qiKind')).to_contain_text(other)
    expect(box.locator('.qiKind .autoTag')).to_have_count(0)
    page.locator('[data-quick-save]').tap()
    page.wait_for_function('recHarness.library().length===3')
    rows=page.evaluate('recHarness.library().map(u=>[u.n,u.sp[0],u.auto?.[0]||0])')
    assert [NAMES[0],other,0] in rows,rows


def corrected(page, role=0):
    choose(page, [TOP, BOTTOM])
    receipt(page, auto=True)
    page.locator('[data-read-fix]:not([data-species])').tap()
    if role:
        page.locator(f'[data-heo="{role}"]').tap()
    page.locator(f'#he_m{role}').fill('あおい')
    page.locator('[data-hsave]').tap()
    page.wait_for_function("i=>recHarness.library()[0].m[i].n==='あおい'", arg=role)
    original = stored(page)
    page.reload()
    page.locator('#nav [data-tab=home]').tap()
    choose(page, [TOP, BOTTOM], '#home [data-photo-start]')
    expect(page.locator('#hrev .qiTitle')).to_contain_text('手持ちと似ています')
    expect(page.locator('#hrev .qiLead')).to_contain_text(NAMES[0] if role else 'あおい')
    expect(page.locator('[data-quick-save]')).to_be_hidden()
    assert stored(page) == original
    cancel = page.locator('[data-rvcancel]')
    cancel.tap()
    expect(cancel).to_have_text('本当にやめる')
    cancel.tap()
    expect(page.locator('#hrev')).to_be_hidden()
    assert stored(page) == original and page.evaluate('!localStorage.lmf_hiden_draft')


def same_parent(page):
    corrected(page, role=2)


def append(page):
    choose(page, [TOP])
    review(page, '続きの画像を足す')
    expect(page.locator('[data-quick-save]')).to_have_count(0)
    choose(page, [BOTTOM], '#hrev .qiAdd')
    review(page, '読み取りました')
    page.locator('[data-quick-save]').tap()
    receipt(page)


def resume(page):
    choose(page, [BOTTOM])
    review(page, '上の画像を足す')
    expect(page.locator('[data-quick-save]')).to_have_count(0)
    page.wait_for_function('!!localStorage.lmf_hiden_draft')
    page.reload()
    page.locator('#nav [data-tab=home]').tap()
    page.locator('#home .resume[data-go=reg]').tap()
    review(page, '上の画像を足す')
    choose(page, [TOP], '#hrev .qiAdd')
    review(page, '読み取りました')
    page.locator('[data-quick-save]').tap()
    receipt(page)


def power(page):
    choose(page, [NUMBER, TOP, BOTTOM])
    review(page, '総合力を確認')
    expect(page.locator('[data-quick-full=power]')).to_contain_text('12345')
    page.locator('[data-quick-save]').tap()
    receipt(page, power='12345')
    expect(page.locator('[data-read-pw]')).to_contain_text('12345')

    loc=page.locator
    expect(loc('#recentRead .powerWarn')).to_have_count(0)
    loc('[data-read-pw]').tap()
    expect(loc('#powerPreview')).to_be_visible()
    photo=loc('#powerPicture').get_attribute('src')
    assert photo.startswith('data:image/')
    loc('[data-close-power]').tap()
    page.reload()
    loc('#nav [data-tab=hold]').tap()
    loc('#hl [data-hopen]').first.tap()
    loc('#setStats [data-fix-power]').tap()
    expect(loc('#powerPicture')).to_have_attribute('src',photo)
    expect(loc('#powerValue')).to_have_value('12345')
    loc('#powerValue').fill('４５６７８')
    loc('[data-save-power]').tap()
    expect(loc('#setStats b').first).to_have_text('45678')
    expect(loc('#hqpw')).to_have_value('45678')


def empty_power(page):
    loc=page.locator
    loc('#beforeSave').check()
    choose(page,[TOP,BOTTOM])
    review(page,'読み取りました')
    loc('#hrev .powerWarn').tap()
    expect(loc('#powerPreview')).to_be_hidden()
    with page.expect_file_chooser() as fc:
        loc('#choosePowerPhoto').tap()
    fc.value.set_files(NUMBER)
    expect(loc('#powerPicture')).to_be_visible()
    loc('#powerZoom').tap()
    expect(loc('#powerZoom')).to_have_text('縮小')
    loc('#powerValue').fill('12abc34')
    loc('[data-save-power]').tap()
    expect(loc('#powerMessage')).to_contain_text('7桁')
    loc('#powerValue').fill('12,345')
    loc('[data-save-power]').tap()
    expect(loc('#hrev .powerWarn')).to_have_count(0)
    expect(loc('#hrev .qiPower')).to_contain_text('12345')
    assert not stored(page)
    loc('[data-quick-save]').tap()
    receipt(page,power='12345')
    loc('[data-read-pw]').tap()
    expect(loc('#powerPreview')).to_be_hidden()
    loc('[data-close-power]').tap()
    loc('[data-read-close]').tap()
    original=stored(page)
    page.evaluate("""()=>{
      const rows=JSON.parse(localStorage.lmf_hiden_v1);
      rows[0].pw='';
      localStorage.lmf_hiden_v1=JSON.stringify(rows)
    }""")
    page.reload()
    loc('#nav [data-tab=hold]').tap()
    loc('#hl [data-fix-power]').first.tap()
    expect(loc('#powerValue')).to_have_value('')
    loc('#powerValue').fill('12345')
    loc('[data-save-power]').tap()
    expect(loc('#powerPanel')).to_be_hidden()
    assert stored(page)==original


if __name__ == '__main__':
    cases = {fn.__name__: fn for fn in (home, names, uncertain_faces, corrected, same_parent, append, resume, power, empty_power)}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--case', action='append', choices=cases)
    parser.add_argument('--webkit', action='store_true')
    args = parser.parse_args()
    recognition.HARNESS = recognition.HARNESS.replace('SHOT, runShots,', '''SHOT, runShots,
      idle:()=>!readingShots&&!quickRead&&!pendingIntake&&!hWriting,''')
    with sync_playwright() as pw:
        browser = pw.webkit.launch() if args.webkit else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for name in args.case or cases:
                with recognition.site(browser, recognition.ROOT, mobile=True, warm=False) as page:
                    page.set_default_timeout(15000)
                    cases[name](page)
                print('PASS', name, flush=True)
        finally:
            browser.close()
