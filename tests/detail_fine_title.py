"""手描きの近似文字で、詳細の再照合が辞書の名前へ決め打ちしないか調べる。

python tests/detail_fine_title.py [--engine webkit]
EXの背景判定と、1文字読めなかった場合のOCR出力は意図的に再現する。
文字が似た未知名にも同じ再照合を試す。実画像の認識率には含めない。
"""
import argparse
import shutil
import sys
import tempfile
from pathlib import Path

import title_pairs

ROOT = Path(__file__).resolve().parent.parent
CASES = {
    'gray': {
        '天星翼': ['夫星翼', '大星翼', '天皇翼', '天里翼', '天星冀', '天星異', '天星翌',
                '天星軸', '天星巽', '天星買', '天星皿', '天星賞', '天星鳥'],
        '育成論': ['青成論', '育戊論', '育成倫', '育成録', '育成型', '育成訓', '育成法', '育成期'],
    },
    '陣営': {
        '交錯する運命・天': ['交鎖する運命・天', '交措する運命・天', '交惜する運命・天',
                        '交錯する連命・天', '交錯すろ運命・天', '交錯する運命・地', '交錯する運命・夫',
                        '交銀する運命・天', '交銷する運命・天', '交錯するる運命・天', '交錯ずる運命・天',
                        '交錯すゞ運命・天', '交錯する運命ー天', '交錯する運命・央', '交錯する運命・大'],
    },
    '適性': {
        '森林適性': ['森村適性', '森材適性', '森枝適性', '霜林適性', '森木適性'],
        '海岸適性': ['海浜適性', '海辺適性'],
        '雪山適性': ['夏山適性', '雪岩適性'],
        '砂漠適性': ['砂浜適性', '砂莫適性'],
        '火山適性': ['火川適性', '火岩適性'],
    },
}
for key, variants in CASES['適性'].items():
    variants.extend(key[:2] + word for word in ('属性', '耐性', '適正', '過性', '週性', '通性', '連性'))


PROBE = r"""
// One narrow stroke can detach inside the kana already confirmed by full OCR.
window.segmentProbe = () => {
 const n='交錯する運命・天',runs=Array.from(n,(_,i)=>[i*16,i*16+12]);
 const ink={pitch:16,lines:[{runs}]}, match={n,scores:Array(n.length).fill(.9)};
 const check=(i,dx=1,tiny=1,other=match)=>{
  const s=runs.map(([left,right])=>({left,right})),{right}=s[i];
  s[i].right=right-tiny-dx;
  s.splice(i+1,0,{left:right-tiny,right});
  return factionSegments(s,ink,other,1)
 };
 return check(2)&&!check(1)&&!check(4)&&!check(6)&&!check(7)&&!check(2,4)&&
   !check(2,1,5)&&!check(2,1,1,{n,scores:Array(n.length).fill(.76)})
};
window.fineProbe = async (rows, keys) => {
 const out=[];
 for(const [i,row] of rows.entries()){
  const im=new Image();im.src=row.data;await im.decode();
  const c=document.createElement('canvas');c.width=Math.round(im.width*710/198);c.height=im.height;
  const ctx=c.getContext('2d',{willReadFrequently:true});ctx.drawImage(im,24,0);
  const w=c.width,d=ctx.getImageData(0,0,w,c.height).data;
  const key=keys[i],kind=row.category,box={x0:24,y0:0,x1:24+im.width,y1:row.h},b={...box,y1:row.h+Math.round(w*6/710)};
  const visual=kind==='gray'?{label:'EX',score:.90}:null;
  const proof=printedTitle(d,w,box,kind,visual);
  const near=kind==='陣営'?['交鎖する運命・天','交氏する運命・天']:
    kind==='適性'?[key.slice(0,2)+'遵性',key.slice(0,2)+'過性']:
    key==='天星翼'?['天星軸','天星買']:['育成録','育成法'];
  const reads=near.map(text=>({text,confidence:65}));
  const got=detailFineTitle(c,d,w,b,kind,proof,visual,reads);
  const hard=detailFineTitle(c,d,w,b,kind,proof,visual,[...reads,{text:near[0],confidence:96}]);
  const extra=detailFineTitle(c,d,w,b,kind,proof,visual,[...reads,{text:key+'者',confidence:96}]);
  out.push([row.ref,key,got,hard||extra]);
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
    for kind, names in CASES.items():
        groups[kind] = []
        for key, variations in names.items():
            groups[kind] += [key, *variations]
            keys += [key] * (len(variations) + 1)
    known = unknown = correct = 0
    with tempfile.TemporaryDirectory() as tmp, lib['sync_playwright']() as pw:
        root = Path(tmp)
        for folder in ('assets', 'ocr', 'guide'):
            shutil.copytree(ROOT / folder, root / folder)
        marker = 'window.__SHOT={readShot,assemble,ready:loadTemplates};'
        html = (ROOT / 'index.html').read_text()
        assert html.count(marker) == 1
        (root / 'index.html').write_text(html.replace(marker, PROBE + marker))
        browser = pw.webkit.launch() if args.engine == 'webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            with lib['site'](browser, root) as page:
                assert page.evaluate("segmentProbe()")
                styles = [(1, 1, 700, 18, 0), (.74, .80, 700, 17, 1), (.64, .84, 900, 18, 1),
                          *list(lib['variations'](50761))[::2]]
                for i, style in enumerate(styles):
                    rows = page.evaluate(lib['RENDER'], [groups, lib['COLORS'], style])
                    results = page.evaluate('([rows,keys])=>fineProbe(rows,keys)', [rows, keys])
                    assert len(results) == len(keys)
                    bad = [r for r in results if r[3] or (r[2] and not r[0] == r[1] == r[2])]
                    assert not bad, (i, bad)
                    known += sum(ref == key for ref, key, _, _ in results)
                    unknown += sum(ref != key for ref, key, _, _ in results)
                    correct += sum(bool(name) for _, _, name, _ in results)
        finally:
            browser.close()
    print(args.engine, 'artificial only', correct, '/', known, 'near matches rejected', unknown)
    assert correct > 0 and unknown >= 900


if __name__ == '__main__':
    main()
