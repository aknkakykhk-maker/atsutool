"""Rehearse a registration and ranking across the real controls, using public and fictional data."""
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import argparse,shutil,json
from compatibility import source_data
from lineage_rank import FAMILY,Scores,four
from mobile import ROOT,serve,sample

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--out',type=Path,required=True,help='Folder for screen captures and tap positions')
here=parser.parse_args().out
out=here/'frames'
steps=here/'steps'
out.mkdir(exist_ok=True,parents=True)
steps.mkdir(exist_ok=True,parents=True)
geometry={}
data=source_data((ROOT/'index.html').read_text())
plain=Scores(data,{})
VERSION=data.rules.version
# この手順の操作前と操作後。保存値から作る検算とは別に、答えも固定する。
EXPECTED = {
    '2026-12-27': (437.5, 122, 559.5, 564.5, 5),
    '2026-12-31': (440.5, 109, 549.5, 553.5, 4),
}


def gauge(after=False):
    """The gauge text for the saved family, worked out without the page's calculation."""
    now=page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    cfg={k:int(now.get(k) or 0) for k in ('a3','a2','b3','b2','an0','an1','an2','bn0','bn1','bn2')}
    total=Scores(data,dict(cfg,sub=now['sub'],subMode=now['subMode'])).family({k:now[k] for k in FAMILY})[3]
    gain=data.rules.gain(cfg['a3']+cfg['b3'],cfg['a2']+cfg['b2'],sum(v for k,v in cfg.items() if 'n' in k))
    shown=lambda v:f"{v:g}{data.rules.mark('j2',v).replace('王冠','👑')}"
    base, bonus, first, second, delta = EXPECTED[VERSION]
    assert total == (second if after else first) and gain == bonus + (delta if after else 0)
    assert total - gain == base
    expected = f'元の相性 {shown(total-gain)}、共通秘伝とノーブルで ＋{gain:g}、今の相性 {shown(total)}'
    expect(el('#res .affGraph')).to_have_attribute('aria-label',expected)
    return cfg, float(el('#res .agNowBadge strong').inner_text())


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
def read_photos(*photos):
    with page.expect_file_chooser() as chooser:
        tap('#home [data-photo-start]')
    assert chooser.value.is_multiple()
    chooser.value.set_files([ROOT/'guide'/'v9'/f'photo-{name}.webp' for name in photos])
    page.wait_for_selector('.rvb', timeout=20000)


