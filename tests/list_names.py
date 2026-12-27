"""Synthetic list name bands and two-page joins. Run python tests/list_names.py [--webkit]."""
import argparse
import shutil
import tempfile
from pathlib import Path

import recognition as rec
from playwright.sync_api import sync_playwright


CHECKS = r"""async () => {
 const {headCanvas,ocrInit}=testBands,{SHOT,joinShots}=recHarness,worker=await ocrInit();
 const read=async (printed,first,second)=>{
  const c=document.createElement('canvas');c.width=36*printed.length+20;c.height=36;
  const ctx=c.getContext('2d');ctx.fillStyle='#593315';ctx.fillRect(0,0,c.width,c.height);
  ctx.font='900 28px "Hiragino Sans","Noto Sans CJK JP",sans-serif';ctx.fillStyle='white';
  [...printed].forEach((ch,i)=>ctx.fillText(ch,10+36*i,28));
  const cv=headCanvas(c,0,0,c.width,c.height);
  // Fix the independent OCR votes. Character counts and letter shapes come from actual pixels.
  const saved=worker.recognize;
  let i=0;
  worker.recognize=async()=>({data:++i<=2?{text:first,confidence:72}:{text:second,confidence:66}});
  try {
   const n=await SHOT.ocrName(cv);
   return [n,!!cv.uncertain,cv.readNames];
  } finally {worker.recognize=saved}
 };
 const exact='空のサマー秘伝7',extra='空のサマー一秘伝7';
 const [chosen,check,alts]=await read(exact,extra,exact);
 const results={
   single:chosen===exact&&check&&alts.includes(extra),
   double:(await read(extra,extra,exact))[0]===extra,
   noVote:(await read(exact,extra,extra))[0]===extra,
   suffix:(await read('夏の秘伝8','夏の竹伝8','夏の竹伝8'))[0]==='夏の秘伝8'
 };
 for(const c of '各程税竹穂'){
  const name='夏の'+c+'伝8';
  results[c]=(await read(name,name,name))[0]===name
 }
 const band=i=>btoa(String.fromCharCode(...Array.from({length:768},(_,j)=>(j*i)%223)));
 const member=(n,i)=>({n,raw:n,t:[],fx:[],bm:[],ld:[],dc:[],nb:0,unk:0,headKey:band(i),ic:'same'});
 const base=()=>({m:[member('春',1),member('冬のサマー',2),member('秋',3)]});
 for(const mode of ['join','reverse','digits','latin','manual','power','memberPower','stars','head','noVote','ambiguous']){
  const a=base(),b=base();
  b.partial=true;b.m[0].missing=true;
  const x=a.m[1],y=b.m[1];
  for(const m of [x,y])Object.assign(m,{nb:2,t:['ウィナーズ杯','M-1グランプリ','四大大会完全制覇'],
    fx:[{n:'ライフ',s:2},{n:'近距離適性',s:3}]});
  y.raw=y.n='冬のサマ一'; y.readNames=[x.raw,y.raw];
  if(mode==='digits'||mode==='latin'){
   x.n=x.raw+=mode==='digits'?'3':'X';y.n=y.raw+=mode==='digits'?'4':'Y';
   y.readNames=[x.raw,y.raw]
  }
  if(mode==='manual'){y.nT=true;y.raw=x.raw}
  if(mode==='power'){a.pw='12345';b.pw='12346'}
  if(mode==='memberPower'){x.mpw='23456';y.mpw='23457'}
  if(mode==='stars')y.fx[0].s++;
  if(mode==='head')b.m[2].headKey=band(7);
  if(mode==='noVote')y.readNames=[];
  const items=mode==='ambiguous'?[a,JSON.parse(JSON.stringify(a)),b]:mode==='reverse'?[b,a]:[a,b];
  const out=await joinShots(null,items);
  results['family-'+mode]=['join','reverse'].includes(mode)?
    out.length===1&&!!out[0].m[1].snap&&out[0].m[1].readNames.includes(y.raw):
    out.length===items.length&&out.at(-1).joinPending
 }
 return results
}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--webkit', action='store_true')
    args = parser.parse_args()
    rec.HARNESS = rec.HARNESS.replace('SHOT, runShots,', 'SHOT, runShots, joinShots,')
    with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
        root = Path(tmp)
        for directory in ('ocr', 'assets', 'portraits'):
            shutil.copytree(rec.ROOT / directory, root / directory)
        marker = 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
        html = (rec.ROOT / 'index.html').read_text()
        assert html.count(marker) == 1
        (root / 'index.html').write_text(html.replace(marker, 'window.testBands={headCanvas,ocrInit};' + marker))
        browser = pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.webkit else pw.chromium.launch(executable_path=shutil.which('chromium'))
        with rec.site(browser, root) as page:
            result = page.evaluate(CHECKS)
            assert all(result.values()), result
            print(len(result), 'synthetic name and continuation checks passed')
        browser.close()


if __name__ == '__main__':
    main()
