"""濁点の見分けに使う値を、作った札で集める。結果は1行ずつJSONで出す"""
import sys,json,shutil,tempfile,types
from pathlib import Path
app=Path(sys.argv[1] if len(sys.argv)>1 else 'app').resolve()
sys.argv=['title_ocr.py','--site',str(app)]
src=(app/'tests/title_ocr.py').read_text()
cut=src.index('with tempfile.TemporaryDirectory()')
ns={'__file__':str(app/'tests/title_ocr.py'),'__name__':'x'}
exec(compile(src[:cut],'title_ocr.py','exec'),ns)
MARK="   if(kind==='ノラモン'&&q>=.87&&scores[i]>=.79&&'ズデゴ'.includes(kana)&&printedVoiced(cells[i])&&test(i,near,-.085)){"
HOOK=r"""   if(kind==='ノラモン'&&'ズデゴ'.includes(kana)){
    const v=cells[i].tone();let left=0,ly=0,right=0,ry=0,extra=0;
    for(let y=0;y<4;y++){const o=y*12,line=(v[o+3]+v[o+4]+v[o+5]+v[o+6])/4;left+=line;ly+=line*y;for(let x=8;x<11;x++){const f=v[o+x];right+=f;ry+=f*y;if(y<2)extra+=Math.max(0,f-line)}}
    const L=detailLetters(d,W,b,kind),g=L[i],r=g&&L.length===n.length?g.rank(near):[];
    (window.__v??=[]).push({n,q,s:scores[i],k:kana,o:Math.max(...Array.from(near,c=>c===kana?-1:cells[i].score(c))),left,right,extra,dy:ly/left-ry/right,len:L.length===n.length,r:r.map(a=>[a[0],+a[1].toFixed(3)]),tone:Array.from(v,x=>+x.toFixed(2))});
   }
"""
NAMES={'ノラモン':['カワズモー','カワスモー','ディノ','ティノ','サンドゴーレム','サンドコーレム','サントゴーレム','スエゾー','カワズモ一']}
RUN="""async rows=>{const out=[];for(const row of rows){window.__v=[];const r=await testTitles([row]);out.push([row.ref,r.accepted,r.errors.length,window.__v])}return out}"""
with tempfile.TemporaryDirectory() as t, ns['sync_playwright']() as pw:
    root=Path(t)
    for f in ('assets','ocr','guide'): shutil.copytree(app/f,root/f)
    html=(app/'index.html').read_text();m='window.__SHOT={readShot,assemble,ready:loadTemplates};'
    assert html.count(MARK)==1
    (root/'index.html').write_text(html.replace(MARK,HOOK+MARK).replace(m,ns['INJECT']+m))
    b=pw.chromium.launch(executable_path=shutil.which('chromium'))
    with ns['site'](b,root) as page:
        page.set_default_timeout(180000)
        for seed in (928142,11,12,13,14,15):
            for i,p in enumerate(ns['variations'](seed)):
                rows=page.evaluate(ns['RENDER'],[NAMES,ns['COLORS'],p])
                for ref,acc,err,vs in page.evaluate(RUN,rows):
                    print('V '+json.dumps([seed,i,ref,acc,err,vs],ensure_ascii=False),flush=True)
    b.close()
