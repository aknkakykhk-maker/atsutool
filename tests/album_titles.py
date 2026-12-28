"""Stress the frame-only fallback on printed Japanese names, including lookalikes."""
import argparse
import re
import shutil
import sys
from unittest.mock import patch
from playwright.sync_api import sync_playwright

from compatibility import ROOT, URL, local_page
import title_pairs

CHECK = r"""async rows=>{
 const found=[];
 for(const row of rows){
  const img=new Image();img.src=row.data;await img.decode();
  const c=document.createElement('canvas'),w=c.width=img.width,h=c.height=img.height;
  const g=c.getContext('2d',{willReadFrequently:true});g.drawImage(img,0,0);
  const d=g.getImageData(0,0,w,h).data;
  const name=window.testPrintedFrame(d,w,{x:0,y:0,w,h:row.h});
  if(name)found.push([row.ref,name])
 }
 return found
}"""


def check(browser, scale):
    page, errors = local_page(browser, ROOT, scale=scale)
    try:
        html = (ROOT / 'index.html').read_text()
        marker = 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
        assert html.count(marker) == 1
        html = html.replace(marker,'window.testPrintedFrame=albumTournamentHint;'+marker)
        page.route('**/index.html',lambda route:route.fulfill(body=html,content_type='text/html; charset=utf-8'))
        page.goto(URL+'#home')
        assert page.evaluate('window.__SHOT.ready()')
        row = re.search(r'const TA=\[(.*?)\]',html).group(1)
        names = re.findall(r"""['"]([ァ-ヶー]+(?:記念|杯))['"]""",row)
        assert len(names) > 8
        cases = title_pairs.names(names)
        with patch.object(sys, 'argv', ['title_ocr.py']):
            lib = title_pairs.parts()
        styles = [(1,1,900,18,0),(.75,.80,700,18,1),(.85,.72,900,17,0),
                  (1.15,.92,700,18,1),(1,.90,900,18,1,1,1),
                  *list(lib['variations'](7517))]
        hit = negative = 0
        bad = []
        # Stress compressed voiced and semi-voiced characters separately. Some very
        # long titles are excluded by names(), so count the actual negatives.
        marked = [s for s in cases if re.search('[バビブベボパピプペポ]', s)]
        contrasts = [s for seed in (5061, 10914, 76310) for s in lib['variations'](seed)]
        trials = [(cases, s) for s in styles] + [(marked, s) for s in contrasts]
        for batch, style in trials:
            rows = page.evaluate(lib['RENDER'],[dict(gray=batch),lib['COLORS'],style])
            result = page.evaluate(CHECK,rows)
            hit += len(result)
            bad.extend((ref,guess,style) for ref,guess in result if ref != guess)
            negative += sum(row['ref'] not in names for row in rows)
        print(browser.browser_type.name,'correct',hit-len(bad),'negative',negative,'false',len(bad),bad[:8])
        assert hit >= 100 and negative >= 2500 and not bad and not errors, errors
    finally:
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    parser.add_argument('--scale', type=int, choices=[1, 2], default=1)
    args = parser.parse_args()
    with sync_playwright() as pw:
        b = (pw.chromium.launch(executable_path=shutil.which('chromium'))
             if args.engine=='chromium' else pw.webkit.launch())
        check(b, args.scale)
        b.close()
