"""Offline timing for the initial reference view and changes in the four lanes.

Measured from DOM click to a synchronous read of the visible layout. The
numbers do not include the device touch interval, network requests or paint.
"""
import argparse, csv, json, shutil, statistics
from pathlib import Path
from playwright.sync_api import sync_playwright
from compatibility import ROOT, URL, local_page

def run(browser,root,width,height,old):
    page,errors=local_page(browser,root,width,height,scale=2)
    page.goto(URL+'#home')
    # V12q と V12r は比較元でも家系の4列が開く。枠を替える操作も両方で計測する。
    if old and (root / 'version.json').is_file():
        old = json.loads((root / 'version.json').read_text())['version'] not in ('v12-20261229q', 'v12-20261229r')
    result=page.evaluate("""async old=>{
      await document.fonts.ready;
      const tap=(sel,check)=>{
        const el=document.querySelector(sel),t=performance.now();
        el.click();
        if(!(document.querySelector(check)?.getBoundingClientRect().height>0))throw new Error(check);
        return performance.now()-t
      };
      await new Promise(done=>requestAnimationFrame(done));
      const first=tap('#nav [data-tab=ref]',old?'#mx td:last-child':'#kinp2 button:last-child');
      const row={open_ms:first};
      if(!old){
        row.change_g1_ms=tap('[data-kin-slot=g1][aria-pressed=false]','#kinp2 button:last-child');
        row.change_p1_ms=tap('[data-kin-slot=p1][aria-pressed=false]','#kinp2 button:last-child');
      }
      return row;
    }""",old)
    assert not errors,errors
    page.close()
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('before',type=Path)
    p.add_argument('--out',required=True,type=Path)
    args=p.parse_args()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which('chromium'))
        rows=[]
        for w,h in [(320,568),(390,844),(430,932)]:
            for run_id in range(9):
                for old in ([True,False] if run_id%2==0 else [False,True]):
                    values=run(b,args.before.resolve() if old else ROOT,w,h,old)
                    rows.append(dict(width=w,iteration=run_id+1,version='before' if old else 'after',
                                     **{k:round(v,2) for k,v in values.items() if k.endswith('_ms')}))
            for version in ['before','after']:
                rr=[r for r in rows if r['width']==w and r['version']==version]
                print(w,version,{k:statistics.median(r[k] for r in rr) for k in rr[0] if k.endswith('_ms')})
        with args.out.open('w',newline='') as output:
            writer=csv.DictWriter(output,lineterminator=chr(10),fieldnames=['width','iteration','version','open_ms','change_g1_ms','change_p1_ms'])
            writer.writeheader()
            writer.writerows(rows)
        b.close()
