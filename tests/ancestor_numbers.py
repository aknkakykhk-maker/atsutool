"""Evaluate ancestor-power suggestions in isolation using synthetic tiny labels.

The 5×7 bitmap, rectangular segments and browser fonts are separately drawn here.
A returned list is only a suggestion. The whole-screen path is covered by recognition.py.
"""
import argparse
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
DRAW = r"""
([seed,total])=>{
const read=(k,src)=>{
  /*IMPLEMENTATION*/
  return tinyDigits(src)
}
const shapes=[
    ['01110','11011','11011','11011','11011','11011','01110'],
    ['00110','01110','10110','00110','00110','00110','00110'],
    ['11110','00011','00011','00110','01100','11000','11111'],
    ['11110','00011','00011','01110','00011','00011','11110'],
    ['00011','00111','01111','11011','11111','00011','00011'],
    ['11111','11000','11000','11110','00011','00011','11110'],
    ['01110','11000','11000','11110','11011','11011','01110'],
    ['11111','00011','00110','00110','01100','01100','01100'],
    ['01110','11011','11011','01110','11011','11011','01110'],
    ['01110','11011','11011','01111','00011','00011','01110'],
]
let rng=seed,random=()=>((rng=(Math.imul(rng,1664525)+1013904223)>>>0)/4294967296)
const count={};
const makeCanvas=(width,height)=>Object.assign(document.createElement('canvas'),{width,height});
for(const kind of ['seg','analog','sans','masked','noise','clipped','empty','pale'])for(let i=0;i<total;i++){
 let k=[.7,.8,.9,1,1.1,1.2,1.3,1.5,1.65,1.85,2][i%11]
 let w=Math.round(43*k),h=Math.round(13*k),s=8
 const a=makeCanvas(w*s,h*s),g=a.getContext('2d')
 g.fillStyle='#181818';g.fillRect(0,0,a.width,a.height);
 g.scale(s,s);g.translate(w/2+(random()-.5)*.34,h/2+(random()-.5)*1.15)
 g.scale(k,k); g.fillStyle=kind==='pale'?'#777':'#fff';g.font='bold 8px "Liberation Sans",Arial';g.textAlign='center';g.textBaseline='middle'
 const text=String(Math.round(10000+random()*89999))
 for(let j=0;j<5;j++){
  const x=6.5*(j-2),v=text[j]
  if(kind==='analog'){
    for(let [r,R] of shapes[v].entries())for(let [q,a] of [...R].entries())if(a==='1')g.fillRect(x+q-.5*5,r-3.5,1,1)
  } else if(kind==='sans'){
    g.fillText(v,x,0)
  } else if(kind==='masked'||kind==='empty'){
    if(kind==='masked')g.fillRect(x-2.3,-3,4.6,6)
  } else if(kind==='noise'){
    for(let a=0;a<19;a++)g.fillRect(x+5*random()-2.5,6*random()-3,1.1,1.1)
  } else {
    if('02356789'.includes(v))g.fillRect(x-2.45,-3,4.9,1.37)
    if('01234789'.includes(v))g.fillRect(x+.95,-2.96,1.53,3.10)
    if('013456789'.includes(v))g.fillRect(x+.95,-.2,1.53,3.2)
    if('0235689'.includes(v))g.fillRect(x-2.45,1.66,4.9,1.34)
    if('0268'.includes(v))g.fillRect(x-2.45,-.2,1.55,3.2)
    if('045689'.includes(v))g.fillRect(x-2.45,-2.96,1.55,3.05)
    if('2345689'.includes(v))g.fillRect(x-2.4,-.58,4.8,1.15)
  }
 }
 if(kind==='clipped'){g.fillStyle='#181818';g.fillRect(i%2?-17:13,-5,4,10)}
 const cv=makeCanvas(w,h),p=cv.getContext('2d')
 p.imageSmoothingQuality='high'
 p.drawImage(a,0,0,w,h)
 const result=read(k,cv)
 const outcome=!result?'none':result.options[0]===text?'top':result.options.includes(text)?'inList':'wrong'
 const r=count[kind]??={top:0,inList:0,wrong:0,none:0}
 r[outcome]++
}
return count

}
"""
if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--seed', type=int, default=423794)
    parser.add_argument('--count', type=int, default=150)
    args = parser.parse_args()
    source = (args.root / 'index.html').read_text()
    code = source[source.index(' function tinyDigits('):source.index(' async function ancestorPower(')]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        p = browser.new_page()
        result = p.evaluate(DRAW.replace('/*IMPLEMENTATION*/', code), [args.seed,args.count])
        browser.close()
    for kind, counts in result.items():
        print(kind, counts)
    assert result['seg']['top'] >= .5 * args.count
    for kind in ['masked','noise','empty','pale']:
        assert result[kind]['none']==args.count
