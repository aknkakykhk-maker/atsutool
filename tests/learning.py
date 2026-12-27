"""Face suggestions on the 34 shipped icons, and real edit/save/reload UI. All samples are fictional."""
import argparse
import json
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright, expect
from recognition import ROOT, site, start


BENCH = """async () => {
 const r=recHarness;
 const names=Object.keys(r.IC).filter(n=>n!=='レア等');
 const library=names.map((n,i)=>({id:'u'+i,n,ic:[r.IC[n]],sp:[n],sub:[names[(i+1)%names.length]],m:[{n}]}));
 const icons=await Promise.all(names.map(async n=>{const i=new Image();i.src=r.IC[n];await i.decode();return i}));
 function changed(i,scale,dx,dy,brightness,jpg){
  const c=document.createElement('canvas');c.width=c.height=64;
  const g=c.getContext('2d');g.fillStyle='#efe6b4';g.fillRect(0,0,64,64);
  const w=64*scale;
  g.filter='brightness('+brightness+')';g.drawImage(i,32-w/2+dx,32-w/2+dy,w,w);
  return c.toDataURL('image/jpeg',jpg)
 }
 const variants={jpeg:[1,0,0,1,.70],bright:[1.04,-3,3,1.13,.84],small:[.80,1,-4,.85,.73],
  zoom:[1.28,5,-8,.92,.79]};
 const tables={};
 for(const [key,args] of Object.entries(variants)){
  r.setLibrary(library);
  const now=performance.now();
  const counts={top:0,wrong:0,none:0,otherChoices:0,unsafeAuto:0};
  for(let j=0;j<icons.length;j++){
   const q=r.faceQuery(changed(icons[j],...args));await q.ready;
   const correct=x=>x.sp===names[j]&&x.sub===names[(j+1)%names.length];
   if(!q.choices.length)counts.none++;
   else if(correct(q.choices[0]))counts.top++;
   else counts.wrong++;
   counts.otherChoices+=q.choices.filter(x=>!correct(x)).length;
   if(q.auto&&!correct(q.auto))counts.unsafeAuto++
  }
  // Remove the correct example. Even a very similar neighbor must not auto-fill.
  counts.absentShown=0;counts.absentAuto=0;
  for(let j=0;j<icons.length;j++){
   r.setLibrary(library.filter((_,i)=>i!==j));
   const q=r.faceQuery(changed(icons[j],...args));await q.ready;
   if(q.choices.length)counts.absentShown++;
   if(q.auto)counts.absentAuto++
  }
  tables[key]=counts
 }
 // Never pick between two identical pictures that have different saved labels.
 r.setLibrary([library[0],{...library[1],ic:library[0].ic}]);
 const conflict=r.faceQuery(library[0].ic[0]);await conflict.ready;
 const conflictLabels=conflict.choices.map(x=>x.sp);
 r.setLibrary([library[1]]);
 const corrected=r.faceQuery(library[0].ic[0]);await corrected.ready;
 r.setLibrary([]);
 return {n:names.length,tables,conflict:conflictLabels,unsafe:!!conflict.auto,
  stale:corrected.choices.some(x=>x.sp===names[0]),deleted:!!r.faceQuery(library[0].ic[0])}
}"""


def bench(page, current):
    result = page.evaluate(BENCH)
    print('current' if current else 'baseline', json.dumps(result, ensure_ascii=False), flush=True)
    assert result['n'] == 34 and len(result['conflict']) == 2
    assert not any(result[k] for k in ['unsafe', 'stale', 'deleted'])
    assert not any(r['unsafeAuto'] for r in result['tables'].values())
    if current:
        assert all(v['top']==34 and not v['absentAuto'] for v in result['tables'].values())
    return result['tables']


def ui(page, width, output):
    page.set_viewport_size({'width': width, 'height': {320:568,390:844,430:932}[width]})
    page.evaluate("""()=>{
        const {IC}=recHarness;
        const units=[
            {id:'ex1',n:'対戦用',sp:['ハム','ザン','ライガー'],sub:['ドラゴン','ハム','ニャー'],
             ic:[IC.ハム,IC.ザン,IC.ライガー],m:[{n:'ひなた'},{n:'風のこ'},{n:'あお'}]},
            {id:'ex2',n:'地形用',sp:['モッチー','',''],ic:[IC.モッチー,IC.ゴーレム,IC.ニャー],
             m:[{n:'もも'},{n:'石のすけ'},{n:'こねこ'}]}];
        localStorage.setItem('lmf_hiden_v1',JSON.stringify(units.map(recHarness.hnorm)));
        history.replaceState(null,'','#list');
    }""")
    def refresh():
        page.reload()
        start(page)
        page.locator('#hl [data-hopen]').first.wait_for()
    def take(name):
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        if output and width == 390:
            output.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=output / f'{name}.png',animations='disabled')
    refresh()
    page.locator('[data-facebulk]').click()
    title=page.locator('.faceLibrary summary')
    expect(title).to_contain_text('4体')
    take('face-bulk')
    title.click()
    rows=page.locator('[data-learnlist] [data-hedit]')
    expect(rows).to_have_count(4)
    take('face-library')
    page.locator('[data-learnfilter]').fill('ヒナタ')
    expect(rows).to_have_count(1)
    rows.click()
    page.locator('#hed [data-hsp="0"]').click()
    page.locator('#speciesGrid [data-kind="ディノ"]').click()
    page.locator('[data-hsave]').click()
    page.wait_for_function("recHarness.library()[0].sp[0]==='ディノ'")
    refresh()
    def lookup():
        return page.evaluate('()=>recTest.candidates(recHarness.IC.ハム)')
    assert lookup()['choices']==[['ディノ','ドラゴン']],lookup()
    page.locator('[data-facebulk]').click()
    title.click()
    rows.first.click()
    page.locator('#hed [data-hsp="0"]').click()
    page.locator('#speciesGrid [data-kind=""]').click()
    page.locator('[data-hsave]').click()
    page.wait_for_function("!recHarness.library()[0].sp[0]")
    refresh()
    assert not lookup()['choices'],lookup()
    page.locator('[data-facebulk]').click()
    expect(title).to_contain_text('3体')
    print('edit, reload, remove example',width,'OK',flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--only',choices=['ui','bench'])
    args=parser.parse_args()
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=shutil.which('chromium'))
        if args.only!='ui':
            if args.baseline:
                with site(browser,args.baseline) as p:
                    bench(p,False)
            with site(browser,ROOT) as p:
                bench(p,True)
        if args.only!='bench':
            for width in (320,390,430):
                with site(browser,ROOT) as p:
                    ui(p,width,args.out)
        browser.close()


if __name__=='__main__':
    main()
