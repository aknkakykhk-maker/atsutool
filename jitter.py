"""画素が1〜2だけ違う時に、読み取りが変わらないか。機械（CPU）の違いの代わり。作り物の画像だけ"""
import sys,json,base64,shutil,tempfile
from pathlib import Path
which,engine=sys.argv[1],sys.argv[2]
T=Path('app/tests').resolve();root=Path(which).resolve();sys.path.insert(0,str(T))
src=(T/'title_ocr.py').read_text();sys.argv=['title_ocr.py'];lib={'__file__':str(T/'title_ocr.py'),'__name__':'titles'}
exec(compile(src[:src.index('with tempfile.TemporaryDirectory()')],'title_ocr.py','exec'),lib)
sp=src[src.index("    group = {\n        'ノラモン': ['カワズモー'"):src.index("    # A list and a detail card use")]
import textwrap;g={};exec(textwrap.dedent(sp),g);group=g['group']
ask=(T/'ask.py').read_text();a={};exec(compile(ask[ask.index("SHEET = r'''"):ask.index("STATE = '''")],'s','exec'),a)
STATE=ask[ask.index("STATE = '''")+10:ask.index("'''",ask.index("STATE = '''")+12)].lstrip("'")
NOISE='''async([url,amp,seed])=>{const im=new Image();im.src=url;await im.decode();const c=document.createElement('canvas');c.width=im.width;c.height=im.height;const g=c.getContext('2d');g.drawImage(im,0,0);
 const d=g.getImageData(0,0,c.width,c.height);let s=seed*7919+13;const r=()=>(s=(s*1103515245+12345)&0x7fffffff)/0x7fffffff;for(let i=0;i<d.data.length;i++)if(i%4<3)d.data[i]+=Math.round((r()*2-1)*amp);g.putImageData(d,0,0);return c.toDataURL('image/png')}'''
with tempfile.TemporaryDirectory() as tmp,lib['sync_playwright']() as pw:
    tmp=Path(tmp)
    for f in ('assets','ocr','guide','portraits'):shutil.copytree(root/f,tmp/f)
    html=(root/'index.html').read_text();m='window.__SHOT={readShot,assemble,ready:loadTemplates};'
    (tmp/'index.html').write_text(html.replace(m,lib['INJECT']+m))
    b=getattr(pw,engine).launch()
    with lib['site'](b,tmp) as p:
        p.set_default_timeout(600000)
        sheet='data:image/png;base64,'+p.evaluate(a['SHEET'],dict(cards=[list(c) for c in a['SURE']]))
        for amp in (0,1,2,4):
            bad=0;roles=0;n=0
            for seed in range(1 if amp==0 else 10):
                u=p.evaluate(NOISE,[sheet,amp,seed]) if amp else sheet
                p.evaluate('()=>{recHarness.reset();location.hash="reg"}')
                p.locator('#hshot').set_input_files(dict(name='photo.png',mimeType='image/png',buffer=base64.b64decode(u.split(',')[1])))
                p.wait_for_function('recHarness.review()?.busy===false');p.wait_for_timeout(100);r=p.evaluate(STATE);n+=1
                if not r or r['left'] or len(r['cards'])!=9:bad+=1;print('SHEET',amp,seed,json.dumps(r and r['left'],ensure_ascii=False),flush=True)
            print('まとめ 1枚の画像',which,engine,'ずれ',amp,'全部読めた',n-bad,'/',n,flush=True)
        params=[(1,1,700,18,0),(.74,.80,700,17,1),(.64,.84,900,18,1),*lib['variations'](928142)]
        for amp in (0,1,2):
            err={};n=acc=0
            for i,st in enumerate(params):
                rows=p.evaluate(lib['RENDER'],[group,lib['COLORS'],st])
                if amp:
                    for j,row in enumerate(rows):row['data']=p.evaluate(NOISE,[row['data'],amp,i*100+j])
                t=p.evaluate('rows=>testTitles(rows)',rows);n+=len(rows);acc+=t['accepted']
                for e in t['errors']:err[tuple(e)]=err.get(tuple(e),0)+1
            print('まとめ 題字',which,engine,'ずれ',amp,'枚数',n,'読めた',acc,'誤り',{'→'.join(k):v for k,v in err.items()},flush=True)
    b.close()
