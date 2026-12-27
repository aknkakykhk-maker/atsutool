"""題字の濃淡の近さ。同じ札を別の撮り方で見た時と、1字違いの札を見た時"""
import sys,json,shutil,tempfile
from pathlib import Path
T=Path('app').resolve();sys.argv=['title_ocr.py','--site',str(T)]
src=(T/'tests/title_ocr.py').read_text();cut=src.index('with tempfile.TemporaryDirectory()')
ns={'__file__':str(T/'tests/title_ocr.py'),'__name__':'x'};exec(compile(src[:cut],'t','exec'),ns)
PAIRS={'ノラモン':[['サンドゴーレム','サンドコーレム'],['スナイプ','スナイブ','スナイフ'],['ニャー','ニヤー'],['ディノ','ティノ'],['カワズモー','カワスモー'],['ドラゴン','トラゴン'],['ピクシー','ビクシー','ヒクシー'],['ライガー','タイガー'],['ムネンド','ムネント']],
 '技':[['近距離技（赤）','近距離技（青）','近距離技（黄）','近距離技（黒）','近距離技（白）','近距離技（緑）','近距離技（桃）','遠距離技（赤）','中距離技（赤）','零距離技（赤）'],['遠距離技（黄）','遠距離技（緑）']],
 '適性':[['近距離適性','遠距離適性','中距離適性','零距離適性'],['海岸適性','雪山適性','火山適性','砂漠適性','森林適性','夏山適性']],
 'モン種':[['幻霊','幻雪','幻露','幻零','精霊'],['魔族','磨族','鬼族','神族']],
 'ノーブル':[['高貴なる幻霊','高貴なる魔霊','高貴なる精霊'],['高貴なる魔族','高貴なる神族','高貴なる血族']],
 'gray':[['グレイテスト4','グレイテスト5','グレイテスト3'],['M-1グランプリ','M-7グランプリ'],['ウィナーズ杯','ウイナーズ杯'],['六英雄杯・蒼','六英雄杯・紅','六英雄杯・琥','六英雄杯・雪']],
 '能力':[['かしこさ','かしこい'],['ライフ','ライブ'],['命中','命令'],['丈夫さ','丈夫な']],
 '陣営':[['交錯する運命・天','交錯する運命・夫','交錯する運命・地']]}
INJ=r"""
window.prints=async rows=>{const out=[];for(const row of rows){const im=new Image();im.src=row.data;await im.decode();const c=document.createElement('canvas');c.width=im.width;c.height=im.height;const g=c.getContext('2d');g.drawImage(im,0,0);const d=g.getImageData(0,0,c.width,c.height).data;out.push([row.category,row.ref,readPrint(d,c.width,{x0:0,y0:0,x1:c.width,y1:row.h},row.category)])}return out};
window.nears=L=>L.map(([a,b])=>{const v=printNear(a,b);return [+v.all.toFixed(4),+v.worst.toFixed(4)]});
"""
import random
with tempfile.TemporaryDirectory() as t, ns['sync_playwright']() as pw:
    root=Path(t)
    for f in ('assets','ocr','guide'): shutil.copytree(T/f,root/f)
    html=(T/'index.html').read_text();m='window.__SHOT={readShot,assemble,ready:loadTemplates};'
    (root/'index.html').write_text(html.replace(m,INJ+m))
    b=pw.chromium.launch(executable_path=shutil.which('chromium'))
    G={k:[n for g in v for n in g] for k,v in PAIRS.items()}
    with ns['site'](b,root) as page:
        page.set_default_timeout(600000);rng=random.Random(5)
        for i,p in enumerate(list(ns['variations'](77))+list(ns['variations'](78))):
            scale,jpeg,w,size,stroke,dx,dy=p;scale=max(scale,.7)
            A=page.evaluate('r=>prints(r)',page.evaluate(ns['RENDER'],[G,ns['COLORS'],[scale,jpeg,w,size,stroke,dx,dy]]))
            for kind,vary in {'same-phone':[scale,max(.6,jpeg-.12),w,size,stroke,dx,dy],'shift':[scale,jpeg-.05,w,size,stroke,dx+rng.uniform(-.6,.6),dy+rng.uniform(-.6,.6)],'other-size':[scale*rng.choice([.8,.88,1.15,1.3]),jpeg,w,size,stroke,dx,dy]}.items():
                B=page.evaluate('r=>prints(r)',page.evaluate(ns['RENDER'],[G,ns['COLORS'],vary]))
                L=[];M=[]
                for c,n,x in A:
                    fam=[g for g in PAIRS[c] if n in g][0]
                    for c2,n2,y in B:
                        if c2==c and n2 in fam: L.append([x,y]);M.append([c,n,n2])
                for meta,v in zip(M,page.evaluate('l=>nears(l)',L)): print('Q '+json.dumps([i,kind,*meta,*v],ensure_ascii=False),flush=True)
    b.close()
