"""濁音・漢数字を誤った別読みに誘導し、さらに再OCRまで誤る場合の検査。

python tests/kana_disagreement.py [--engine webkit]
すべて合成文字。実画面の正解率とは別に数える。
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import detail_kana
import title_pairs

ROOT = Path(__file__).resolve().parent.parent

PROBE = r"""
window.probeDisagreement=async(rows,keys)=>{
 const out=[];
 for(const [i,row]of rows.entries()){
  const im=new Image();im.src=row.data;await im.decode();
  const c=document.createElement('canvas'),W=c.width=Math.round(im.width*710/198);c.height=im.height;
  const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(im,24,0);
  const d=ctx.getImageData(0,0,W,c.height).data,b={x0:24,y0:0,x1:24+im.width,y1:row.h};
  const n=keys[i],proof={hints:[n]},reads=[];
  if(n.includes('ニ')){
   proof.checkNi=true;proof.contradicted=true;
   reads.push({text:n.replace('ニ','ー'),confidence:93})
  }else{
   const j=n.indexOf('ジ'),replace=ch=>n.slice(0,j)+ch+n.slice(j+1);
   proof.weak=n;proof.diacritic=true;
   reads.push({text:replace('シ'),confidence:91},{text:replace('ッ'),confidence:93})
  }
  let seen=0;
  const mock=(text,q=99)=>({recognize:async()=>{
   seen++;
   const symbols=Array.from(text,ch=>({text:ch,confidence:q}));
   return {data:{text,confidence:93,blocks:[{paragraphs:[{lines:[{words:[{symbols}]}]}]}]}}
  }});
  const test=(worker,evidence)=>detailKanaTitle(worker,d,W,b,proof,evidence);
  const got=await test(mock(n),reads);
  const bad=got&&(seen!==3||await test(mock(n),[...reads,reads[0]])||
    await test(mock(n),[...reads,{text:n+'キ',confidence:95}])||
    await test(mock(n),[...reads,{text:'ハム',confidence:65}])||
    await test(mock(n,92),reads)||await test(mock(n+'キ'),reads));
  out.push([row.ref,n,got,bad])
 }
 return out
}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    args = parser.parse_args()
    sys.argv = ['title_ocr.py']
    lib = title_pairs.parts()
    names = [(name, key) for _, name, key in detail_kana.samples()
             if key in ('ニャー', 'キジン', 'グジラ', 'グジラキング')]
    group = {'ノラモン': [n for n, _ in names]}
    keys = [k for _, k in names]
    unknown = positive = 0
    with tempfile.TemporaryDirectory() as temp, lib['sync_playwright']() as pw:
        root = Path(temp)
        for folder in ('assets', 'ocr', 'guide'):
            shutil.copytree(ROOT / folder, root / folder)
        marker = 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
        html = (ROOT / 'index.html').read_text()
        assert html.count(marker) == 1
        (root / 'index.html').write_text(html.replace(marker, PROBE + marker))
        browser = pw.webkit.launch() if args.engine == 'webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            with lib['site'](browser, root) as page:
                styles = [(1, 1, 700, 18, 0), (.74, .80, 700, 17, 1), (.64, .84, 900, 18, 1),
                          *list(lib['variations'](792851))[1::2], *list(lib['variations'](361729))]
                for i, style in enumerate(styles):
                    rows = page.evaluate(lib['RENDER'], [group, lib['COLORS'], style])
                    result = page.evaluate('([rows,keys])=>probeDisagreement(rows,keys)', [rows, keys])
                    assert len(result) == len(keys)
                    wrong = [r for r in result if r[3] or (r[2] and not r[0] == r[1] == r[2])]
                    assert not wrong, (i, wrong[:10])
                    positive += sum(bool(r[2]) for r in result)
                    unknown += sum(r[0] != r[1] for r in result)
        finally:
            browser.close()
    print(args.engine, 'artificial only', 'positive', positive, 'near matches rejected', unknown)
    assert unknown >= 1500 and positive > 0


if __name__ == '__main__':
    main()
