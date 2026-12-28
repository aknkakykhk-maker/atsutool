"""Exercise the extra approval gate for tiny powers without any player data.

A generated segmented number and a controlled OCR reply isolate the decision from
local fonts and OCR versions. These are safety checks, not an OCR accuracy score.
"""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHECK = r"""
async () => {
 const k=1,word='23595',other='28595';
 let calls=0,answers=[];
 const worker={recognize:async cv=>{
  const ctx=cv.getContext('2d'),data=ctx.getImageData(0,0,cv.width,cv.height).data;
  if(!data.some(v=>v<100))throw Error('empty OCR input');
  const [text,confidence]=answers[calls++];
  return {data:{text,confidence}}
 }};
 /*IMPLEMENTATION*/
 // A separate, square-cornered seven-segment drawing. Downsample before reading.
 function draw(text,damage){
  const make=(width,height)=>Object.assign(document.createElement('canvas'),{width,height});
  const src=make(43*8,13*8),g=src.getContext('2d');
  g.fillStyle='#181818';g.fillRect(0,0,src.width,src.height);
  g.scale(8,8);g.translate(21.61,6.59);
  g.fillStyle='#fff';
  for(let j=0;j<text.length;j++){
   const x=6.5*(j-2),c=text[j];
   if('02356789'.includes(c))g.fillRect(x-2.45,-3,4.9,1.37);
   if('01234789'.includes(c))g.fillRect(x+.95,-2.96,1.53,3.10);
   if('013456789'.includes(c))g.fillRect(x+.95,-.2,1.53,3.2);
   if('0235689'.includes(c))g.fillRect(x-2.45,1.66,4.9,1.34);
   if('0268'.includes(c))g.fillRect(x-2.45,-.2,1.55,3.2);
   if('045689'.includes(c))g.fillRect(x-2.45,-2.96,1.55,3.05);
   if('2345689'.includes(c))g.fillRect(x-2.4,-.58,4.8,1.15)
  }
  if(damage){g.fillStyle='#181818';g.fillRect(...damage)}
  const cv=make(43,13),ctx=cv.getContext('2d');
  ctx.imageSmoothingQuality='high';ctx.drawImage(src,0,0,43,13);
  return cv
 }
 const good=[word,90],weak=[word,40],conflict=[other,95];
 async function read({ocr=[good,good,good],damage=null,prior=[],force=null}={}){
  const src=draw(word,damage),check={},shape=tinyDigits(src,check);
  calls=0;answers=ocr;
  if(force&&shape)shape.options[0]=force;
  const r=await tinyPowerAdaptive(src,shape,check,{powerOptions:prior,pwi:'source'});
  return [r?.pw||'',calls,r?.pwi||'',r?.uncertainPower]
 }
 return {
  confirmed:await read(),weak:await read({ocr:[good,weak,good]}),
  doubt:await read({ocr:[good,[word,75],[word,79]]}),
  conflict:await read({ocr:[good,good,conflict]}),prior:await read({prior:[other]}),
  wrongShape:await read({force:other,ocr:[conflict,conflict,conflict]}),
  missing:await read({damage:[-3,-4,6,8]}),edge:await read({damage:[12,-4,6,8]}),
  clipped:await read({damage:[-20,1,40,3]})
 }
}
"""
if __name__ == '__main__':
    source = (ROOT / 'index.html').read_text()
    code = source[source.index(' function tinyDigits('):source.index(' async function ancestorPower(')]
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=shutil.which('chromium'))
        results = b.new_page().evaluate(CHECK.replace('/*IMPLEMENTATION*/', code))
        b.close()
    print(results)
    assert results.pop('confirmed') == ['23595', 3, 'source', False]
    assert all(not row[0] for row in results.values())
    assert results['wrongShape'][1] == results['prior'][1] == 0
