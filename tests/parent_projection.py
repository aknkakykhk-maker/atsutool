"""Safety gates after a parent number is segmented, using a drawn label and mock OCR."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHECK = r"""
async () => {
 const word='20290',other='80290',w=96,h=30;
 const ink=new Uint8Array(w*h).fill(35),rows=[];
 // Square edges and straight segments, distinct from the application's rounded numerals.
 for(let i=0;i<word.length;i++){
  const left=9+15*i+(i>=2?6:0),n=word[i];
  for(let y=0;y<15;y++)for(let x=0;x<12;x++){
   const horizontal=y<3||y>=12||(n!=='0'&&y>=6&&y<9);
   const right=x>=9&&(y<8||n!=='2');
   const leftSide=x<3&&(y<8?n!=='2':n!=='9');
   if(horizontal||right||leftSide)ink[(y+7)*w+left+x]=238
  }
  rows.push({x:left+5.5,w:12,h:15,rank:[[n,.74],['1',.4]]})
 }
 const original={w,h,ink,top:7,bottom:21,low:35,high:238};
 const powerLine=src=>src;
 let calls=0,answers=[],scores=[];
 const worker={recognize:async ()=>({data:{text:answers[calls],confidence:scores[calls++]}})};
 /*IMPLEMENTATION*/
 async function read({votes=[],answer=word,cut=false,conflict=false,amount=4,fourth=''}={}){
  const frames=Array.from({length:amount},()=>({rows:structuredClone(rows)}));
  if(conflict)frames[2].rows[0].rank=[['8',.8],['2',.5]];
  const image=structuredClone(original);
  if(cut)for(let y=0;y<h;y++)image.ink.fill(35,y*w+45,y*w+57);
  answers=[word,word,answer,fourth];calls=0;
  scores=fourth?[75,80,78,88]:[90,90,90];
  return [await projectedPower(image,frames,5,new Map(votes)),calls]
 }
 return {
  confirmed:await read(),again:await read({fourth:word}),changed:await read({fourth:other}),
  weak:await read({amount:2}),missing:await read({cut:true}),
  counter:await read({conflict:true}),different:await read({answer:other}),
  prior:await read({votes:[[other,{n:2,confidence:91}]]})
 }
}
"""
if __name__ == '__main__':
    source = (ROOT / 'index.html').read_text()
    code = source[source.index(' function digitCorr('):source.index(' async function ancestorPower(')]
    with sync_playwright() as pw:
        b = pw.chromium.launch(executable_path=shutil.which('chromium'))
        results = b.new_page().evaluate(CHECK.replace('/*IMPLEMENTATION*/', code))
        b.close()
    print(results)
    assert results.pop('confirmed') == ['20290', 3]
    assert results.pop('different') == ['', 3]
    assert results.pop('again') == ['20290', 4]
    assert results.pop('changed') == ['', 4]
    assert all(row == ['', 0] for row in results.values())
