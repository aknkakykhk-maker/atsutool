"""A tiny, unrecognised power stays a suggestion, with a source crop.

Seven-segment test drawings are generated here. No real photos or learned labels.
The ordinary OCR path is stubbed as uncertain to isolate the new suggestion path.
"""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHECK = r"""
async () => {
 const k=.70,W=Math.round(710*k),H=180,word='69080';
 let to=150,photo;
 const worker=null,spans=()=>[],crop=()=>photo,cutOut=src=>src===photo?'source':'';
 const power=async()=>({pw:'',pwi:'source',powerOptions:[],uncertainPower:true});
 /*IMPLEMENTATION*/
 function draw(text,damage=''){
  const width=Math.round(43*k),height=Math.round(13*k),data=new Uint8ClampedArray(4*width*height);
  for(let py=0;py<height;py++)for(let px=0;px<width;px++){
   let lit=0;
   for(let j=0;j<8;j++)for(let i=0;i<8;i++){
    const u=(((px+(i+.5)/8)-width/2)/k+.3)/6.6,v=((py+(j+.5)/8)-height/2)/k;
    const x=(u-Math.round(u))*6.6,n=text[Math.round(u)+Math.floor(text.length/2)];
    if(n==null||Math.abs(x)>2.6||Math.abs(v)>3.1)continue;
    if(damage==='missing'&&Math.abs(u)<.5||damage==='split'&&Math.abs(v)<.85||damage==='edge'&&u>1.8)continue;
    if(v<-1.7&&'02356789'.includes(n)||v>1.7&&'0235689'.includes(n)||
       Math.abs(v)<.68&&'2345689'.includes(n)||x>1.25&&(v<0?'01234789':'013456789').includes(n)||
       x< -1.25&&(v<0?'045689':'0268').includes(n))lit++;
   }
   const q=4*(py*width+px);
   data[q]=data[q+1]=data[q+2]=57+lit*(damage==='pale'?0.8:2.9);data[q+3]=255
  }
  return {width,height,getContext:()=>({getImageData:()=>({data})})}
 }
 async function read(damage,edge=150){
  to=edge;photo=draw(word,damage);
  const data=photo.getContext('2d').getImageData().data,original=data.slice();
  const old=tinyDigits(photo),hint=tinyPowerHints(photo),v=await ancestorPower(100);
  if(!original.every((n,i)=>n===data[i]))throw Error('original changed');
  return {prior:old?.options||[],hint:hint?.options||[],...v}
 }
 const cases={clean:await read(),hidden:await read('',102)};
 for(const mask of ['missing','edge','split','pale'])cases[mask]=await read(mask);
 return cases
}
"""

if __name__ == '__main__':
    source = (ROOT / 'index.html').read_text()
    code = source[source.index(' function tinyDigits('):source.index(' function digitRole(')]
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=shutil.which('chromium'))
        results = b.new_page().evaluate(CHECK.replace('/*IMPLEMENTATION*/', code))
        b.close()
    assert all(not v['pw'] and v['uncertainPower'] for v in results.values()), results
    clean = results.pop('clean')
    assert not clean['prior'] and clean['powerOptions'][0] == '69080' and clean['pwi'] == 'source'
    assert not results.pop('hidden').get('powerOptions')
    assert all(not row['hint'] for row in results.values()), results
    print('Suggestion retained with source. Hidden or damaged labels not inferred.')
