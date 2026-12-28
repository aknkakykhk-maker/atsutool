"""3体の秘伝: 公開している文字見本と架空の手持ちだけで、従来の保存形式から開く。"""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright, expect
from compatibility import ROOT, URL, local_page


# Save actual image bytes to the same old IndexedDB shape. Nothing is uploaded.
SETUP = """async()=>{
 const t=await(await fetch('ocr/templates-dce2d0c57b32.json')).json();
 const red='ウィナーズ杯',blue='ガブリエル記念';
 const set={id:'sample-three',n:'春風',pw:'45210',sp:['モッチー','ライガー','ハム'],m:[
  {n:'春風',nb:0,t:[red,blue]}, {n:'こだま',nb:0,t:[red,blue]}, {n:'雪灯り',nb:0,t:[red]}]};
 const colors={'技':'#f1a0a2','能力':'#afe1ef','適性':'#bbe48a','ロード':'#e8a775'};
 function canvas(w,h){const c=document.createElement('canvas');c.width=w;c.height=h;return c}
 function page(rows){
  const c=canvas(710,rows.length*83+6),g=c.getContext('2d');g.fillStyle='#fefbda';g.fillRect(0,0,c.width,c.height);
  rows.forEach((row,i)=>row.forEach(([name,kind],j)=>{
   const x=[35,242,448][j],y=4+i*83,w=198,h=74;
   g.fillStyle=colors[kind]||'#cbcbcb';g.beginPath();g.roundRect(x,y,w,h,6);g.fill();
   g.lineWidth=1.5;g.strokeStyle=kind==='大会'?'#958e88':'#af997a';g.stroke();
   if(kind==='大会'){
    // Reconstitute a synthetic training-pattern tile; no game/user screenshot.
    const code=atob(t.P.find(v=>v[0]===name)[1]),p=canvas(96,28),k=p.getContext('2d'),data=k.createImageData(96,28);
    for(let i=0;i<code.length;i++){let v=code.charCodeAt(i);if(v>127)v-=256;
     const tone=Math.min(247,Math.max(33,183+v*1.6)),o=4*i;[data.data[o],data.data[o+1],data.data[o+2],data.data[o+3]]=[tone,tone,tone,255]}
    k.putImageData(data,0,0);g.drawImage(p,x+6,y+5,w-12,h-25);
   }else{
    g.textAlign='center';g.fillStyle='#634526';g.font='bold 20px sans-serif';g.fillText(name,x+w/2,y+43)
   }
   g.textAlign='center';g.font='bold 18px sans-serif';g.fillStyle='#ca8922';g.fillText('★★★',x+w/2,y+70)
  }));return c
 }
 const a=[[['丈夫さ','能力'],['近距離適性','適性'],['近距離技（白）','技']],[[red,'大会'],[blue,'大会'],['森林適性','適性']],[['深翠の先導者','ロード'],['かしこさ','能力'],['中距離技（赤）','技']],[['雪山適性','適性'],['ライフ','能力'],['命中','能力']]];
 const b=[a[0],a[1],a[3]],d=[a[0],[[red,'大会'],['遠距離技（黄）','技'],['回避','能力']]];
 const jpg=(rows,q)=>page(rows).toDataURL('image/jpeg',q);
 const im=[[jpg(a.slice(0,3),.96),jpg(a.slice(2),.96)],
    [jpg(b.slice(0,2),.97),jpg(b,.96)],[jpg(d,.96)]];
 const db=await new Promise((ok,no)=>{const r=indexedDB.open('lmf_shots',1);r.onupgradeneeded=()=>r.result.createObjectStore('im');r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
 await new Promise((ok,no)=>{const tx=db.transaction('im','readwrite');im.forEach((v,i)=>tx.objectStore('im').put(v,set.id+':'+i));tx.oncomplete=ok;tx.onerror=no});db.close();
 const data=JSON.stringify([set]);localStorage.setItem('lmf_hiden_v1',data);return data
}"""


