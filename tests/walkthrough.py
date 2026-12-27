"""Rehearse a registration and ranking across the real controls, using public and fictional data."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import argparse,shutil,json
from mobile import ROOT,serve,sample

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True,help='Folder for screen captures and tap positions')
here=parser.parse_args().out
out=here/'frames'
steps=here/'steps'
out.mkdir(exist_ok=True,parents=True)
steps.mkdir(exist_ok=True,parents=True)
geometry={}
def el(sel):
    return page.locator(sel).first if isinstance(sel,str) else sel
def tap(sel):
    el(sel).tap()
def fill(sel,value):
    el(sel).fill(value)
    el(sel).blur()
def position(sel,offset=235):
    el(sel).evaluate('''(e,y)=>{
      const sc=e.closest('.shb,.bookResults');
      if(sc){sc.scrollTop+=e.getBoundingClientRect().top-sc.getBoundingClientRect().top-y}
      else scrollBy(0,e.getBoundingClientRect().top-y);
    }''',offset)
def frame(name,*targets,delay=220):
    page.wait_for_timeout(delay)
    rects=[]
    for selector in targets:
        u=el(selector)
        assert u.is_visible(),selector
        r=u.bounding_box()
        rects.append([round(r[n]) for n in ('x','y','width','height')])
    geometry[name]=rects
    print(name,rects,flush=True)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth+1")
    page.screenshot(path=out/(name+'.png'),animations='disabled')
    (here/'geometry.json').write_text(json.dumps(geometry,ensure_ascii=False,indent=2))
def step(name,sel):
    el(sel).screenshot(path=steps/(name+'.png'),animations='disabled')
def named_book(i,query,name):
    tap('[data-book-open="0|%s"]'%i)
    fill('#bookQuery',query)
    button=page.locator('#monsterBook .bookOption').filter(has=page.get_by_text(name,exact=True)).first
    if i==1:
        tap('#monsterBook article summary')
        frame('official','#bookQuery',button)
    tap(button)
def load_extra():
    # Compare to several other fictional sets while preserving the demonstrated one.
    rows=sample(7)
    for n,row in enumerate(rows):
        row['n']=row['m'][0]['n']=['あかり','こまち','りゅう','ほたる','もりお','つばき','こはる'][n]
    page.evaluate('data=>localStorage.lmf_hiden_v1=JSON.stringify(JSON.parse(localStorage.lmf_hiden_v1).concat(data))',rows)
    page.goto(url+'?examples=1#list')
def demo():
    page.goto(url)
    frame('start','#home [data-go=reg]')
    tap('#home [data-go=reg]')
    frame('pick','#hreg .hpFile')
    with page.expect_file_chooser() as chooser:
        tap('#hreg .hpFile')
    chooser.value.set_files([ROOT/"guide"/n for n in ("guide-game-select.png","guide-game-legacy-first.png")])
    page.wait_for_function('localStorage.lmf_hiden_draft',timeout=80000)
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    frame('check','[data-scroll-slot]','.hpShared',delay=650)
    src='.rgModeTabs [data-rgmode="0|source"]'
    res='.rgModeTabs [data-rgmode="0|result"]'
    position('.rvGallery',145)
    tap(src)
    page.locator('[data-dpics] img').first.wait_for()
    frame('source',src,'[data-dpics] img')
    tap(res)
    frame('read',res,'.rgCardGrid')
    tap('[data-rgcard]')
    frame('correct','#readCard [name=who]','#readCard [name=pick]','#readCard [type=submit]')
    tap('[data-card-picture] summary')
    page.locator('[data-card-picture] img').first.wait_for()
    frame('ref','[data-card-picture] img')
    tap('[data-card-cancel]')
    pos='[data-rvslot="0"][data-id="rv:0"]'
    tap('[data-scroll-slot]')
    frame('assign',pos,delay=500)
    step('guide-assign','.slot')
    tap(pos)
    page.wait_for_timeout(520)
    offer='[data-book-suggest="0|0"]'
    position('[data-types]',143)
    expect(el(offer)).to_contain_text('グレイスウィッチ')
    frame('face',offer)
    tap(offer)
    named_book(1,'らいがー','ライガー')
    named_book(2,'もっちー','モッチー')
    position('[data-types]',137)
    frame('roles','[data-irrole="0|0"] [data-irpick]','[data-irrole="0|0"] [data-irpick="0|0|sub"]')
    if page.locator('[data-rvall]').is_visible():
        tap('[data-rvall]')
    assert page.locator('#rvp0').input_value()=='12345'
    for i,n in enumerate(['さくら','こはく','すず']):
        fill('#rvm0_'+str(i),n)
        page.wait_for_timeout(350)
    position('#rvp0',200)
    frame('names','#rvp0','#rvm0_0')
    step('guide-slot-power','label.hf:has(#rvp0)')
    tap('[data-hgr-section="0"] summary')
    fill('[data-hgr-input="0"]','育成用')
    position('[data-hgr-section="0"]',175)
    frame('group','[data-hgr-input="0"]')
    step('guide-group-register','[data-hgr-section="0"]')
    expect(page.locator('[data-rvsave]')).to_be_enabled()
    position('[data-types]',150)
    frame('save','[data-rvsave]')
    step('guide-detail-save','.rvf')
    tap('[data-rvsave]')
    page.wait_for_function("JSON.parse(localStorage.lmf_hiden_v1||'[]').length===1")
    u=page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)[0]')
    assert u['n']=='さくら' and u['grp']=='育成用' and u['sp'][1:]==['ライガー','モッチー'],u['sp']
    print('Stored',u['n'],u['sp'],flush=True)
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    frame('stored','#hl [data-hopen]')
    load_extra()
    frame('inventory','#familyFind summary')
    tap('#familyFind summary')
    for i,q in enumerate(['中距離','遠距離','すず']):
        fill(f'[data-family="{i}"]',q)
    position('#familyFind',140)
    frame('family','.familyInputs','[data-family-done]')
    tap('[data-family-done]')
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    frame('found','#hl [data-hopen]')
    tap('#hl [data-hopen]')
    frame('details','#setf [data-hedit]','#setf [data-hput=a]')
    step('hand-put','#setf')
    tap('#setf [data-hedit]')
    tap('#hed [data-heo="1"]')
    frame('edit','.editRoles','#he_m1')
    tap('#hed [data-hnb="1"][data-d="1"]')
    for i in [1,0,2]:
        if i!=1:tap(f'[data-heo="{i}"]')
        t=f'[data-ht="{i}"][data-tn="ウィナーズ杯"]'
        tap(t)
        if i!=0:tap(f'[data-ht="{i}"][data-tn="M-1グランプリ"]')
        if i==2:
            position(t,100)
            frame('tour',t,'#setf [data-hsave]')
    tap('#setf [data-hsave]')
    page.wait_for_timeout(220)
    position('#hsd',0)
    page.wait_for_selector('#toast.on',state='hidden',timeout=10000)
    frame('added','.ds2',delay=350)
    step('guide-detail-hand','#hsd .dsum')
    tap('#sh_set .shx')
    tap('#hcnt [data-hfc]')
    tap('#hscope [data-hfs=gf]')
    fill('#hq','こはく')
    frame('grandfather','#hscope [data-hfs=gf]','#hq')
    step('hand-gf','#hvl')
    tap('#hcnt [data-hfc]')
    fill('#hq','中距離適性')
    frame('dist','#hq')
    step('guide-detail-search','#hvl')
    tap('#hcnt [data-hfc]')
    tap('#hfb')
    frame('filter','#hfs [data-uxfilter=shared][data-v=III]','#hfg')
    tap('#hfs [data-uxfilter=shared][data-v=III]')
    tap('#hfg')
    frame('filtered','#hcnt')
    tap('#hcnt [data-hfc]')
    tap('#hfb')
    toggle='#hfs [role=switch][data-hfs]'
    tap(toggle)
    position(toggle,120)
    frame('triple',toggle)
    tap('#hfg')
    expect(page.locator('#activeFilters')).to_contain_text('3体共通')
    position('#hscope',150)
    frame('alloff','[data-all-off]')
    tap('[data-all-off]')
    tap('#nav [data-tab=plan]')
    frame('plan','[data-book-open=child]')
    tap('[data-book-open=child]')
    fill('#bookQuery','えーでる')
    frame('kid','#monsterBook [data-book-id="2180"]')
    tap('#monsterBook [data-book-id="2180"]')
    tap('.bookChild summary')
    frame('child','.bookChild [data-book-filter="4"]')
    tap('.bookChild summary')
    door=page.get_by_role('button',name='手持ちから選ぶ').first
    frame('door',door)
    tap(door)
    first='#hl [data-inv-total]'
    expect(page.locator(first).first).to_be_visible()
    frame('rank','#ivReport')
    position(first,155)
    frame('ranked',first)
    tap(first+' .ivDetail summary')
    frame('amount',first+' .ivDetail')
    tap(first+' [data-hput]')
    page.wait_for_selector('#toast.on',state='hidden',timeout=10000)
    frame('fill','#actb [data-opt]')
    tap('#actb [data-opt]')
    expect(page.locator('#res .affGraph')).to_be_visible()
    frame('result','#res .affGraph',delay=720)
    expect(el('#res .affGraph')).to_have_attribute('aria-label','共通秘伝とノーブルの加算前 450.5○、加算後 486○')
    extra='#res [data-affnum=b2]'
    position('#res .affQuick',200)
    frame('bonus',extra)
    el(extra).select_option('1')
    el('#res .affGraph').evaluate("e=>e.scrollIntoView({block:'center'})")
    frame('plus','#res .affGraph',delay=740)
    expect(el('#res .affGraph')).to_have_attribute('aria-label','共通秘伝とノーブルの加算前 450.5○、加算後 491◎')
    tap('#nav [data-tab=hold]')
    tap('[data-hv=reg]')
    page.evaluate("scrollTo(0,document.documentElement.scrollHeight)")
    frame('protect','[data-hdl]')
    step('backup','#transfer')
    step('code','#bk1 .rd:has([data-hexp])')
    with page.expect_download() as saved:
        tap('[data-hdl]')
    data=json.loads(saved.value.path().read_text())
    assert data['v']==1 and len(data['units'])==8 and '育成用' in data['groups']
    assert data['units'][0]['n']=='さくら' and data['units'][0]['pw']=='12345'
    tap('[data-tmode=import]')
    step('restore','#transfer')
    # Open the downloaded file on another, empty browser origin.
    source,address=serve(ROOT)
    try:
        page.goto(address+'#restore')
        with page.expect_file_chooser() as pick:
            tap('[data-hfile]')
        pick.value.set_files(dict(name='example.json',mimeType='application/json',buffer=saved.value.path().read_bytes()))
        expect(page.locator('#restorePreview')).to_be_visible()
        step('confirm','#restorePreview')
        tap('[data-happly]')
        expect(page.locator('#hmsg')).to_contain_text('復元しました')
        rows=page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)')
        assert len(rows)==8 and rows[0]['n']=='さくら' and rows[0]['grp']=='育成用'
        assert rows[0]['sp']==['ピクシー','ライガー','モッチー']
        print('Restored exported examples in empty storage.',flush=True)
    finally:
        source.shutdown()
        source.server_close()

if __name__=='__main__':
    s,url=serve(ROOT)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        page=browser.new_page(viewport=dict(width=390,height=844),device_scale_factor=2,locale='ja-JP',is_mobile=True,has_touch=True,reduced_motion='reduce')
        page.set_default_timeout(5000)
        page.route('https://**',lambda r:r.abort())
        errors=[]
        page.on('pageerror',lambda e:errors.append(str(e)))
        try:
            demo()
            assert not errors,errors
        except Exception:
            page.screenshot(path=here/'error.png')
            print('errors',errors,flush=True)
            raise
        finally:
            browser.close()
            s.shutdown()
            s.server_close()
