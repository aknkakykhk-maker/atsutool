"""Compare the integrated affinity UI before/after rendering changes in memory.

The reference should be the same UI without the speed patch. To check against
1919529's original mathematical constants use compatibility.py instead.
"""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright
from compatibility import ROOT, URL, local_page
from score_rules import matching

SNAPSHOTS = """() => {
 const {M,S,render}=testAffinity;
 const get=id=>document.getElementById(id);
 const baseline=structuredClone(S), snapshots={};
 const slots=['p1','p2','g1','g2','g3','g4'];
 function capture(id,config={},search=''){
  Object.assign(S,config);
  render();
  const root=!get('pkid').hidden?get('pkid'):!get('pick').hidden?get('pick'):null;
  const el=root?.querySelector('[data-aff-find]');
  if(el){
   el.value=search;
   el.dispatchEvent(new CompositionEvent('compositionend',{bubbles:true}));
   el.dispatchEvent(new Event('input',{bubbles:true}));
  }
  const boxes=!root?[]:root.id==='pkid'?[get('lc')]:
   Array.from(get('rail').querySelectorAll('.col')).filter(c=>!c.hidden&&
      (!get('rail').classList.contains('one')||c.classList.contains('act')));
  // The secondary reverse column now reports the complete pre-bonus score,
  // covered independently by inventory_rank.py. Compare all final scores,
  // marks and candidate order, omitting only that changed description.
  function content(el){
   if(!el.matches('[data-rvc]')&&!el.querySelector('[data-rvc]'))return el.textContent;
   const copy=el.cloneNode(true);
   copy.querySelectorAll('[data-rvc] .s').forEach(x=>x.remove());
   return copy.textContent
  }
  snapshots[id]={
   state:JSON.parse(localStorage.getItem('lmf_aisho_v1')),
   heading:get('hd').textContent, summary:root?.querySelector('.affFindStatus')?.textContent,
   columns:boxes.map(box=>[box.id,content(box),Array.from(box.querySelectorAll('button,.r.info'),
      r=>[Array.from(r.classList).sort(),{...r.dataset},r.getAttribute('aria-pressed'),content(r),
         Array.from(r.querySelectorAll('[data-emblem]'),m=>[m.dataset.emblem,m.getAttribute('aria-label')])])]),
   result:get('pres').hidden?'':get('pres').textContent,
   detail:S.ed?get('edp').textContent:''
  }
 }
 function reset(config){
  Object.assign(S,structuredClone(baseline),{step:2,act:'p1',cols:false,view:'plan',rev:false,
   c:'ドラゴン',lk:{},sub:{},ov:{},ex:[],ownOn:false,infoOn:true},config);
 }
 for(const name of M){
  reset({c:name});
  capture('parent-'+name);
  capture('kid-'+name,{step:1},'ざん、どらごん')
 }
 for(const [i,options] of [
  {},
  {p1:'ハム',p2:'ガリ',g1:'ザン',lk:{p1:true,p2:true,g1:true},subMode:'same',
    sub:{c:'ドラゴン',p1:'ザン',g3:'ピクシー'},ov:{'ハム>ガリ':5.25},diff:true},
  {p2:'ザン',g3:'ガリ',lk:{p2:true,g3:true},gm2:'same',ex:['ハム','ディノ'],
    subMode:'ピクシー',sub:{p1:'same',p2:'ガリ'},srt:'kid',mk1:'○',mk2:'○',gmin:'25'},
  {ownOn:true,own:['ガリ','ザン','ゴーレム'],ownScope:'all',ov:{'ガリ>ザン':10.25}},
  {ex:[...M],exs:'all'}
 ].entries()){
  reset(options);
  const snap=(id,config,search)=>capture(i+'-'+id,config,search);
  snap('kid',{step:1},'ｻﾞﾝ、どらごん');
  for(const act of slots)snap('slot-'+act,{step:2,act});
  snap('cols',{cols:true},'ざん');
  snap('miss',{},'見つからない');
  snap('clear',{});
  snap('all',{step:3,cols:false,lk:Object.fromEntries(slots.map(k=>[k,true]))});
  snap('edit',{ed:'p2'});
  reset({...options,c:'',rev:true,step:1});
  for(const act of slots)snap('reverse-'+act,{act});
  snap('reverse-cols',{cols:true});
  snap('rank',{step:2});
  snap('rank-search',{cols:false},'ざん');
  snap('rank-override',{ov:{'ガリ>ザン':54.25},sub:{p1:'ガリ',p2:'same'}});
  snap('rank-filter',{mk1:'◎',gmin:'20'});
 }
 return snapshots
}"""


def verify_lazy_rows(browser, root):
    page, errors = local_page(browser, root)
    page.goto(URL + '#plan')
    assert page.locator('#lc [data-c]').count() == 34
    assert page.locator('#rail .r, #fx [data-ex]').count() == 0
    page.locator('#lc [data-c=ドラゴン]').click()
    assert page.locator('#rail .r').count() == 34
    page.locator('#ph [data-pickset]').click()
    page.locator('#ph [data-sheet=flt]').click()
    assert page.locator('#fx [data-ex]').count() == 34
    assert not errors, errors
    page.close()
    print('PASS no hidden reverse rows on child selection, one parent column, filters available on open')


def collect(browser, root):
    page, errors = local_page(browser, root, instrument=True)
    page.goto(URL + '#plan')
    samples = page.evaluate(SNAPSHOTS)
    assert not errors, errors
    page.close()
    return samples


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('reference', type=Path)
    parser.add_argument('--after', type=Path, default=ROOT)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    args = parser.parse_args()
    with matching(args.after.resolve(), args.reference) as after, sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        expected = collect(browser, args.reference.resolve())
        actual = collect(browser, after)
        verify_lazy_rows(browser, args.after.resolve())
        browser.close()
    assert expected.keys() == actual.keys()
    for key, fields in expected.items():
        for field, value in fields.items():
            assert actual[key].get(field) == value, (key, field)
    print(f'PASS {len(actual)} screens: visible order, scores, badges, search, details and persisted state')
