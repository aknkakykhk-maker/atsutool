"""First-row overlap guards. Artificial masks, no screenshots or saved user data."""
import shutil

from playwright.sync_api import sync_playwright
import recognition as rec


PROBE = r"""
window.exerciseFront=()=>{
 const mark=(n=0)=>btoa(String.fromCharCode(...Array.from({length:768},(_,j)=>j%2?14+n:226-n)));
 const stamp=(gap=false)=>'1:2.5:'+btoa(String.fromCharCode(...Array.from({length:1200},
   (_,i)=>gap&&i%60>=53&&i%60<=55?255:i%3?184:27)));
 const known='近距離技（赤）',ability='丈夫さ',terrain='雪山適性';
 const make=(missing=false)=>{
  const fx=[{n:ability,s:2},{n:terrain,s:3},{n:known,s:1}].slice(0,missing?2:3);
  const root={raw:'そら',headKey:mark()};
  const keys=['能力|'+ability,'地形|'+terrain,missing?'pending-1':'技|'+known];
  const member={raw:'あさ',headKey:mark(),faceKey:mark(8),mpw:'23788',fx,
   pk:{[keys[2]]:printKeep(stamp())},rvCardOrder:keys};
  const row=[{k:'能力',n:ability,s:2,ink:mark(1)},{k:'地形',n:terrain,s:3,ink:mark(2)},
   {k:'技',n:missing?'':known,s:1,outside:missing,ink:mark(3)}];
  frontReads.set(member,row);
  return {sourceKind:'detail',pw:'36321',m:[root,member],statusKey:mark(),
    statRows:{width:720,ink:mark().repeat(8)}}
 };
 const cases={
  clean:null,
  wrongRole:q=>q.role=2,
  unknownRole:q=>q.role=null,
  star:q=>q.s=2,
  noStar:q=>q.s=0,
  sameColourDifferentRange:q=>q.guess='中距問技(赤)',
  changedColour:q=>q.guess='近距問技(白)',
  edit:q=>q.edit=true,
  conflict:q=>q.disputed=true,
  notFirst:q=>q.options.unshift('中距離技（赤）'),
  otherKind:q=>q.k='その他',
  noCrop:q=>q.cut='',
  localChange:q=>q.print=stamp(true),
  noPrint:q=>q.print='',
  wrongPosition:q=>q.position='pending-2',
  differentName:(_,a)=>a.m[1].raw='よる',
  handEdited:(_,a)=>a.m[1].edited=true,
  differentOwner:(_,a)=>a.m[1].mpw='23789',
  otherFamily:(_,a)=>a.pw='36322',
  missingHeading:(_,a)=>a.m[1].headKey='',
  missingFace:(_,a)=>a.m[1].faceKey='',
  sameRoleOtherOrder:(_,a)=>a.m[1].rvCardOrder.reverse(),
  differentTitle:(_,a)=>frontReads.get(a.m[1])[0].n='命中',
  adjacentStar:(_,a)=>frontReads.get(a.m[1])[1].s=2,
  noClipping:(_,a)=>frontReads.get(a.m[1])[2].outside=false,
  notRead:(_,a,b)=>frontReads.get(b.m[1])[2].n='',
  mixed:(_,a,b)=>b.m[1].rvCardOrderMixed=true,
  unavailable:(_,a,b)=>frontReads.delete(b.m[1])
 };
 const failures=[];
 for(const [id,mutate] of Object.entries(cases)){
  const a=make(true),b=make(),member=structuredClone(b.m[1]);
  const q={k:'技',role:1,position:'pending-1',guess:'近距問技(赤)',options:[known],print:stamp(),cut:'example',s:1};
  member.rvCardOrder.splice(2,0,'pending-1');
  mutate?.(q,a,b);
  const before=JSON.stringify(member),match=coveredFirstSkill(q,a,b,member);
  if(mutate?(!!match||JSON.stringify(member)!==before):(!match||member.rvCardOrder.length!==3||
       member.rvCardOrder[2]!=='技|'+known))failures.push(id)
 }
 // Use the fully visible source in both directions. An edit or conflicting stars
 // must never take the picture from the other read.
 const key='能力|'+ability,entry=(label,ratio,s=2,edge=false)=>({fx:[{n:ability,s}],pk:{[key]:printKeep('',label,ratio,edge)}});
 const partial=entry('edge',.35),full=entry('full',.40);
 const show=(x,y)=>readCrops.get(mergedPrints(x,y)[key]).src;
 if(show(partial,full)!=='full'||show(full,partial)!=='full')failures.push('full image');
 if(show(partial,entry('other',.40,1))!=='edge'||show({...partial,edited:true},full)!=='edge'||
    readCrops.get(partial.pk[key]).src!=='edge')failures.push('source changed');
 const onEdge=entry('cut',.408,2,true);
 if(show(onEdge,full)!=='full'||show(full,onEdge)!=='full')failures.push('masked stars');
 return {checked:Object.keys(cases).length+6,failures}
};
"""


if __name__ == '__main__':
    rec.HARNESS += PROBE
    with sync_playwright() as pw:
        for engine in ('chromium', 'webkit'):
            browser = pw[engine].launch(**({'executable_path': shutil.which('chromium')} if engine == 'chromium' else {}))
            with rec.site(browser, rec.ROOT, warm=False) as page:
                result = page.evaluate('exerciseFront()')
                print(engine, result)
                assert not result['failures'] and result['checked'] >= 34
            browser.close()
