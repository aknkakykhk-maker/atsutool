"""Two-line faction titles and EX training. No player data or network.

python tests/faction_titles.py [--engine webkit] [--samples LOCAL_DIRECTORY]

The default check uses artificial lettering in the existing title_ocr renderer.
The optional check uses the two standalone examples from
https://line-monster-farm-tetteikouryaku.com/ikusei/story-torble.html#hiden
Save hiden-gurasura-1.jpg and hiden-ex-2.jpg outside the repository beforehand.
Neither test is an accuracy estimate for whole families.
"""
import argparse
import base64
from hashlib import sha256
from pathlib import Path
import shutil
import sys

from playwright.sync_api import sync_playwright

import recognition
import title_pairs

ROOT = Path(__file__).resolve().parents[1]
PREFIX = 'トーブルの護り手'
SUFFIXES = ['モングラ', 'グラスラ', 'ロード']
EX = '護り手'
REAL = [
    ('hiden-gurasura-1.jpg', '37ceaf16f8d9acb7585c2b17c1abea7cb1b1abbc4e28a025b2fc9e28c877baae',
     [7, 3, 215, 83], ['陣営', PREFIX+'グラスラ', 1]),
    ('hiden-ex-2.jpg', 'a3cd0c944c23049fbc4c1c0b5495429e2d105b111db04c7d412b5e2c07ab4330',
     [10, 9, 307, 123], ['EXトレ', EX, 2]),
]
# The text classifier sees the correct category. Supply the EX visual label so
# that mistakenly identifying an unknown title as EX cannot go unnoticed.
PROBE = """
window.campAudit=async rows=>{
 const out=[];
 for(const row of rows){
  const im=new Image();im.src=row.data;await im.decode();
  const c=document.createElement('canvas');c.width=im.width;c.height=im.height;
  const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(im,0,0);
  const W=c.width,d=ctx.getImageData(0,0,W,c.height).data,box={x0:0,y0:0,x1:W,y1:row.h};
  const visual=row.category==='gray'?{label:'EX',score:.9}:null;
  const proof=printedTitle(d,W,box,row.category,visual);
  out.push([row.ref,proof?.verifyFaction||proof?.n||'',proof?.hints?.[0]||'']);
 }
 return out
};
"""
SINGLE = """
async ([src,box])=>{
 const r=window.recHarness;
 await window.__SHOT.ready();await r.SHOT.warm();
 const pic=new Image();pic.src=src;await pic.decode();
 const W=pic.naturalWidth,H=pic.naturalHeight,c=document.createElement('canvas');
 c.width=W;c.height=H;
 const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(pic,0,0);
 const d=ctx.getImageData(0,0,W,H).data,[x0,y0,x1,y1]=box;
 const [a]=await r.SHOT.readDetailCards({frame:{c,d,W,H},cards:[{role:0,x0,y0,x1,y1}]});
 return [a.k,a.n,a.s,!!a.cut,a.options[0]];
}
"""


class Instrumented:
    def __str__(self):
        return str(ROOT)

    def __truediv__(self, name):
        assert name == 'index.html'
        return self

    def read_text(self):
        raw = (ROOT/'index.html').read_text()
        marker = 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
        assert raw.count(marker) == 1
        return raw.replace(marker, PROBE + marker)


def artificial(page, lib):
    variants = {'陣営': [], 'gray': [EX, '護り毛', '護り牛', '語り手', '守り手', '護り千', '護り平', '謹り手']}
    for suffix in SUFFIXES:
        for base in (PREFIX, 'トーフルの護り手', 'ドーブルの護り手', 'トープルの護り手',
                     'トーブルの語り手', 'トーブルの守り手', 'トーブルの護り毛'):
            variants['陣営'].append(base+'\n'+suffix)
    for suffix in ['モンクラ', 'モンダラ', 'モソグラ', 'クラスラ', 'グラズラ', 'ダラスラ', 'ロート', 'ローモ']:
        variants['陣営'].append(PREFIX+'\n'+suffix)
    targets = {PREFIX+k for k in SUFFIXES} | {EX}
    styles = [(1, .95, 700, 18, 0), (.84, .84, 900, 18, 1), *lib['variations'](5146)]
    held = confirmed = 0
    hints = set()
    for i, style in enumerate(styles):
        rows = page.evaluate(lib['RENDER'], [variants, lib['COLORS'], style])
        results = page.evaluate('rows=>campAudit(rows)', rows)
        assert len(results) == sum(map(len, variants.values()))
        for ref, got, hint in results:
            assert not got or got == ref, (i, ref, got)
            if ref not in targets:
                held += 1
            else:
                confirmed += bool(got)
                if hint == ref:
                    hints.add(hint)
    assert hints == targets, targets - hints
    print('synthetic, first option found for all four names, strong readings', confirmed,
          'near-matches held', held, flush=True)


def external(page, samples):
    for file, digest, box, target in REAL:
        raw = (samples/file).read_bytes()
        assert sha256(raw).hexdigest() == digest, file
        src = 'data:image/jpeg;base64,' + base64.b64encode(raw).decode()
        row = page.evaluate(SINGLE, [src, box])
        assert row[:3] == target and row[3] and row[4] == target[1], row
    print('public single title crops, known regression cases 2/2', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', type=Path)
    parser.add_argument('--engine', choices=['chromium', 'webkit'])
    args = parser.parse_args()
    sys.argv = ['title_ocr.py']
    lib = title_pairs.parts()
    with sync_playwright() as pw:
        for name in [args.engine] if args.engine else ['chromium', 'webkit']:
            browser = pw[name].launch(**({'executable_path': shutil.which(name)} if name == 'chromium' else {}))
            with recognition.site(browser, Instrumented(), mobile=True, warm=False) as page:
                print(name, flush=True)
                artificial(page, lib)
                if args.samples:
                    external(page, args.samples)
            browser.close()
