"""Generalized, wholly fictional regression for the UI shape reported by user.
No original screenshots, private names, or copied pixels are used.
"""
import argparse,sys,importlib.util,shutil
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
p=argparse.ArgumentParser();p.add_argument('candidate',type=Path,nargs='?',default=Path(__file__).resolve().parents[1]);p.add_argument('--chromium',default=None);p.add_argument('--width',type=int,default=390);p.add_argument('--height',type=int);p.add_argument('--case',default='all');p.add_argument('--require-fit',action='store_true');a=p.parse_args();root=a.candidate.resolve()
sys.path.insert(0,str(root/'tests'))
from compatibility import local_page,URL
spec=importlib.util.spec_from_file_location('trio',root/'tests/trio_album.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
SETUP=m.SETUP
def data(case):
 s=SETUP.replace("([name,kind],j)=>","([name,kind,stars],j)=>").replace("g.fillText('★★★',x+w/2,y+70)",'''for(let j=0;j<3;j++){const cx=x+w*(.37+j*.13),cy=y+h*.90;g.fillStyle=({y:'#eebb16',g:'#b7b7b7',p:'#eb55ab'})[(stars||'yyy')[j]];g.beginPath();for(let v=0;v<10;v++){const r=v%2?4.5:9,a=v*Math.PI/5;g.lineTo(cx+r*Math.sin(a),cy-r*Math.cos(a))}g.closePath();g.fill()}''')
 s=s.replace("'ロード':'#e8a775'","'ロード':'#b82a28'").replace("g.fillStyle='#634526';g.font=","g.fillStyle=kind==='ロード'?'#fff4d4':'#634526';g.font=")
 jpg="const jpg=(rows,q)=>page(rows).toDataURL('image/jpeg',q);"
 assert jpg in s
 replacement=r"""const jpg=(rows,q)=>page(rows).toDataURL('image/jpeg',q);
 function headed(rows){const src=page(rows),cv=canvas(710,src.height+72),g=cv.getContext('2d');g.fillStyle='#fefbda';g.fillRect(0,0,cv.width,cv.height);g.fillStyle='#493015';g.fillRect(90,18,596,35);g.fillStyle='#fff';g.font='bold 23px sans-serif';g.textAlign='left';g.fillText('架空の祖父',112,42);g.drawImage(src,0,72);return cv}
 function coding(src,q,dx=0,dy=0,scale=1,cut=0){const out=canvas(src.width,src.height+dy-cut),g=out.getContext('2d');g.fillStyle='#fefbda';g.fillRect(0,0,out.width,out.height);g.drawImage(src,dx,dy,src.width*scale,src.height*scale);if(cut){g.fillStyle='#fefbda';g.fillRect(0,out.height-5,out.width,5)}return out.toDataURL('image/jpeg',q)}
 const one=[['深翠の先導者','ロード','pyy']];let parent=a.concat([one]);
 const parentTail=one.map(x=>[...x]);
 const father=[a[0],a[1],a[2],a[3],[['深翠の先導者','ロード'],['森林適性','適性'],['命中','能力']]];
 const fatherFull=father.map(row=>row.map(x=>[...x]));
 """
 if case in ('short-dakuten','join-smalltext'):
  s=s.replace("g.font='bold 20px sans-serif'","g.font='bold 20px Noto Sans CJK JP'")
  replacement=replacement.replace("深翠の先導者','ロード','pyy'", "勇きさきがけ','ロード','pyy'")
 if case=='short-dakuten': replacement+="parentTail[0][0]='勇きざきがけ';"
 if case=='short-star': replacement+="parentTail[0][2]='pyg';"
 if case=='short-text': replacement+="parentTail[0][0]='深翠の導者';"
 if case=='short-unique': replacement+="parentTail.push(['丈夫さ','能力']);"
 if case=='short-ambiguous': replacement+="parent=a.concat([one,one]);"
 if case=='long-star': replacement+="fatherFull[1][1][2]='yyg';"
 if case=='long-text': replacement+="fatherFull[3][1][0]='丈夫ざ';"
 if case=='long-unique': replacement+="fatherFull[4][0][0]='別の先導者';"
 s=s.replace(jpg,replacement)
 old="const im=[[jpg(a.slice(0,3),.96),jpg(a.slice(2),.96)],\n    [jpg(b.slice(0,2),.97),jpg(b,.96)],[jpg(d,.96)]];"
 assert old in s
 s=s.replace(old,"const im=[[coding(page(parent),.86),coding(page([parentTail]),.74,2,1,.997)], [coding(headed(father),.84,0,0,1,40),coding(headed(fatherFull),.75,0,3,.999)], [jpg(d,.96)]];")
 return s
def test(b,case):
 page,errors=local_page(b,root,a.width,a.height or {320:568,390:844,430:932}.get(a.width,844))
 page.on('console',lambda v:print(v.text) if v.text.startswith('AC') else None)
 try:
  page.goto(URL+'#home');saved=page.evaluate(data(case));page.goto(URL+'?ui-case='+case+'#list');page.locator('#hl [data-hopen="sample-three"]').click()
  page.locator('#hsd button.trioOpen').click();expect(page.locator('#trio .trioPart')).to_have_count(3)
  got=page.locator('#trio .trioPart').evaluate_all('es=>es.map(s=>[s.querySelectorAll(".albumImage").length,s.querySelectorAll(".albumImage img").length,s.querySelectorAll(".albumMark.III").length,s.querySelectorAll(".albumMark.II").length])')
  dims=page.locator('#trioView').evaluate('e=>[e.clientWidth,e.scrollWidth,e.clientHeight,e.scrollHeight]')
  want=[2 if case.startswith('short-') else 1,2 if case.startswith('long-') else 1,1]
  print(case,got,dims,'expected groups',want,flush=True)
  assert [x[0] for x in got]==want,(case,got)
  assert [x[1] for x in got]==[2,2,1],got
  assert all(x[2]>=1 for x in got) and got[0][3]>=1 and got[1][3]>=1 and got[2][3]==0,got
  assert page.evaluate("localStorage.getItem('lmf_hiden_v1')")==saved
  if True:
   # Full initial frame including the last row must stay in the visible viewport.
   assert page.locator('#trioPage').evaluate('e=>{const a=e.getBoundingClientRect(),b=document.querySelector("#trioView").getBoundingClientRect();return a.top>=b.top-1&&a.bottom<=b.bottom+1&&a.left>=b.left-1&&a.right<=b.right+1}')
   assert dims[3]<=dims[2]+1 and dims[1]<=dims[0]+1,dims
   visible=page.locator('#trioView').evaluate('e=>{const last=e.querySelector(".trioPart:last-child").getBoundingClientRect(),frame=e.getBoundingClientRect();return [last.bottom,frame.bottom,last.right,frame.right]}');assert visible[0]<=visible[1]+1.2 and visible[2]<=visible[3]+1.2,visible
   page.locator('#trioZoom').click()
   larger=page.locator('#trioView').evaluate('e=>[e.clientWidth,e.scrollWidth,e.clientHeight,e.scrollHeight]')
   assert larger[3]>dims[3] or larger[1]>dims[1],larger
   page.locator('#trioZoom').click()
   assert page.locator('#trioView').evaluate('e=>e.scrollHeight<=e.clientHeight+1')
  assert not errors,errors
 finally:page.close()
def exact_geometry(browser):
 # The fallback must not override the stricter matcher when no actual position/scale difference exists.
 for mode,font,shift in [('same-star','bold 20px sans-serif',0),('same-text','bold 20px sans-serif',0),('same-clipped','bold 20px sans-serif',0),
                   ('same-text','bold 20px "Noto Sans CJK JP", sans-serif',0),
                   ('same-text','14px "Noto Sans CJK JP", sans-serif',0),
                   ('same-clipped','bold 20px "Noto Serif CJK JP", sans-serif',0),
                   ('same-text','bold 20px "Noto Sans CJK JP", sans-serif',3),
                   ('same-clipped','bold 20px "Noto Sans CJK JP", sans-serif',3)]:
  page,errors=local_page(browser,root,a.width,a.height or 844)
  try:
   fixture=SETUP.replace("([name,kind],j)=>","([name,kind,stars],j)=>").replace("g.fillText('★★★',x+w/2,y+70)","g.fillText(stars||'★★★',x+w/2,y+70)")
   fixture=fixture.replace("g.font='bold 20px sans-serif'","g.font='"+font+"'")
   fn="""const jpg=(rows,q)=>page(rows).toDataURL('image/jpeg',q);
    const headed=(rows,q,cut=0,shift=0)=>{const src=page(rows),cv=canvas(src.width,src.height+50-cut+shift),g=cv.getContext('2d');
      g.fillStyle='#fefbda';g.fillRect(0,0,cv.width,cv.height);g.fillStyle='#593110';g.fillRect(90,6+shift,590,31);
      g.fillStyle='#fff';g.font='bold 22px sans-serif';g.textAlign='left';g.fillText('架空の名前',120,29+shift);g.drawImage(src,0,44+shift);
      g.fillStyle='#fefbda';g.fillRect(0,cv.height-7,cv.width,7);return cv.toDataURL('image/jpeg',q)};
   """
   fixture=fixture.replace("const jpg=(rows,q)=>page(rows).toDataURL('image/jpeg',q);",fn)
   change="long[1][1][2]='★★☆';" if mode=='same-star' else "long[0][0][0]='丈夫ざ';" if mode=='same-text' else ''
   # Verify the raw glyph pixels really differ, not just the input strings (font fallback may vary).
   proof="" if mode=='same-clipped' else """
     const p0=page(a),p1=page(long),d0=p0.getContext('2d').getImageData(0,0,p0.width,p0.height).data,
       d1=p1.getContext('2d').getImageData(0,0,p1.width,p1.height).data;
     if(!d0.some((v,i)=>v!==d1[i]))throw Error('regression glyphs must differ on the source canvas');
   """
   fixture=fixture.replace("const im=[[jpg(a.slice(0,3),.96),jpg(a.slice(2),.96)],","const long=a.map(r=>r.map(c=>[...c]));"+change+proof+f"const im=[[headed(a.slice(0,3),.85,16),headed(long,.75,0,{shift})],")
   page.goto(URL+'#home');before=page.evaluate(fixture);page.goto(URL+'?exact-geometry='+mode+'#list')
   page.locator('#hl [data-hopen="sample-three"]').click();page.locator('#hsd button.trioOpen').click()
   expect(page.locator('#trio .trioPart')).to_have_count(3)
   expect(page.locator('#trio .trioPart').first.locator('.albumImage')).to_have_count(1 if mode=='same-clipped' else 2)
   assert page.evaluate("localStorage.getItem('lmf_hiden_v1')")==before
   assert not errors,errors
   print('PASS',mode,font,'shift',shift,flush=True)
  finally:page.close()

def check_labels(browser):
 import recognition as rec
 rec.HARNESS += "\nwindow.albumLabelCheck=(...a)=>albumSharedLabels(...a);"
 with rec.site(browser,root,warm=False) as page:
  result=page.evaluate("""async()=>{
   const red='ウィナーズ杯',blue='ガブリエル記念';
   async function tile(text,known,scale=1,q=.8){
    const c=document.createElement('canvas');c.width=Math.round(198*scale);c.height=Math.round(74*scale);
    const g=c.getContext('2d');g.fillStyle='#d3d3d3';g.fillRect(0,0,c.width,c.height);g.fillStyle='#58422b';
    g.font='bold '+Math.round(26*scale)+'px sans-serif';g.textAlign='center';g.fillText(text,c.width/2,c.height*.58);
    const im=new Image();im.src=c.toDataURL('image/jpeg',q);await im.decode();
    return {img:im,cards:[{x:0,y:0,w:im.width,h:im.height,kind:'t',name:known,score:known?1:0}]}
   }
   const a=await tile(red,red),b=await tile(blue,blue),good=await tile(red,'',.98,.7),
         incorrect=await tile('ウィナーズ盃',''),unregistered=await tile(blue,'');
   const photos=[[a,b],[good,incorrect],[unregistered]],u={m:[{t:[red,blue]},{t:[red]},{t:[]}]},C={III:[red],II:[blue]};
   const labels=albumLabelCheck(photos,u,C).map(ps=>ps.map(p=>p.cards[0].name));
   return {labels,original:photos[1][0].cards[0].name}
  }""")
  assert result=={'labels':[['ウィナーズ杯','ガブリエル記念'],['ウィナーズ杯',''],['']],'original':''},result
  print('PASS shared label proof, nonregistered and one-character-different withheld',flush=True)

with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=a.chromium or shutil.which('chromium'));errors=[]
 cases=['join','short-star','short-text','short-unique','short-ambiguous','long-star','long-text','long-unique','short-dakuten','join-smalltext'] if a.case=='all' else [a.case]
 for c in cases:
  try:test(b,c)
  except Exception as e:print('FAIL',c,e,flush=True);errors.append(c)
 if a.case=='all':
  exact_geometry(b);check_labels(b)
 b.close()
 assert not errors,errors