def exercise(browser,root,width,out,before=False):
    page,errors=local_page(browser,root,width,{320:568,390:844,430:932}[width])
    try:
        page.goto(URL+'#home')
        saved=page.evaluate(SETUP)
        page.goto(URL+'?album=test#list')
        page.locator('[data-hopen="sample-three"]').first.click()
        page.locator('#hsd [data-hsv=g]').click()
        page.locator('#hsd [data-hsv=p]').click()
        page.locator('#hsd [data-gi="2"] img').first.wait_for(timeout=30000)
        page.locator('#hsd button.trioOpen').click()
        page.locator('#trio img').first.wait_for(timeout=30000)
        expect(page.locator('#trio')).to_be_visible()
        if out:
            out.mkdir(parents=True,exist_ok=True)
            page.screenshot(path=out/f'{width}-{"before" if before else "after"}.png',animations='disabled')
        if before:
            return
        expect(page.locator('#trio .trioPart')).to_have_count(3)
        expect(page.locator('#trio .albumImage')).to_have_count(3)
        # Photos from older versions lack the heads. Only in that case add true registered names.
        labels=page.locator('#trio .albumIdentity').all_text_contents()
        assert len(labels)==3 and all(n in labels[i] for i,n in enumerate(['親','祖父','祖母']))
        assert all(n in labels[i] for i,n in enumerate(['春風','こだま','雪灯り'])), labels

        # Parent: one repeated row. Grandfather: almost the full page was repeated.
        states=page.locator('#trio .albumImage').evaluate_all("""els=>els.map(e=>{
          const r=e.getBoundingClientRect();return [r.height/r.width,...[...e.querySelectorAll('.albumMark')].map(m=>m.className)]})""")
        for state,rows,reds,blues in zip(states,[4,3,2],[1,1,1],[1,1,0]):
            assert abs(state[0]-(rows*83+6)/710)<.012, states
            assert state.count('albumMark III')==reds and state.count('albumMark II')==blues,states
        expect(page.locator('#trio .spot,#trio .trioLabel,#trio [data-hlight]')).to_have_count(0)
        assert page.locator('#trioView').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        expect(page.locator('#hsd [data-hlight="cards"]')).to_have_count(1)
        page.locator('#trioClose').click()
        page.locator('#hsd [data-hsv=d]').click()
        page.locator('#hsd [data-hsv=g]').click()
        page.locator('#hsd [data-hlight="common"]').first.click()
        page.locator('#hsd [data-hlight="III"]').first.click()
        page.locator('#hsd button.trioOpen').click()
        expect(page.locator('#trio .albumMark.II')).to_have_count(2)
        page.locator('#trioZoom').click()
        assert page.locator('#trioView').evaluate('e=>e.scrollWidth>e.clientWidth')
        page.keyboard.press('Escape')
        expect(page.locator('#trio')).not_to_be_visible()
        assert page.evaluate("localStorage.getItem('lmf_hiden_v1')")==saved
        assert not errors, errors
    finally:
        page.close()

def conservative(browser,root):
    # Same card position, different card; ambiguous repeated rows; one missing old photo.
    original="const im=[[jpg(a.slice(0,3),.96),jpg(a.slice(2),.96)],"
    cases={
      'blacktop':(original,1),
      'unshared':("const rows=a.slice(2).map(r=>r.map(c=>[...c]));rows[0][1]=['丈夫さ','能力'];const im=[[jpg(a.slice(0,3),.96),jpg(rows,.96)],",2),
      'ambiguous':("const im=[[jpg(Array(6).fill(a[1]),.96),jpg(Array(5).fill(a[1]),.98)],",2),
      'missing':("const im=[[],",0)}
    for key,(replacement,want) in cases.items():
        page,errors=local_page(browser,root,390,844)
        try:
            page.goto(URL+'#home')
            assert original in SETUP
            fixture=SETUP.replace(original,replacement)
            if key=='blacktop':
                fixture=fixture.replace("const jpg=(rows,q)=>page(rows).toDataURL('image/jpeg',q);","const jpg=(rows,q)=>{const src=page(rows),cv=canvas(src.width,src.height+35),g=cv.getContext('2d');g.fillStyle='#111';g.fillRect(0,0,cv.width,cv.height);g.drawImage(src,0,35);return cv.toDataURL('image/jpeg',q)};")
            saved=page.evaluate(fixture)
            page.goto(URL+'?album='+key+'#list')
            page.locator('#hl [data-hopen="sample-three"]').click()
            page.locator('#hsd button.trioOpen').click()
            expect(page.locator('#trio .trioPart')).to_have_count(3)
            top=page.locator('#trio .trioPart').first
            if key!='blacktop':expect(top.locator('.albumImage')).to_have_count(want)
            else:expect(top.locator('.albumIdentity span')).to_have_text('春風')
            if key=='missing':
                expect(top).to_contain_text('画像がないため登録内容を表示')
                expect(top.locator('.kc.III')).to_have_count(1)
            if key=='unshared':
                # Retaining the entire conflicting source keeps its one different card.
                widths=top.locator('.albumImage img').evaluate_all('ls=>ls.map(i=>i.naturalHeight)')
                assert widths==[255,172],widths
            assert page.evaluate("localStorage.getItem('lmf_hiden_v1')")==saved
            assert not errors,errors
            print(key,'OK',flush=True)
        finally:
            page.close()