def demo():
    # A separate clean installation for the shortest path. Only fictional examples.
    initial, first = serve(ROOT)
    try:
        page.goto(first)
        frame('start','#home [data-photo-start]','#home [data-easy-rank]','#nav [data-tab=hold]')
        read_photos('a','b')
        frame('scanning','.pbar',delay=0)
        expect(el('#recentRead')).to_be_visible(timeout=120000)
        expect(el('#recentRead')).to_contain_text('自動で登録しました')
        expect(el('#recentRead')).to_contain_text('秘伝数 39')
        assert page.evaluate("JSON.parse(localStorage.lmf_hiden_v1)[0].n==='さくら'&&!localStorage.lmf_hiden_draft")
        frame('auto','#recentRead','.qiSaved','[data-read-fix]','[data-read-undo]','[data-next-photo]')
        step('auto','#recentRead')
        tap('[data-read-close]')
        frame('oneStored','#hl [data-hopen]','#hfb')
        page.reload()
        expect(page.locator('#hl [data-hopen]')).to_have_count(1)
        tap('#nav [data-tab=home]')
        read_photos('b')
        expect(el('#hshot2')).to_be_attached(timeout=90000)
        frame('missing','#hrev .qiTitle','#hrev .qiAdd')
    finally:
        initial.shutdown()
        initial.server_close()
    page.goto(url+'#reg')
    frame('pick','#hreg .hpFile','#beforeSave')
    tap('#nav [data-tab=home]')
    read_photos('number','a','b')
    frame('scanning2','.pbar',delay=0)
    expect(el('[data-intake]')).to_be_visible(timeout=120000)
    expect(el('[data-quick-save]')).to_be_enabled()
    expect(el('[data-intake]')).to_contain_text('秘伝数 39')
    expect(el('[data-intake] .qiPower')).to_contain_text('12345')
    assert page.evaluate('!(JSON.parse(localStorage.lmf_hiden_v1||"[]")).length')
    frame('check','.qiPower','.qiRoster','[data-quick-save]','[data-qcards="0"]','[data-quick-full=types]','[data-quick-full=all]')
    tap('[data-quick-full=power]')
    expect(el('#rvp0')).to_have_value('12345')
    frame('names','#rvp0','[data-quick-back]')
    step('guide-slot-power','.qiDigits')
    tap('[data-quick-back]')
    tap('[data-qi-name="0"]')
    frame('name0','[data-qinput="0"]','[data-qdone="0"]','[data-qclose]')
    tap('[data-qclose]')
    tap('[data-qcards="0"]')
    src='.rgModeTabs [data-rgmode="0|source"]'
    res='.rgModeTabs [data-rgmode="0|result"]'
    position('.rvGallery',145)
    assert el('.dqRead').inner_text().startswith('3体合計 39'),el('.dqRead').inner_text()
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
    tap('[data-quick-back]')
    tap('[data-quick-full=types]')
    offer='[data-book-member="0|0"]'
    position('[data-types]',143)
    expect(el(offer)).to_contain_text('グレイスウィッチ')
    frame('face',offer)
    expect(el(offer+' .autoLine')).to_be_visible()
    tap(offer+' [data-type-verified]')
    expect(page.locator(offer+' .autoLine')).to_have_count(0)
    expect(el(offer)).to_contain_text('グレイスウィッチ')
    position('[data-types]',142)
    frame('both','[data-irrole="0|0"] [data-irpick]','[data-irrole="0|0"] [data-irpick="0|0|sub"]',
          '[data-book-open="0|1"]')
    named_book(1,'らいがー','ライガー')
    position('[data-types]',98)
    frame('grandmaPick','[data-book-open="0|2"]')
    named_book(2,'もっちー','モッチー')
    position('[data-types]',98)
    frame('roles','[data-irrole="0|0"] [data-irpick]','[data-irrole="0|0"] [data-irpick="0|0|sub"]')
    tap('[data-quick-back]')
    frame('free','[data-quick-full=all]')
    tap('[data-quick-full=all]')
    frame('group-open','[data-hgr-input="0"]')
    fill('[data-hgr-input="0"]','育成用')
    position('[data-hgr-section="0"]',175)
    frame('group','[data-hgr-input="0"]')
    step('guide-group-register','[data-hgr-section="0"]')
    tap('[data-quick-back]')
    frame('save','[data-quick-save]','.qiRoster')
    step('guide-detail-save','.rvf')
    tap('[data-quick-save]')
    page.wait_for_function("JSON.parse(localStorage.lmf_hiden_v1||'[]').length===1")
    u=page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)[0]')
    assert u['n']=='さくら' and u['grp']=='育成用' and u['sp'][1:]==['ライガー','モッチー'],u['sp']
    assert u['sp'][0]=='ピクシー' and u['book'][0] and not any(u.get('auto', []))
    print('Stored',u['n'],u['sp'],flush=True)
    expect(page.locator('#hl [data-hopen]')).to_have_count(1)
    assert u['m'][2]['nb']==5 and u['pw']=='12345'
    frame('stored','#hl [data-hopen]','#recentRead','[data-read-close]')
    tap('[data-read-close]')
    tap('#hl [data-hopen]')
    expect(el('#setStats')).to_contain_text('+'+str(EXPECTED[VERSION][1]))
    tap('#setStats [data-fix-power]')
    el('#powerPicture').wait_for()
    el('#powerPicture').evaluate('img=>img.decode()')
    frame('power-reference','#powerPicture')
    tap('[data-close-power]')
    page.reload()
    load_extra()
    frame('inventory','#hfb','#hq','#ivToggle','#groupToggle')
    tap('#groupToggle')
    frame('groups','[data-hgr-filter]','[data-hgr-multi]')
    tap('#groupToggle')
    tap('#ivToggle')
    frame('rankTools','#ivToggle')
    tap('#ivToggle')
    tap('#hfb')
    frame('narrow','#familyFind summary')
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
    tap('[data-combo-pick="0"]')
    expect(page.locator('#res .affGraph')).to_be_visible()
    el('#res .affGraph').evaluate("e=>e.scrollIntoView({block:'center'})")
    frame('result','#res .affGraph',delay=720)
    before_counts, before_total = gauge()
    page.evaluate('scrollTo(0,0)')
    frame('resultTop','#res .affGraph','#res [data-part=iii]','#res [data-part=ii]','#res [data-part=nb]')
    # 共通Ⅱを押すと、ゲージを見ながら変えられる窓が開く。
    tap('#res [data-part=ii]')
    more='#beBody [data-be-step="1"][data-id=b2]'
    frame('bonus','#beLive .affGraph',more,'[data-be-ok]',delay=500)
    tap(more)
    frame('one','#beLive .affGraph',more,'[data-be-ok]',delay=740)
    tap('[data-be-ok]')
    page.evaluate('scrollTo(0,0)')
    frame('plus','#res .affGraph','#nav [data-tab=hold]', '#nav [data-tab=ref]',delay=740)
    after_counts, after_total = gauge(after=True)
    assert after_counts == dict(before_counts, b2=before_counts['b2']+1)
    assert after_total - before_total == EXPECTED[VERSION][-1]
    position('#res .zeroBar',430)
    frame('resetBonus','#res .zeroBar','#res [data-calc-reset=bonus]','#res [data-calc-reset=common]','#res [data-calc-reset=noble]')
    tap('#res [data-calc-reset=bonus]')
    frame('zeroBonuses','#res .affGraph','[data-reset-undo]',delay=490)
    page.evaluate('scrollTo(0,0)')
    frame('resetHeader','.resetOpen','#res .affGraph')
    tap('.resetOpen')
    frame('resetPlan','#sh_reset [data-calc-reset=p1]','#sh_reset [data-calc-reset=all]','#sh_reset .shx')
    tap('#sh_reset .shx')
    tap('#nav [data-tab=ref]')
    frame('kinStart','[data-kin-child]','#kinGrid','[data-kin-link]')
    tap('[data-kin-child]')
    frame('kinChildPick','#speciesGrid [data-kind=ドラゴン]')
    tap('#speciesGrid [data-kind=ドラゴン]')
    frame('kinDragon','[data-kin-child]','#kinGrid','[data-kin-slot=g1][data-kin-name=ガリ]')
    tap('[data-kin-slot=g1][data-kin-name=ガリ]')
    second='[data-kin-slot=p1][data-kin-name=デュラハン]'
    first='[data-kin-slot=p1][data-kin-name=ユグドラシル]'
    frame('kinBefore','#kinGrid',second)
    kin=lambda **grand:f"{plain.pairs('ドラゴン',**grand)[0]:g}"
    expect(el('#kinSum')).to_contain_text(kin(**four('ガリ')))
    tap(second)
    frame('kinSecond','#kinGrid',first)
    tap(first)
    expect(el('#kinSum')).to_contain_text(f"{plain.pairs('ドラゴン',p1='ユグドラシル',**four('ガリ'))[0]:g}")
    frame('kinGari','#kinGrid','.kinp1 .kinTitle','.kinp2 .kinTitle','[data-kin-detail]')
    tap('[data-kin-detail]')
    frame('kinDetail','#kinMore','[data-kin-sync]')
    tap('[data-kin-sync]')
    frame('kinOff','#kinMore','[data-kin-alt=g3]')
    tap('[data-kin-alt=g3]')
    frame('kinG3Pick','#speciesGrid [data-kind=ジョーカー]')
    tap('#speciesGrid [data-kind=ジョーカー]')
    frame('kinOne','#kinMore','[data-kin-alt=g4]')
    tap('[data-kin-alt=g4]')
    frame('kinG4Pick','#speciesGrid [data-kind=ジョーカー]')
    tap('#speciesGrid [data-kind=ジョーカー]')
    frame('kinAlt','#kinMore','.kinAlternates','[data-kin-detail]')
    tap('[data-kin-detail]')
    assert el('#kinSum').inner_text().find(f"{plain.pairs('ドラゴン',p1='ユグドラシル',g1='ガリ',g2='ガリ',g3='ジョーカー',g4='ジョーカー')[0]:g}")!=-1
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
    tap('#hfb')
    if not el('#familyFind').evaluate('e=>e.open'):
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
    def show_bulk(i):
        button = f'#hed [data-edit-bulk="{i}"]'
        expect(el(button)).to_have_attribute('aria-expanded', 'false')
        tap(button)
        expect(el(button)).to_have_attribute('aria-expanded', 'true')
    show_bulk(1)
    tap('#hed [data-hnb="1"][data-d="1"]')
    for i in [1,0,2]:
        if i!=1:
            tap(f'[data-heo="{i}"]')
            show_bulk(i)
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
    frame('added','#hsd .dsum',delay=350)
    step('guide-detail-hand','#hsd .dsum')
    tap('#sh_set .shx')
    frame('reset-query','#hcnt [data-hfc]')
    tap('#hcnt [data-hfc]')
    tap('#hfb')
    tap('#hscope [data-hfs=gf]')
    frame('scope','#hscope [data-hfs=gf]','#hfg')
    tap('#hfg')
    fill('#hq','こはく')
    frame('grandfather','#hq')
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
    tap('#hfb')
    position('#hscope',150)
    frame('alloff','[data-all-off]')
    tap('[data-all-off]')

if __name__=='__main__':
    s,url=serve(ROOT)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        page=browser.new_page(viewport=dict(width=390,height=844),device_scale_factor=2,locale='ja-JP',is_mobile=True,has_touch=True,reduced_motion='reduce')
        page.set_default_timeout(15000)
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
