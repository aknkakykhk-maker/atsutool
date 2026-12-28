"""一覧の色・「記念」の再照合を、作った文字だけで調べる。

python tests/list_fine_title.py [--engine webkit]
認識器が近い名前を強く支持した状況を再現し、濁点・色・末尾が違えば保留になるか検査。
合成文字は実スクショの正答率に数えない。
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import title_pairs

ROOT = Path(__file__).resolve().parent.parent


def variants():
    for n in ('ガブリエル記念', 'ルビー記念', 'アンバー記念', 'エメラルド記念', 'プラチナ記念', 'スピネル記念'):
        for name in title_pairs.names([n]):
            yield 'gray', name, n
        for c in ['会', '含', '今', '怠', '倉', '食', '意', '志', '思', '賞', '杯', '金', '忘', '人', '館', '公', '人心', '']:
            yield 'gray', n[:-1] + c, n
    for i, lead in enumerate('零近中遠'):
        for j, color in enumerate('赤青黄緑白黒桃'):
            target = f'{lead}距離技（{color}）'
            yield '技', target, target
            other = '赤青黄緑白黒桃'[(i + j + 1) % 7]
            yield '技', f'{lead}距離技（{other}）', target
        for c in '紫橙藍灰茶金銀虹空紺朱銅紅緋蒼翠琥煌育晴菁書声':
            yield '技', f'{lead}距離技（{c}）', f'{lead}距離技（青）'


PROBE = r"""
window.listProbe=async(rows,keys)=>{
 const out=[];
 for(const [i,row] of rows.entries()){
  const im=new Image();im.src=row.data;await im.decode();
  const c=document.createElement('canvas'),W=c.width=im.width;c.height=im.height;
  const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(im,0,0);
  const d=ctx.getImageData(0,0,W,c.height).data,b={x0:0,y0:0,x1:W,y1:row.h},n=keys[i];
  if(row.category==='gray'){
   const visual={label:n,score:.86},proof={weak:n,diacritic:true,hints:[n]};
   const r=listMemorial(d,W,b,visual,proof);
   const bad=listMemorial(d,W,b,visual,{...proof,contradicted:true})||
             listMemorial(d,W,b,{label:n,score:.60},proof);
   out.push([row.ref,n,r,bad])
  }else{
   const a={glyph:n[0],color:n.at(-2)==='赤'?'緑':'赤',s:2,print:{n}};
   const r=listColourCrop(d,W,b,a);
   const bad=listColourCrop(d,W,b,{...a,print:{n,contradicted:true}})||
             listColourCrop(d,W,b,{...a,glyph:''})||listColourCrop(d,W,b,{...a,s:0});
   out.push([row.ref,n,r?n:'',!!bad])
  }
 }
 return out
};
window.listOCRProbe=async()=>{
 const make=(text,q=98)=>{
  const symbols=Array.from(text,c=>({text:c,confidence:q}));
  return {text,confidence:80,blocks:[{paragraphs:[{lines:[{words:[{symbols}]}]}]}]}
 };
 const n='ガブリエル記念',prefix=n.slice(0,-1),split=prefix+'人心';
 if(listMemorialOCR(make(split),n)!==n||listMemorialOCR(make(split,77),n))return false;
 for(const bad of [prefix+'人',prefix+'意',prefix+'人心者',prefix+'口力',split.replace('ガ','カ'),split.replace('ブ','プ')])
  if(listMemorialOCR(make(bad),n))return false;
 const a={print:{n:'近距離技（黄）'}},votes=[{text:'距技黄',confidence:40},{text:'技黄',confidence:33}];
 const ocr=(s,q=98)=>({recognize:async()=>({data:make(s,q)})});
 return await listColourOCR(ocr('（黄）'),a,votes)===a.print.n&&
  !await listColourOCR(ocr('（青）'),a,votes)&&!await listColourOCR(ocr('（黄）',50),a,votes)&&
  !await listColourOCR(ocr('（黄）'),a,votes.slice(0,1))&&
  !await listColourOCR(ocr('（黄）'),a,[...votes,{text:'技青',confidence:94}])&&
  !await listColourOCR(ocr('（黄）'),a,[...votes,{text:'中距離技黄',confidence:94}]);
};
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    args = parser.parse_args()
    sys.argv = ['title_ocr.py']
    lib = title_pairs.parts()
    groups, keys = {}, []
    for kind, name, target in variants():
        groups.setdefault(kind, []).append(name)
        keys.append(target)
    correct = {'gray': 0, '技': 0}
    unknown = known = 0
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
                assert page.evaluate('()=>listOCRProbe()')
                styles = [(1, 1, 700, 18, 0), (.74, .80, 700, 17, 1), (.64, .84, 900, 18, 1),
                          *list(lib['variations'](91803))[::2]]
                for i, style in enumerate(styles):
                    rows = page.evaluate(lib['RENDER'], [groups, lib['COLORS'], style])
                    results = page.evaluate('([rows,keys])=>listProbe(rows,keys)', [rows, keys])
                    assert len(results) == len(keys)
                    wrong = [r for r in results if r[3] or (r[2] and not r[0] == r[1] == r[2])]
                    assert not wrong, (i, wrong[:10])
                    for row, (ref, key, got, _) in zip(rows, results):
                        if ref == key:
                            known += 1
                            correct[row['category']] += bool(got)
                        else:
                            unknown += 1
        finally:
            browser.close()
    print(args.engine, 'artificial only', correct, '/', known, 'near matches rejected', unknown)
    assert all(correct.values()) and unknown >= 2000


if __name__ == '__main__':
    main()
