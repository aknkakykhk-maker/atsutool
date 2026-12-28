"""Hand-drawn digit rows and mock OCR exercise the high-resolution parent path."""
from pathlib import Path
import shutil
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
CHECK = r"""
async () => {
 const powerLine=image=>image;
 let replies=[],sizes=[];
 const worker={recognize:async cv=>{
  sizes.push(cv.height-36);
  return {data:{text:replies.shift(),confidence:90}}
 }};
 /*IMPLEMENTATION*/
 async function test(mode=''){
  const word=mode==='regular'?'22020':mode==='edge'?'12020':'21020';
  const w=204,h=60,top=15,low=29,high=225,ink=new Uint8Array(w*h).fill(low);
  const image={w,h,ink,top,bottom:44,low,high},rows=[];
  for(let i=0;i<word.length;i++){
   const left=17+29*i+(i>=2?12:0),n=word[i],width=n==='1'?12:24;
   const x0=left+(n==='1'?4:0);
   for(let y=0;y<30;y++)for(let x=0;x<width;x++){
    let lit=y<6||y>=24||n!=='0'&&y>=12&&y<18||
      x<6&&(n!=='2'||y>=15)||x>=18&&(n!=='2'||y<15);
    if(n==='1'){
     lit=y<6||x>=6;
     if(mode==='stick'&&x<6||mode==='break'&&y===18||mode==='chip'&&y===14&&x===9)lit=false;
     if(mode==='foot'&&y>26)lit=true
    }
    if(lit)ink[(y+top)*w+x0+x]=high
   }
   const rank=n==='1'?[['3',mode==='conflict'?.82:.38],['7',.23]]:[[n,.72],['7',.26]];
   rows.push({x:x0+(width-1)/2,w:width,h:30,rank})
  }
  if(mode==='skew')rows[0].x-=7;
  if(mode==='faint')image.high=125;
  const frames=Array.from({length:4},()=>({rows}));
  const votes=new Map([[word,{n:6,marked:mode==='comma'?2:6,confidence:55,clear:1}]]);
  if(mode==='other')votes.set('24020',{n:1,confidence:82});
  sizes=[];replies=[word,mode==='mismatch'?'24020':word,word];
  return [await projectedPower(image,frames,word.length,votes),sizes]
 }
 // A 4-digit row and a row missing its leading digit have the same number
 // of strokes. Shift the entire intact line too, to allow normal misalignment.
 function geometry(n,shift,hide){
  const w=204,h=60,low=28,high=222,top=14,ink=new Uint8Array(w*h).fill(low);
  const step=30,left=Math.round(w*.484+step*(shift-(n-1+.42)/2));
  function tile(x,y,width,height){
   for(let z=y;z<y+height;z++)ink.fill(high,z*w+x,z*w+x+width)
  }
  const comma=left+step*(n-3)-9;
  tile(comma-3,top+23,6,10);
  for(let i=hide?1:0;i<n;i++){
   const x=left+i*step+(i<n-3?0:12);
   tile(x-11,top,22,30)
  }
  return powerLayout({w,h,ink,low,high,top,bottom:top+29})
 }
 const result={layout:[geometry(4,0,false),geometry(4,.25,false),
                       geometry(5,-.1,false),geometry(5,-.1,true)]};
 for(const key of ['clean','regular','stick','break','chip','foot','edge',
                  'conflict','other','faint','comma','skew','mismatch']){
  result[key]=await test(key)
 }
 return result
}
"""

if __name__ == '__main__':
    source = (ROOT / 'index.html').read_text()
    code = source[source.index(' function digitCorr('):source.index(' async function ancestorPower(')]
    code += source[source.index('function powerParts('):source.index('function powerPrint(')]
    code += source[source.index('function powerLayout('):source.index('function printConsensus(')]
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=shutil.which('chromium'))
        result = browser.new_page().evaluate(CHECK.replace('/*IMPLEMENTATION*/', code))
        browser.close()
    print(result)
    layouts = result.pop('layout')
    assert [row['places'] for row in layouts] == [4, 4, 5, 0]
    assert [row['missing'] for row in layouts] == [False, False, False, True]
    assert result.pop('clean') == ['21020', [36, 32, 48]]
    assert result.pop('regular') == ['22020', [36, 32, 48]]
    assert result.pop('mismatch') == ['', [36, 32]]
    assert all(value == ['', []] for value in result.values())
