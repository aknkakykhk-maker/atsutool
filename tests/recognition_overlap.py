"""複数のスクショをまとめるときに、同じ位置の別の秘伝を落とさない。素材は公開ガイドだけ。"""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright

import recognition as rec


CHECK = r"""async () => {
 const r=recHarness;
 const img=new Image();img.src='guide/v9/photo-a.webp';await img.decode();
 const shot=r.SHOT.readShot(img,true);
 await r.SHOT.readLegacyExtras([shot]);
 await r.SHOT.readTournaments([shot],()=>true);
 await r.SHOT.readTraits([shot],()=>true);
 const members=r.SHOT.assemble([shot])[0].m;
 const member=i=>{
  const m=members[i];
  return {t:Object.keys(m?.t||{}),bm:[],ld:[],dc:m?.extra||[],fx:m?.fx||[],pk:m?.pk||{},rvCardOrder:[]}
 };
 const blank=()=>({m:[member(3),member(3),member(3)]});
 const confirmed=blank(),role=1,m=confirmed.m[role]=member(role),cup=m.dc.find(x=>x.k==='大会'&&x.n==='ガブリエル記念');
 if(!cup||!cup.cell)throw Error('公開見本に大会の位置がありません');
 const key=cup.k+'|'+cup.n,print=r.printOf(m,key);
 if(!print)throw Error('題字がありません');
 const stamp=btoa(Array.from({length:768},(_,j)=>String.fromCharCode(j%255)).join(''));
 cup.stamp=stamp;
 const pending=(change={})=>{
  const s=blank(),p={legacy:true,role,k:cup.k,s:cup.s,guess:cup.n,options:[cup.n],cell:cup.cell,
    print,stamp,position:'unknown',...change};
  s.pendingDetail=[p];s.m[p.role??0].rvCardOrder.push(p.position);return s
 };
 const tests={};
 for(const [k,change] of Object.entries({
    same:{},otherRole:{role:2},unknownRole:{role:null},edit:{edit:{n:'手で訂正'}},
    less:{s:0},stars:{s:cup.s+1},missingMark:{guess:'カブリエル記念'},small:{guess:'ガフリエル記念'},
    suffix:{guess:'ガブリエル記録'},different:{guess:'ミカエル記念'},unreliable:{disputed:true},
    unknown:{guess:'',options:[]},unseen:{stamp:'',print:''},differentCell:{cell:[cup.cell[0],cup.cell[1]+.4]}
 })){
  tests[k]=true;
  for(const pair of [[confirmed,pending(change)],[pending(change),confirmed]]){
   const before=JSON.stringify(pair),s=await r.combineShot(...pair);
   tests[k]&&=s.pendingDetail.length===(k==='same'?0:1)&&s.m[role].t.includes(cup.n)&&
      JSON.stringify(pair)===before;
  }
 }
 const p=pending({position:'another'}),duplicate=await r.combineShot(pending(),p);
 tests.twice=duplicate.pendingDetail.length===1&&duplicate.m[role].rvCardOrder.join()==='unknown';
 tests.pendingMark=(await r.combineShot(pending(),pending({guess:'ガブリエル記録'}))).pendingDetail.length===2;
 tests.pendingStar=(await r.combineShot(pending(),pending({s:cup.s+1}))).pendingDetail.length===2;
 return tests
}"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    parser.add_argument('--site', type=Path, default=rec.ROOT)
    args = parser.parse_args()
    rec.HARNESS = rec.HARNESS.replace('SHOT, runShots,', 'SHOT, runShots, combineShot, printOf,')
    with sync_playwright() as pw:
        browser = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine == 'webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        with rec.site(browser, args.site.resolve(), mobile=True) as page:
            checks = page.evaluate(CHECK)
            assert all(checks.values()), [key for key, ok in checks.items() if not ok]
            print(args.engine, len(checks), 'checks OK')
        browser.close()
