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
    if i==1:
        frame('officialOpen','#bookQuery')
    fill('#bookQuery',query)
    button=page.locator('#monsterBook .bookOption').filter(has=page.get_by_text(name,exact=True)).first
    if i==1:
        tap('#monsterBook article summary')
        frame('official','#bookQuery',button)
    else:
        frame('grandmaBook','#bookQuery',button)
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
    # Fixed order, only the three anonymised examples already in the public guide.
    photos = ['select', 'legacy-first', 'legacy-next']
    chooser.value.set_files([
        dict(name=f'{i+1}.png', mimeType='image/png',
             buffer=(ROOT/'guide'/f'guide-game-{name}.png').read_bytes())
        for i,name in enumerate(photos)])
    page.wait_for_selector('.rvb', timeout=12000)
    frame('scanning',delay=0)
    page.wait_for_function("document.querySelector('.pbar')?.getAttribute('aria-valuenow')>=84",timeout=80000)
    frame('scanning2',delay=0)
    page.wait_for_function('localStorage.lmf_hiden_draft',timeout=80000)
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    target='[data-join-target="1"]'
    add='[data-join="1"][data-how=add]'
    frame('question', '.slot.rv > b', target, add, delay=500)
    position(target,374)
    el(target).select_option('0')
    frame('add', target, add)
    tap(add)
    expect(el('.dqCounts')).to_be_visible()
    page.wait_for_function('JSON.parse(localStorage.lmf_hiden_draft).items.length===1')
    position('[data-scroll-slot]',189)
    frame('check','[data-scroll-slot]','.hpShared',delay=560)
    assert '★3' in el('.hpShared').inner_text()
    pos='[data-rvslot="0"][data-id="rv:0"]'
    tap('[data-scroll-slot]')
    frame('assign',pos,delay=510)
    step('guide-assign','.slot')
    tap(pos)
    page.wait_for_timeout(540)
    src='.rgModeTabs [data-rgmode="0|source"]'
    res='.rgModeTabs [data-rgmode="0|result"]'
    position('.rvGallery',145)
    assert el('.dqRead').inner_text().startswith('8枚'),el('.dqRead').inner_text()
    frame('gallery','.rgRoleTabs',src,res,'.rgCardGrid','[data-detailjump="0|1"]','[data-detailjump="0|2"]')
    tap('[data-detailjump="0|1"]')
    frame('father','.rgRoleTabs','.rgCardGrid','[data-detailjump="0|2"]')
    tap('[data-detailjump="0|2"]')
    frame('mother','.rgRoleTabs','.rgCardGrid','[data-detailjump="0|0"]')
    tap('[data-detailjump="0|0"]')
    tap(src)
    page.locator('[data-dpics] img').first.wait_for()
    frame('source',src,'[data-dpics] img')
    tap(res)
    frame('read',res,'.rgCardGrid','[data-rgcard]')
    expect(el('[data-rgcard]')).to_contain_text('丈夫さ')
    tap('[data-rgcard]')
    frame('correct','#readCard [name=who]','#readCard [name=pick]','#readCard [type=submit]',
          '#readCard fieldset','#readCard [data-card-cancel]')
    tap('[data-card-picture] summary')
    page.locator('[data-card-picture] img').first.wait_for()
    frame('ref','[data-card-picture] img')
    tap('[data-card-cancel]')
    offer='[data-book-suggest="0|0"]'
    position('[data-types]',143)
    expect(el(offer)).to_contain_text('グレイスウィッチ')
    frame('face',offer)
    tap(offer)
    position('[data-types]',142)
    frame('both','[data-irrole="0|0"] [data-irpick]','[data-irrole="0|0"] [data-irpick="0|0|sub"]',
          '[data-book-open="0|1"]')
    named_book(1,'らいがー','ライガー')
    position('[data-types]',98)
    frame('grandmaPick','[data-book-open="0|2"]')
    named_book(2,'もっちー','モッチー')
    position('[data-types]',98)
    frame('roles','[data-irrole="0|0"] [data-irpick]','[data-irrole="0|0"] [data-irpick="0|0|sub"]')
    if page.locator('[data-rvall]').is_visible():
        position('[data-rvall]',290)
        frame('allfields','[data-rvall]')
        tap('[data-rvall]')
    assert page.locator('#rvp0').input_value()=='12345'
    position('#rvm0_0',340)
    frame('prenaming','#rvm0_0')
    for i,n in enumerate(['さくら','こはく','すず']):
        fill('#rvm0_'+str(i),n)
        page.wait_for_timeout(350)
        position('#rvm0_'+str(i),340)
        frame('name'+str(i),'#rvm0_'+str(i))
    position('#rvm0_0',340)
    frame('named','#rvm0_0')
    position('#rvp0',200)
    frame('names','#rvp0','#rvm0_0')
    step('guide-slot-power','label.hf:has(#rvp0)')
    position('[data-hgr-section="0"]',243)
    frame('free','[data-hgr-section="0"] summary')
    tap('[data-hgr-section="0"] summary')
    position('[data-hgr-section="0"]',175)
    frame('group-open','[data-hgr-input="0"]')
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
    assert u['m'][2]['nb']==3
    frame('stored','#hl [data-hopen]','#toast')
    load_extra()
    frame('inventory','#familyFind summary')
    tap('#familyFind summary')
    position('#familyFind',140)
    frame('query','.familyInputs')
    for i,q in enumerate(['中距離','遠距離','すず']):
        term=f'[data-family="{i}"]'
        fill(term,q)
        position('#familyFind',140)
        frame(f'term{i}',term)
    position('#familyFind',140)
    frame('family','.familyInputs','[data-family-done]')
    tap('[data-family-done]')
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    frame('found','#hl [data-hopen]', '#nav [data-tab=plan]', '#hcnt [data-hfc]')
    tap('#hcnt [data-hfc]')
    expect(page.locator('#hl [data-hopen]')).to_have_count(8)
    frame('navbar','#nav [data-tab=plan]')
    tap('#nav [data-tab=plan]')
    frame('plan','[data-book-open=child]')
    tap('[data-book-open=child]')
    frame('beforeKid','#bookQuery')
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
    frame('ranked',first,first+' .ivDetail summary', first+' [data-hput]')
    tap(first+' .ivDetail summary')
    frame('amount',first+' .ivDetail',first+' [data-hput]')
    tap(first+' [data-hput]')
    page.wait_for_selector('#toast.on',state='hidden',timeout=10000)
    frame('fill','#actb [data-opt]')
    tap('#actb [data-opt]')
    expect(page.locator('#res .affGraph')).to_be_visible()
    el('#res .affGraph').evaluate("e=>e.scrollIntoView({block:'center'})")
    frame('result','#res .affGraph',delay=720)
    expect(el('#res .affGraph')).to_have_attribute('aria-label','共通秘伝とノーブルの加算前 450.5○、加算後 486○')
    extra='#res [data-affnum=b2]'
    position('#res .affQuick',200)
    frame('bonus',extra)
    el(extra).select_option('1')
    position('#res .affQuick',200)
    frame('one',extra,delay=360)
    el('#res .affGraph').evaluate("e=>e.scrollIntoView({block:'center'})")
    frame('plus','#res .affGraph','#nav [data-tab=hold]', '#nav [data-tab=ref]',delay=740)
    expect(el('#res .affGraph')).to_have_attribute('aria-label','共通秘伝とノーブルの加算前 450.5○、加算後 491◎')
    tap('#nav [data-tab=ref]')
    frame('kinStart','[data-kin-child]','#kinGrid','[data-kin-link]')
    el('[data-kin-child]').select_option('ドラゴン')
    frame('kinDragon','[data-kin-child]','#kinGrid','[data-kin-slot=g1][data-kin-name=ガリ]')
    tap('[data-kin-slot=g1][data-kin-name=ガリ]')
    second='[data-kin-slot=p1][data-kin-name=デュラハン]'
    first='[data-kin-slot=p1][data-kin-name=ユグドラシル]'
    frame('kinBefore','#kinGrid',second)
    expect(el('#kinSum')).to_contain_text('523')
    tap(second)
    frame('kinSecond','#kinGrid',first)
    tap(first)
    expect(el('#kinSum')).to_contain_text('523')
    frame('kinGari','#kinGrid','.kinp1 .kinTitle','.kinp2 .kinTitle','[data-kin-detail]')
    tap('[data-kin-detail]')
    frame('kinDetail','#kinMore','[data-kin-sync]')
    tap('[data-kin-sync]')
    frame('kinOff','#kinMore','[data-kin-alt=g3]')
    el('[data-kin-alt=g3]').select_option('ジョーカー')
    frame('kinOne','#kinMore','[data-kin-alt=g4]')
    el('[data-kin-alt=g4]').select_option('ジョーカー')
    frame('kinAlt','#kinMore','.kinAlternates','[data-kin-detail]')
    tap('[data-kin-detail]')
    assert el('#kinSum').inner_text().find('533')!=-1
    frame('kinDone','#kinHint','#kinGrid','#kinSum','[data-kin-apply]','#nav [data-tab=hold]')
    tap('#nav [data-tab=hold]')
    frame('transferTab','[data-hv=reg]')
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
    frame('backed','#transfer','#hmsg')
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

    # The still guides have extra screenshots of editing and filtering.
    # Keep these changes separate from the ranking and export in the movie.
    page.goto(url+'#list')
    tap('#familyFind summary')
    fill('[data-family="0"]','中距離')
    fill('[data-family="1"]','遠距離')
    fill('[data-family="2"]','すず')
    tap('[data-family-done]')
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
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
    frame('reset-query','#hcnt [data-hfc]')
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
