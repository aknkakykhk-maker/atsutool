"""Check selection framing on local, already anonymized examples. No images are saved."""
import argparse
from pathlib import Path
import re
import shutil

from playwright.sync_api import sync_playwright

from recognition import ROOT, site


READ = """async ([name,scale,q,f,left,right,top])=>{
 const {SHOT}=recHarness;
 const src=new Image();
 src.src='guide/guide-game-'+name+'.png';
 await src.decode();
 let image=src;
 if(q){
   const x=Math.max(0,-left),w=src.width-x+Math.min(0,right);
   const W=Math.round(w*scale),H=Math.round(src.height*scale);
   const c=document.createElement('canvas');
   c.width=W+Math.max(0,left)+Math.max(0,right);c.height=H+top;
   const g=c.getContext('2d',{willReadFrequently:true});
   g.fillStyle='#111';g.fillRect(0,0,c.width,c.height);
   g.drawImage(src,x,0,w,src.height,Math.max(0,left),top,W,H);
   const pixels=g.getImageData(0,0,c.width,c.height);
   for(let i=0;i<pixels.data.length;i++)if(i%4!==3)pixels.data[i]*=f;
   g.putImageData(pixels,0,0);
   image=new Image();image.src=c.toDataURL('image/jpeg',q);await image.decode()
 }
 try{
   const found=[];
   for(const s of SHOT.readSlot(image)){
    found.push([s.side,(s.family||[]).filter(Boolean).length,await SHOT.ocrNum(s.canvas)])
   }
   return found
 }finally{SHOT.releaseFrame(image)}
}"""


def check(page):
    controls = ('legacy-first', 'legacy-next', 'detail-first', 'detail-next', 'detail-last', 'detail-overlap')
    variants = {
        'original': [],
        'dim': [1, .78, .72, 33, 65, 37],
        'bright': [1.31, .86, 1.14, 0, 0, 21],
        'pad': [1.5, .91, .90, 150, 135, 220],
        'crop': [1, .96, 1, -50, 0, 0],
    }
    initial, = page.evaluate(READ, ['select'])
    assert initial[:2] == [1, 1] and re.fullmatch(r'\d{5}', initial[2]), 'original'
    for label, args in variants.items():
        if args:
            assert page.evaluate(READ, ['select', *args]) == [initial], label
        for name in controls:
            assert not page.evaluate(READ, [name, *args]), (name, label)
        print('PASS', label, 'selection and', len(controls), 'non-selection controls', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine=='webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        with site(browser, args.root.resolve(), mobile=True) as page:
            check(page)
        browser.close()
