"""詳細の追加OCRを、意図的に紛らわしい合成文字で検査。

python tests/detail_kana.py [--engine webkit]
二度の再OCRが同じ候補を誤って支持した場合も、字形の違う札を勝手に確定しないことを検査する。
合成文字の結果を実画像の正答率に含めない。
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path
import title_pairs

ROOT = Path(__file__).resolve().parent.parent


def samples():
    for terrain in ('森林', '砂漠', '海岸', '火山', '雪山'):
        key = terrain + '適性'
        for ch in '適週過遵違遍送敵連退通選遠運速遊属耐摘滴商述迫造道追':
            yield '適性', terrain + ch + '性', key
        for suffix in ('適正','適生','適牲','適姓','適怪','適度'):
            yield '適性', terrain + suffix, key
    for target in ('フェニックス', 'グジラ', 'グジラキング', 'キジン', 'ニャー', 'モッチー', 'ピクシー', 'スピナー'):
        words = title_pairs.names([target])
        rivals = {
            'ニ': '二ーコエユ', 'リ': 'ソンル', 'ン': 'ソシッ', 'ジ': 'シッヅヂシツ', 'ー': '一ニ二',
            'ャ': 'ヤュョァセ', 'グ': 'クワタヴ', 'ク': 'グワタ', 'ラ': 'ヲウフ', 'ス': 'ズヌン', 'ッ': 'ツヅシ',
        }
        for i, ch in enumerate(target):
            words += [target[:i]+c+target[i + 1:] for c in rivals.get(ch, '')]
        for name in dict.fromkeys(words):
            yield 'ノラモン', name, target


PROBE = r"""
window.extraProbe=async(rows,keys)=>{
 const out=[],images=await Promise.all(rows.map(async row=>{const im=new Image();im.src=row.data;await im.decode();return im}));
 for(const [i,row]of rows.entries()){
  const im=images[i];
  const c=document.createElement('canvas'),W=c.width=Math.round(im.width*710/198);c.height=im.height;
  const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(im,24,0);
  const d=ctx.getImageData(0,0,W,c.height).data,b={x0:24,y0:0,x1:24+im.width,y1:row.h};
  const n=keys[i],proof={hints:[n]};
  let got='',bad='',seen=0;
  if(row.category==='適性'){
   const bb={...b,y1:b.y1+Math.round(W*6/710)};
   proof.closeLand=true;proof.contradicted=true;
   const reads=['材','株'].map(v=>({text:v+n[1]+'週性',confidence:42}));
   got=detailFineTitle(c,d,W,bb,'適性',proof,null,reads);
   if(got)bad=detailFineTitle(c,d,W,bb,'適性',proof,null,[...reads,{text:row.ref+'者',confidence:96}])
  }else{
   const dotted=[...n].map((ch,i)=>ch.normalize('NFD')[1]==='\u3099'?i:-1).filter(i=>i>=0);
   const pos=dotted.find(i=>row.ref[i]!==n[i])??dotted.at(Math.floor(dotted.length/2))??-1;
   let reads=[];
   if(n.includes('ニ')&&n.length>3){
    proof.checkNi=true;proof.contradicted=true;
    reads.push({text:n,confidence:94})
   }else if(pos>=0){
    proof.weak=n;proof.diacritic=true;
    const bare=n.slice(0,pos)+n[pos].normalize('NFD')[0]+n.slice(pos+1);
    reads=[{text:bare,confidence:74},{text:bare,confidence:80}]
   }else reads=[{text:'ー'+n.slice(1),confidence:72}];
   const mock=(text,q=98)=>({recognize:async()=>{
    seen++;
    const symbols=Array.from(text,ch=>({text:ch,confidence:q}));
    return {data:{text,confidence:90,blocks:[{paragraphs:[{lines:[{words:[{symbols}]}]}]}]}}
   }});
   got=await detailKanaTitle(mock(n),d,W,b,proof,reads);
   if(got)bad=seen!==2||await detailKanaTitle(mock(n,70),d,W,b,proof,reads)||
    await detailKanaTitle(mock(n+'ク'),d,W,b,proof,reads)||
    await detailKanaTitle(mock(n),d,W,b,proof,[...reads,{text:n+'ク',confidence:97}])
  }
  if(row.ref.includes('二')&&n.includes('ニ')&&printedTitle(d,W,b,'ノラモン')?.n)bad=true;
  out.push([row.ref,n,got,bad])
 }
 return out
};
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    args = parser.parse_args()
    sys.argv = ['title_ocr.py']
    lib = title_pairs.parts()
    groups, keys = {}, []
    for kind, name, target in samples():
        groups.setdefault(kind, []).append(name)
        keys.append(target)
    known = unknown = 0
    correct = {}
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
                          (.8, .93, 900, 17, 1), *list(lib['variations'](35918))[::2],
                          list(lib['variations'](792851))[5]]
                for i, style in enumerate(styles):
                    rows = page.evaluate(lib['RENDER'], [groups, lib['COLORS'], style])
                    result = page.evaluate('([rows,keys])=>extraProbe(rows,keys)', [rows, keys])
                    assert len(result) == len(keys)
                    wrong = [r for r in result if r[3] or (r[2] and not r[0] == r[1] == r[2])]
                    assert not wrong, (i, wrong[:10])
                    for ref, key, got, _ in result:
                        if ref == key:
                            known += 1
                            if got:
                                correct[key] = correct.get(key, 0) + 1
                        else:
                            unknown += 1
        finally:
            browser.close()
    print(args.engine, 'artificial only', sum(correct.values()), '/', known, 'near matches rejected', unknown)
    assert correct and unknown >= 3000


if __name__ == '__main__':
    main()
