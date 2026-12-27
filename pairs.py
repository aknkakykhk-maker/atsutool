"""辞書の名前と、かな1字だけ違う名前の総当たり。1字違いを辞書の名前だと決めた数と、正しい名前を読めた数"""
import sys,json,shutil,tempfile
from pathlib import Path
which,part,parts=sys.argv[1],int(sys.argv[2]),int(sys.argv[3])
here=Path(which).resolve();T=Path('app').resolve()
sys.argv=['title_ocr.py','--site',str(T)]
src=(T/'tests/title_ocr.py').read_text();cut=src.index('with tempfile.TemporaryDirectory()')
ns={'__file__':str(T/'tests/title_ocr.py'),'__name__':'x'};exec(compile(src[:cut],'t','exec'),ns)
HOOK=r"""   if(near&&kind==='ノラモン'){
    const v=cells[i].tone();let left=0,ly=0,right=0,ry=0,extra=0;
    for(let y=0;y<4;y++){const o=y*12,line=(v[o+3]+v[o+4]+v[o+5]+v[o+6])/4;left+=line;ly+=line*y;for(let x=8;x<11;x++){const f=v[o+x];right+=f;ry+=f*y;if(y<2)extra+=Math.max(0,f-line)}}
    (window.__v??=[]).push([n,i,kana,+q.toFixed(3),+scores[i].toFixed(3),+Math.max(...Array.from(near,c=>c===n[i]?-1:cells[i].score(c))).toFixed(3),+left.toFixed(2),+right.toFixed(2),+extra.toFixed(2),+(ly/left-ry/right).toFixed(2),Array.from(v.slice(0,60),x=>Math.round(x*9)).join('')]);
   }
"""
MARK="   if(kind==='ノラモン'&&q>=.87&&scores[i]>=.79&&'ズデゴガグゲ'.includes(kana)"
RUN="""async rows=>{const out=[];for(const row of rows){window.__v=[];const r=await testTitles([row]);out.push([row.category,row.ref,r.known,r.accepted,r.errors,window.__v])}return out}"""
KANA=['カガ','キギ','クグ','ケゲ','コゴ','サザ','シジ','スズ','セゼ','ソゾ','タダ','チヂ','ツヅッ','テデ','トド','ハバパ','ヒビピ','フブプ','ヘベペ','ホボポ','ヤャ','ユュ','ヨョ','ウゥヴ','アァ','イィ','エェ','オォ']
with tempfile.TemporaryDirectory() as t, ns['sync_playwright']() as pw:
    root=Path(t)
    for f in ('assets','ocr','guide'): shutil.copytree(here/f,root/f)
    html=(here/'index.html').read_text();m='window.__SHOT={readShot,assemble,ready:loadTemplates};'
    if MARK in html: html=html.replace(MARK,HOOK+MARK,1)
    (root/'index.html').write_text(html.replace(m,ns['INJECT']+'window.__words=detailWords;'+m))
    b=pw.chromium.launch(executable_path=shutil.which('chromium'))
    with ns['site'](b,root) as page:
        page.set_default_timeout(600000)
        words=page.evaluate('()=>window.__words')
        G={}
        for k in ('ノラモン','能力','gray'):
            L=[w for w in words[k] if len(w)<=8 and '・' not in w];S=set(words[k]);out=[]
            for w in L:
                out.append(w)
                for i,c in enumerate(w):
                    for g in KANA:
                        if c in g:
                            for d in g:
                                v=w[:i]+d+w[i+1:]
                                if d!=c and v not in S: out.append(v)
            G[k]=list(dict.fromkeys(out))
        print('N',{k:len(v) for k,v in G.items()},flush=True)
        styles=[(s,i,p) for s in (21,22,23,24) for i,p in enumerate(ns['variations'](s)) if i%4==0]
        for n,(s,i,p) in enumerate(styles):
            if n%parts!=part: continue
            rows=page.evaluate(ns['RENDER'],[G,ns['COLORS'],p])
            for c,ref,known,acc,err,vs in page.evaluate(RUN,rows):
                print('P '+json.dumps([s,i,c,ref,known,acc,err,vs if c=='ノラモン' else []],ensure_ascii=False),flush=True)
    b.close()
