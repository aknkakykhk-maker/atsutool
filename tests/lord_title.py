"""Check bright Lord card text against one-character substitutions in the public guide.
Run with the tests/recognition.py Playwright environment and WebKit installed.
All substitutions are synthetic changes to one letter of the public game guide.
No private screenshots or saved drafts are required.
"""
from pathlib import Path
import json, os, shutil, tempfile
root = Path(__file__).resolve().parent.parent
from recognition import site,sync_playwright
src=(root/'index.html').read_text()
marker='window.__SHOT={readShot,assemble,ready:loadTemplates};'
js="""window.testLord=async row=>{
 const im=new Image();im.src=row.crop;await im.decode();
 const w=im.width,h=row.h,cv=document.createElement('canvas');cv.width=w;cv.height=im.height;
 const ctx=cv.getContext('2d',{willReadFrequently:true});
 const b={x0:0,x1:w,y0:0,y1:h};
 ctx.drawImage(im,0,0);
 const d=ctx.getImageData(0,0,w,h).data;
 const line=paperInk(d,w,b,'lord').lines[0];
 const real=printedLord(d,w,b,row.score),name=row.score.label;
 const alternatives=['闇暗純雪漆浩踏白皐蒼紅煌皎陽空翠高望初光告暇暁白鳥鷹朋明輝雷聖龍岳里清碧耀','日自目出赤百地青黑黒物光色華','にがをはでへノとネ','光兄元生失洗前大','遵道導尊鳴遣車遊','物書車士師青星人着省著若看星暮奇指背旨用音寄首向香署界育赤東得目者者有自名'];
 const cases=[],errors=[],rivals=LDK.map(([v])=>v+'の先導者').filter(n=>n!==name);
 for(const label of rivals)if(printedLord(d,w,b,{label}))errors.push([name,label]);
 for(const [j,letters] of alternatives.entries()){
  const [l,r]=line.runs[j],cx=(l+r)*.5,cy=(line.t+line.z)*.5;
  for(const c of letters){
   if(c===name[j])continue;
   for(const weight of [700,900])for(const scale of [1,.96,1.04]){
    ctx.drawImage(im,0,0);
    ctx.fillStyle='#fff6e6';ctx.fillRect(l-1,line.t-1,r-l+2,line.z-line.t+2);
    ctx.textAlign='center';ctx.textBaseline='alphabetic';
    ctx.font=weight+' '+(w*.085*scale)+'px "Noto Sans CJK JP",sans-serif';
    ctx.fillStyle=ctx.strokeStyle='#4d2b11';ctx.lineWidth=1;ctx.lineJoin='round';
    const m=ctx.measureText(c),y=cy+(m.actualBoundingBoxAscent-m.actualBoundingBoxDescent)/2;
    ctx.fillText(c,cx,y);ctx.strokeText(c,cx,y);
    const changed=ctx.getImageData(0,0,w,h).data;
    const alt=name.slice(0,j)+c+name.slice(j+1);
    const answer=printedLord(changed,w,b,row.score);
    cases.push(alt);
    if(answer&&answer.label!==alt)errors.push([alt,answer.label,weight,scale])
   }
  }
 }
 return {real,wrongVisual:rivals.length,cases:cases.length,errors:[...new Set(errors.map(e=>e[0]))],errCount:errors.length}
}"""
loop="  for(const card of r.cards){\n   if(card.bl){"
assert src.count(loop)==1 and src.count(marker)==1
src=src.replace(loop, """  for(const card of r.cards){
   if(card.kind==='lord'&&card.bl){
    const {x0,y0,x1,y1}=card.box,w=x1-x0,h=y1-y0;
    const piece=document.createElement('canvas');piece.width=w;piece.height=h;
    piece.getContext('2d').drawImage(c,x0,y0,w,h,0,0,w,h);
    window.lordControl={crop:piece.toDataURL(),h,score:card.bl.cls}
   }
   if(card.bl){""").replace(marker,js+';'+marker)
with tempfile.TemporaryDirectory() as tmp, sync_playwright() as pw:
    work=Path(tmp)
    for folder in ('assets','ocr','guide'):
        shutil.copytree(root/folder,work/folder)
    (work/'index.html').write_text(src)
    # Both engines get the same exact bright crop, captured from WebKit.
    for engine in ('webkit','chromium'):
        if engine=='webkit':
            b=pw.webkit.launch(executable_path=pw.webkit.executable_path)
        else:
            env={k:v for k,v in os.environ.items() if k not in ('LD_LIBRARY_PATH','PLAYWRIGHT_BROWSERS_PATH')}
            b=pw.chromium.launch(executable_path=shutil.which('chromium'),env=env)
        with site(b,work) as page:
            page.set_default_timeout(120000)
            if engine=='webkit':
                output=page.evaluate("()=>recTest.read('legacy-next','bright')")
                assert output['pending']==0
                control=page.evaluate('()=>window.lordControl')
                assert control['score']['label']=='皓白の先導者'
            ans=page.evaluate('row=>testLord(row)',control)
            print(engine,json.dumps(ans,ensure_ascii=False),flush=True)
            assert ans['real']['label']==control['score']['label']
            assert ans['errCount']==0 and ans['cases']>0
        b.close()
