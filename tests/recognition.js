// This file runs only via tests/recognition.py on a loopback copy. It is never shipped to a real user.
async function recognitionFixture(){
  const r = window.recHarness;
  if (window.__SHOT.ready) await window.__SHOT.ready();
  await r.SHOT.warm();
  const image = async url => {
    const im = new Image();
    im.src = url;
    await im.decode();
    return im;
  };
  const canvas = (w, h) => {
    const cv = document.createElement('canvas');
    cv.width = w;
    cv.height = h;
    return cv;
  };
  const asFile = async (cv, file, quality=1) => {
    const type = quality===1?'image/png':'image/jpeg';
    return new File([await new Promise(resolve=>cv.toBlob(resolve,type,quality))],file,{type});
  };
  const sample = name => image('guide/guide-game-'+name+'.png');
  const variants = {
    original:[1,1,1,0,0,0],
    small:[.77,.84,1,0,0,0],
    dark:[1,.78,.72,33,65,37],
    bright:[1.31,.86,1.14,0,0,21]
  };
  async function read(name,variant) {
    const im=await sample(name);
    const [scale,q,lum,left,right,top]=variants[variant];
    const cv=canvas(Math.round(im.width*scale)+left+right,Math.round(im.height*scale)+top);
    const g=cv.getContext('2d');
    g.fillStyle='#111';
    g.fillRect(0,0,cv.width,cv.height);
    // WebKit may not implement CanvasRenderingContext2D.filter. Apply the
    // brightness to the photo only, leaving the dark padding unmodified.
    const nativeFilter='filter' in g;
    if(nativeFilter)g.filter='brightness('+lum+')';
    g.drawImage(im,left,top,cv.width-left-right,cv.height-top);
    if(!nativeFilter&&lum!==1){
      const pic=g.getImageData(left,top,cv.width-left-right,cv.height-top),pixels=pic.data;
      for(let i=0;i<pixels.length;i+=4){
        pixels[i]*=lum;pixels[i+1]*=lum;pixels[i+2]*=lum;
      }
      g.putImageData(pic,left,top);
    }
    const label=name+'-'+variant;
    const file=variant==='original'?
      new File([await (await fetch(im.src)).blob()],label+'.png',{type:'image/png'}):
      await asFile(cv,label+'.jpg',q);
    r.reset();
    const start = performance.now();
    await r.runShots([file]);
    const ms = Math.round(performance.now() - start);
    const rv=r.review(),it=rv.items[0],members=it?.m||[];
    const cards=members.flatMap((m,i)=>r.rgCards(m,{II:[],III:[]}).map(e=>[i,e.k,e.n,e.s]));
    return {name,variant,ms,kind:it?.sourceKind||(it?'legacy':rv.slots.length?'select':'unknown'),
      names:members.map(m=>m.n),powers:[it?.pw||rv.slots[0]?.pw||'',members[1]?.mpw||'',members[2]?.mpw||''],
      cards,pending:it?.pendingDetail?.length||0,invalid:rv.bad.length};
  }
  function drawText(g,t,x,y,size,color='#fff',align='left'){
    g.font='bold '+size+'px "Noto Sans CJK JP",sans-serif';
    g.fillStyle=color;
    g.textAlign=align;
    g.textBaseline='middle';
    g.fillText(t,x,y);
  }
  function rectangle(g,x,y,w,h,color) {
    g.fillStyle=color;
    g.fillRect(x,y,w,h);
  }
  function testCard(g,x,y,title,color,pattern,ink='#57320f') {
    rectangle(g,x,y,198,74,color);
    drawText(g,title,x+99,y+35,18,ink,'center');
    for(let i=0;i<pattern.length;i++){
      const cx=x+99+25*(i-1),cy=y+69;
      g.fillStyle={p:'#f759a7',g:'#ffc627',s:'#cfcfcf'}[pattern[i]];
      g.beginPath();
      for(let j=0;j<10;j++){
        const radius=j%2?6:12,angle=j*Math.PI/5;
        g.lineTo(cx+radius*Math.sin(angle),cy-radius*Math.cos(angle));
      }
      g.closePath();
      g.fill();
    }
  }
  // Freshly drawn, different readings. These labels are not real game screenshots.
  function sheet({power='47,892',name='ライガー',tab=2,boundary=true,role=1}={}){
    const cv=canvas(710,1160),g=cv.getContext('2d');
    rectangle(g,0,0,710,1160,'#fefbda');
    rectangle(g,0,15,710,58,'#695b44');
    drawText(g,'モンスター詳細',355,42,26,'#fff','center');
    rectangle(g,30,96,220,39,'#593110');
    drawText(g,name,50,113,22);
    rectangle(g,93,403,159,49,'#211f1a');
    drawText(g,power,170,423,27,'#fff','center');
    for(let i=0;i<4;i++){
      rectangle(g,29+170*i,471,148,49,i===tab?'#f99b22':'#fff0c8');
      drawText(g,['技','能力','伝授','育成情報'][i],103+170*i,493,19,'#57320f','center');
    }
    if(boundary){
      rectangle(g,30,545,274,3,'#593110');
      rectangle(g,375,545,277,3,'#593110');
      drawText(g,'秘伝',343,544,21,'#593110','center');
    }
    testCard(g,35,575,'命中','#cde4ff','ggs');
    testCard(g,242,575,'砂漠適性','#baee87','ggg');
    testCard(g,448,575,'迷子の魚','#fa9fa6','gss');
    testCard(g,35,660,'近距離適性','#baee87','gsg');
    testCard(g,242,660,'雪山適性','#baee87','ppg');
    testCard(g,448,660,'ウィナーズ杯','#dedede','pgg');
    rectangle(g,80,788,570,30,'#593110');
    drawText(g,role+'体目',92,801,17);
    drawText(g,'カエデ',166,801,19);
    rectangle(g,29,819,51,14,'#201d18');
    drawText(g,'29164',54,825,10,'#fff','center');
    testCard(g,35,845,'回避','#cde4ff','ggs');
    testCard(g,242,845,'ウィナーズ杯','#dedede','ggg');
    testCard(g,448,845,'火山適性','#baee87','ggs');
    return cv;
  }
  async function generated(options){
    const cv=sheet(options);
    const v=await r.SHOT.readDetail(cv);
    if(v?.kind!=='detail')return {kind:v?.kind};
    const entries=await r.SHOT.readDetailCards(v);
    const s=r.detailDraft(v,entries,'fixture.png');
    const {II,III}=r.ucnt(r.buildReviewedUnit(s));
    return {kind:v.kind,n:v.root.n,pw:v.root.pw,heads:v.heads.map(h=>[h.role,h.n,h.pw]),
      cards:entries.map(e=>[e.role,e.k,e.n,e.s]),pending:s.pendingDetail.map(p=>[p.role,p.k,p.guess,p.s]),II,III};
  }
  // One held-out, independently captured frame per query. Only the first is a stored reference.
  async function faces(){
    const icons=[];
    for(const name of ['detail-first','detail-next','detail-last']){
      const v=await r.SHOT.readDetail(await sample(name));
      if(!v?.root?.ic)return null;
      icons.push(v.root.ic);
    }
    return icons;
  }
  async function candidates(ic){
    const hit=r.faceQuery(ic);
    if(hit)await hit.ready;
    return {choices:(hit?.choices||[]).map(a=>[a.sp,a.sub]),auto:!!hit?.auto};
  }
  function seed(ic,edit=false){
    const s=r.detailDraft({root:{n:'見本のあお',ic,pw:'47892'},heads:[
      {role:1,n:'見本のきいろ',ic:r.IC['ライガー'],pw:'29164'},
      {role:2,n:'見本のもも',ic:r.IC['モッチー'],pw:'36812'}]},[
      {role:0,k:'能力',n:'命中',s:2},
      {role:0,k:'大会',n:'ウィナーズ杯',s:3},
      {role:1,k:'大会',n:'ウィナーズ杯',s:2},
      {role:2,k:'大会',n:'ウィナーズ杯',s:1}
    ],'sample.png');
    if(edit){
      const cv=canvas(230,98),g=cv.getContext('2d');
      rectangle(g,0,0,230,98,'#fefbda');
      testCard(g,16,8,'森林適性','#baee87','ggs');
      s.pendingDetail.push({role:null,k:'地形',guess:'森林適性',options:['森林適性','火山適性'],s:2,cut:cv.toDataURL()});
      s.m[1].readNames=['見本のきいろ','見本のきいろう'];
      s.m[2].mpw='';s.m[2].powerOptions=['36812','36817'];
    }
    s.op=true;
    r.setReview(s);
  }
  // Simulate the detector's output. The pseudo-random prints and all observations
  // here are synthetic. They exercise ownership and merging independently of OCR.
  async function continuation(test) {
    const stamp = offset => btoa(Array.from({length:768},(_,j)=>String.fromCharCode((j*77+offset)%251)).join(''));
    const root = {n:'テストの親',pw:'47302',headKey:stamp(1),statusKey:stamp(2)};
    const mk = (role,k,n,s) => ({role,k,n,s});
    const tail = test==='identical-games' ?
      [mk(1,'大会','ウィナーズ杯',1),mk(1,'大会','四大大会完全制覇',2),mk(1,'大会','ガブリエル記念',1)] :
      [mk(1,'地形','雪山適性',1),mk(1,'能力','回避',3),mk(1,'大会','ガブリエル記念',2)];
    const boxes = rows => rows.map(({role},i)=>({role,x0:35+207*(i%3),y0:580+85*Math.floor(i/3)}));
    const more=tail.map(e=>({...e,role:null}));
    const weak=(row,j=1)=>Object.assign(row[j],{options:[row[j].n],n:''});
    const soft=test.startsWith('soft-');
    if(soft){
      if(test.includes('left')||test==='soft-both')weak(tail);
      if(!test.includes('left'))weak(more);
      if(test==='soft-two')weak(more,0);
      if(test==='soft-wrong')more[1].options=['命中'];
      if(test==='soft-multiple')more[1].options.push('命中');
      if(test==='soft-stars')more[1].s=2;
      if(test==='soft-disagree')more[0].n='森林適性';
    }
    const a=r.detailDraft({root,heads:[{role:1,n:'みどり',pw:'31579'}],
      cards:boxes(tail),frame:{W:710}},tail,'second.png');
    if(test==='different-stars')more[1].s=1;
    if(test==='missing-title')more[0].n='';
    const aunt=test==='changed-role'?1:2;
    more.push(mk(null,'ノラモン','モッチー',2),mk(null,'ノーブル','高貴なる幻霊',4),
      mk(aunt,'地形','火山適性',2));
    const nextRoot={...root};
    if(test==='changed-stat'||test==='soft-stat')nextRoot.statusKey=stamp(119);
    if(test==='changed-power')nextRoot.pw='47309';
    const cards=boxes(more);
    const b=r.detailDraft({root:nextRoot,heads:[{role:aunt,n:'みかん',pw:'27186'}],
      cards,lead:cards.slice(0,test==='insufficient'?2:5),frame:{W:710}},more,'first.png');
    if(soft){
      const edge=rows=>rows.slice(0,3).map(({k,n,s},j)=>({k,n,s,ink:stamp([11,77,147][j])}));
      a.m[1].detailEdge=edge(tail);b.carry.edge=edge(more);
      if(test==='soft-similar')b.carry.edge[1].ink=stamp(11);
      if(test==='soft-blur')b.carry.edge[1].ink='';
      if(test==='soft-rival')a.m[0].detailEdge=edge(tail);
      if(test==='soft-left-edited')a.pendingDetail[0].edit={role:0,n:'変更中'};
    }
    if(test==='edited'||test==='soft-edited')b.pendingDetail[1].edit={role:0,n:'変更中'};
    const result=await r.foldDetails(test.endsWith('reverse')?[b,a]:[a,b]);
    const members=result[0].m.map(m=>r.rgCards(m,{II:[],III:[]}));
    return [result.length,result.reduce((n,s)=>n+s.pendingDetail.length,0),
      members.map(m=>m.length),members[1].some(c=>c.k==='ノーブル'&&c.s===4)];
  }
  async function unknownTitles() {
    const c=canvas(710,340),g=c.getContext('2d'),cards=[];
    const samples=[
      ['中距離技（紫）','#fa9fa6'],['近距離技（橙）','#fa9fa6'],['六英雄杯・雪','#dedede'],
      ['幻像','#cf99ff'],['魔法','#cf99ff'],['高貴なる夕陽','#30beff','#ffffff'],
      ['森の達人','#baee87'],['零距離速度','#baee87'],['孤高の夢','#cde4ff']
    ];
    rectangle(g,0,0,710,340,'#fefbda');
    for(const [i,[word,color,ink]] of samples.entries()){
      const x=35+i%3*207,y=20+Math.floor(i/3)*87;
      testCard(g,x,y,word,color,'ggs',ink);
      cards.push({role:1,x0:x,y0:y,x1:x+198,y1:y+80});
    }
    const entries=await r.SHOT.readDetailCards({cards,frame:{c,d:g.getImageData(0,0,710,340).data,W:710,H:340}});
    return entries.map((e,i)=>[samples[i][0],e.n,e.s]);
  }
  async function sameFamily(test) {
    const base={mode:'new',pw:'42651',m:['親','祖父','祖母'].map((n,i)=>({
      raw:n,n,ic:'synthetic'+i,
      fx:[{n:'ライフ',s:i+1},{n:'火山適性',s:3},{n:'中距離技（黒）',s:1}],
      dc:[{k:'大会',n:'ウィナーズ杯',s:2}],t:['ウィナーズ杯']
    }))};
    const list={...structuredClone(base),pwGuess:true};
    const detail={...base,sourceKind:'detail'};
    detail.m[2].powerOptions=['31230','31234'];
    if(test==='stars')list.m[2].fx[0].s=1;
    if(test==='name')detail.m[0].raw=detail.m[0].n='あお';
    if(test==='role')[list.m[2].fx,list.m[1].fx]=[list.m[1].fx,list.m[2].fx];
    if(test==='empty')list.pw='';
    if(test==='power')list.pw='42657';
    if(test==='edit')detail.m[2].edited=true;
    if(test==='order')detail.m[0].fx.reverse();
    if(test==='choice')list.choice='old';
    if(test==='later')list.tgt='old';
    if(test==='low')detail.pwGuess=true;
    if(test==='unread')detail.pendingDetail=[{role:1}];
    if(test==='image')list.m[1].gk='missing-a',detail.m[1].gk='missing-b';
    const rows=[list,detail];
    if(test==='third')rows.push(structuredClone(list));
    const manual=!!r.sameFamilyOption({list:rows.map(s=>({s}))});
    await r.matchScreens(rows,test==='draft'?[detail]:rows.slice());
    return [rows.length,list.sourceKind||'',list.m[2].powerOptions?.length||0,manual]
  }
  window.recTest={read,generated,candidates,faces,seed,continuation,unknownTitles,sameFamily};
}
