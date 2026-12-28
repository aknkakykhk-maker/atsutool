"""Synthetic regression: three old photo stacks, one completely repeated row/block per relative.
No user screenshots, registration identifiers or submitted image pixels."""
import argparse, shutil, sys
from pathlib import Path
from playwright.sync_api import sync_playwright, expect
from compatibility import local_page, URL, ROOT
from trio_album import SETUP

def example(case):
    start=SETUP.index("const im=[[jpg(")
    end=SETUP.index(" const db=", start)
    pack="""
 function art(rows,header,margin,bottom){
   const body=page(rows),top=header?78:0,cv=canvas(710,top+body.height+margin+bottom),g=cv.getContext('2d');
   g.fillStyle='#fefbda';g.fillRect(0,0,cv.width,cv.height);
   if(header){g.fillStyle='#593218';g.fillRect(67,margin+30,622,33);g.fillStyle='#fff5cf';g.font='bold 20px sans-serif';g.fillText('Test family',87,margin+54);
   g.fillStyle='#aa7451';g.beginPath();g.arc(50,margin+39,21,0,7);g.fill()}
   g.drawImage(body,0,top+margin);return cv
 }
 function saved(src,ratio,q){
  const cv=canvas(Math.round(src.width*ratio),Math.round(src.height*ratio));cv.getContext('2d').drawImage(src,0,0,cv.width,cv.height);return cv.toDataURL('image/jpeg',q)
 }
 let tail=a.slice(-1).map(row=>row.map(c=>[...c])),full=b.map(row=>row.map(c=>[...c])),first=d.slice(0,1).map(row=>row.map(c=>[...c]));
 const which=CASE;
 if(which==='parent-change')tail[0][2]=['回避','能力'];
 if(which==='grandpa-change')full[1][2]=['回避','能力'];
 if(which==='grandma-change')first[0][2]=['近距離技（黒）','技'];
 const im=[[saved(art(a,true,5,3),1,.86),saved(art(tail,false,4,8),.92,.72)],
  [saved(art(b,true,2,8),.95,.72),saved(art(full,true,5,2),1,.87)],
  [saved(art(first,true,3,2),.93,.73),saved(art(d,true,5,3),1,.87)]];
 """
    return SETUP[:start]+pack.replace('CASE',repr(case))+SETUP[end:]

def small_labels(case):
    """A difference of one dakuten/handakuten in an otherwise identical JPEG."""
    font="g.font='bold 20px sans-serif'"
    assert font in SETUP
    src=SETUP.replace(font,"g.font='14px Noto Sans CJK JP'")
    start=src.index(" const im=[[");end=src.index(" const db=",start)
    art="""
 const label='勇ぱたきの花さき',v=CASE;
 const sets=[a.map(r=>r.map(c=>[...c])),a.map(r=>r.map(c=>[...c])),a.map(r=>r.map(c=>[...c]))];
 for(const [i,row] of [[0,3],[1,2],[2,0]])sets[i][row][2]=[label,'能力'];
 function headed(rows){const mid=page(rows),cv=canvas(710,mid.height+70),g=cv.getContext('2d');
   g.fillStyle='#fefbda';g.fillRect(0,0,710,cv.height);g.fillStyle='#5d3510';g.fillRect(52,17,630,35);
   g.fillStyle='#fff';g.font='23px sans-serif';g.fillText('Fixture family',105,43);g.drawImage(mid,0,70);return cv}
 function save(input,y,h,shifted){
   const cv=canvas(710,h),g=cv.getContext('2d');g.fillStyle='#fefbda';g.fillRect(0,0,710,h);
   const t=shifted?.998:1;g.drawImage(input,0,y,710,h,shifted?1:0,shifted?2:0,710*t,h*t);return cv.toDataURL('image/jpeg',shifted?.78:.93)
 }
 const im=sets.map((s,i)=>{
   const old=headed(s),next=s.map(row=>row.map(c=>[...c]));
   if(v.split(':')[1]===['parent','grandpa','grandma'][i])next[[3,2,0][i]][2][0]=v.startsWith('hand')?'勇ばたきの花さき':'勇ぱたきの花ざき';
   const other=headed(next);
   if(v.split(':')[1]===['parent','grandpa','grandma'][i]&&old.toDataURL()===other.toDataURL())throw Error('Font does not expose diacritic');
   const tail=70+83*3-1,first=70+83+3;
   if(i===0)return [save(old,0,old.height,false),save(other,tail,other.height-tail,true)];
   if(i===1)return [save(old,0,old.height,false),save(other,0,other.height,true)];
   return [save(other,0,first,false),save(old,0,old.height,true)]
 });
 """
    return src[:start]+art.replace('CASE',repr(case))+src[end:]

def run(browser,root,width,case,out=None,baseline=False):
    page,errors=local_page(browser,root,width,{320:568,390:844,430:932}[width])
    try:
        page.goto(URL+'#home');saved=page.evaluate(small_labels(case) if ':' in case else example(case));page.goto(URL+'?album=nested#list')
        page.locator('[data-hopen="sample-three"]').first.click()
        page.locator('#hsd button.trioOpen').click();expect(page.locator('#trio .trioPart')).to_have_count(3)
        got=page.locator('#trio .trioPart').evaluate_all('es=>es.map(s=>[s.querySelectorAll(".albumImage").length,s.querySelectorAll(".albumImage img").length])')
        if out: page.screenshot(path=str(out))
        want=[2 if case==role+'-change' or case.endswith(':'+role) else 1 for role in ('parent','grandpa','grandma')]
        print(width,case,'groups + original images:',got,'wanted groups',want,flush=True)
        if not baseline:
            assert [n for n,_ in got]==want and [n for _,n in got]==[2,2,2],got
            assert page.evaluate("localStorage.getItem('lmf_hiden_v1')")==saved and not errors
            assert page.locator('#trioView').evaluate('v=>v.scrollHeight<=v.clientHeight+1&&v.scrollWidth<=v.clientWidth+1')
    finally:page.close()

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('root',type=Path,nargs='?',default=ROOT);ap.add_argument('--chromium',default=shutil.which('chromium'));ap.add_argument('--webkit');ap.add_argument('--width',type=int,default=390);ap.add_argument('--preview',type=Path);ap.add_argument('--case');ap.add_argument('--before',action='store_true');a=ap.parse_args()
    with sync_playwright() as p:
        b=p.webkit.launch(executable_path=a.webkit) if a.webkit else p.chromium.launch(executable_path=a.chromium)
        for case in [a.case] if a.case else ('join','parent-change','grandpa-change','grandma-change','tiny:identical','daku:parent','daku:grandpa','daku:grandma','hand:parent','hand:grandpa','hand:grandma'):
            run(b,a.root,a.width,case,a.preview if case=='join' else None,a.before)
        b.close()