def source_headers(browser,root,out=None):
    from recognition import site
    import recognition
    recognition.HARNESS += "\nwindow.albumCropTest={keepDetailPages,gGet:k=>gGet(k),SHOT,detailDraft};\n"
    with site(browser,root,warm=False) as page:
        state=page.evaluate("""async()=>{
         const {SHOT,keepDetailPages,gGet,detailDraft}=albumCropTest;
         const c=document.createElement('canvas');c.width=710;c.height=790;
         const g=c.getContext('2d');g.fillStyle='#fefbda';g.fillRect(0,0,710,790);
         // Parent's name rectangle and three origin photo strips are distinct source pixels.
         const label=(x,y,w,text)=>{g.fillStyle='#493015';g.fillRect(x,y,w,28);g.fillStyle='#fff';g.font='bold 19px sans-serif';g.fillText(text,x+5,y+20)};
         label(5,12,240,'春風');label(94,380,550,'1体目 こだま');label(94,570,550,'2体目 雪灯り');
         // Each row belongs to a different monster; the name source sits far above the parent cards.
         const cards=[];
         for(const [i,y] of [[0,256],[1,421],[2,611]])for(const x of [35,242,448]){
          g.fillStyle=['#b5e6f1','#c8eda3','#f3b1b6'][i];g.fillRect(x,y,198,75);
          g.font='bold 15px sans-serif';g.fillStyle='#775035';g.fillText('秘伝',x+60,y+39);
          cards.push({x0:x,x1:x+198,y0:y,y1:y+75,role:i})
         }
         const head={0:{top:233,bottom:254,name:{top:8,bottom:44}},1:{top:370,bottom:418},2:{top:560,bottom:608}};
         const view={frame:{c,W:710,H:790},cards,albumHeads:head,lead:[]};
         const set={m:[{},{},{}]};await keepDetailPages(view,set);
         const saved=await Promise.all(set.m.map(x=>gGet(x.gk)));
         const originals=saved.map(a=>a[0]);
         const ims=[];
         for(const src of originals){const im=new Image();im.src=src;await im.decode();ims.push(im)}
         function sample(im,x,y){const k=document.createElement('canvas');k.width=im.width;k.height=im.height;
          const ctx=k.getContext('2d');ctx.drawImage(im,0,0);return [...ctx.getImageData(x,y,1,1).data.slice(0,3)]}
         const samples=[sample(ims[0],220,16),sample(ims[1],550,20),sample(ims[2],550,20)];
         const dark=v=>v[0]<130&&v[1]<110&&v[2]<90;
         if(!samples.every(dark))throw Error('Missing original name-band pixels: '+JSON.stringify(samples));
         // The second and third images must start with their own rows, never the preceding parent/ancestor.
         if(ims.some(im=>im.width!==710||im.height>180))throw Error('Unrelated source area retained');
         const set2={m:[{},{},{}]};await keepDetailPages({...view,cards:cards.filter(v=>v.role!==1)},set2);
         const partial=await gGet(set2.m[1].gk);if(partial.length!==1)throw Error('Complete header-only source is not preserved');
         const s={id:'source-heads',n:'春風',pw:'45210',sp:['モッチー','ライガー','ハム'],m:[
           {n:'春風',nb:0,t:[]},{n:'こだま',nb:0,t:[]},{n:'雪灯り',nb:0,t:[]}]};
         const db=await new Promise((ok,no)=>{const r=indexedDB.open('lmf_shots',1);r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
         await new Promise((ok,no)=>{const t=db.transaction('im','readwrite');saved.forEach((v,i)=>t.objectStore('im').put(v,s.id+':'+i));t.oncomplete=ok;t.onerror=no});
         db.close();localStorage.setItem('lmf_hiden_v1',JSON.stringify([s]));
         return {samples,sizes:ims.map(im=>[im.width,im.height])}
        }""")
        url=page.url.split('#')[0];page.goto(url+'#list');page.reload()
        page.locator('[data-hopen="source-heads"]').first.click()
        page.locator('#hsd button.trioOpen').click()
        expect(page.locator('#trio .trioPart')).to_have_count(3)
        assert page.locator('#trio .albumIdentity span').count()==0, 'Real source names must not be repeated'
        assert page.locator('#trio .albumImage img').count()==3
        if out:page.screenshot(path=out/'source-name-strips.png',animations='disabled')
        print('source original header pixels and header-only capture OK',state,flush=True)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--site',type=Path,default=ROOT)
    ap.add_argument('--before',action='store_true')
    ap.add_argument('--out',type=Path)
    args=ap.parse_args()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which('chromium'),args=['--no-sandbox'])
        for width in [320,390,430]:
            exercise(b,args.site.resolve(),width,args.out,args.before)
            print(width,'OK',flush=True)
        if not args.before:
            conservative(b,args.site.resolve())
            source_headers(b,args.site.resolve(),args.out)
        b.close()
