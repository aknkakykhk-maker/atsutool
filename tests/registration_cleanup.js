// Verification-only hooks in an intercepted local test document.
// All images are synthetic. No private files, saved profiles or public examples.
window.probe=(()=>{
 const made=new Set(),tmp=()=>shotKey();
 const original=URL.createObjectURL.bind(URL),revoke=URL.revokeObjectURL.bind(URL);
 URL.createObjectURL=(obj)=>{const url=original(obj);made.add(url);return url};
 URL.revokeObjectURL=(url)=>{made.delete(url);revoke(url)};
 const delay=n=>new Promise(r=>setTimeout(r,n));
 const barrier=async()=>{await delay(15);await gTx('readonly',s=>s.count())};
 const key='kept:0',ref=['legacy-safe'];
 const m=n=>({n,raw:n,ic:'',nb:0,t:[],bm:[],ld:[],fx:[],unk:0});
 const unit=()=>({id:'kept',n:'保存済み',pw:'33445',sp:['ドラゴン','ハム','ガリ'],m:['保存済み','先祖甲','先祖乙'].map(m),ic:[stamp('navy'),'', '']});
 const item=(gk,part=false)=>({use:!part,useT:true,n:'検査',pw:'12345',joinPending:part,m:['検査','祖先１','祖先２'].map((n,i)=>({...m(n),gk:i?'':gk})),ed:-1});
 const view=(items,bad=[])=>({items,busy:false,slots:[],bad});
 function stamp(shade){
   const cv=document.createElement('canvas');cv.width=cv.height=64;
   const x=cv.getContext('2d');x.fillStyle=shade;x.fillRect(0,0,64,64);x.fillStyle='white';x.fillRect(12,18,38,25);return cv.toDataURL()
 }
 const prepare=async()=>{await gReady;await loadTemplates();await barrier()};
 const seed=async()=>{localStorage.setItem(HK,JSON.stringify([unit()]));await gPut(key,ref)};
 const edit=()=>{RV.items[0].n='他のタブの入力';RV.items[0].nTouched=true;writeDraft()};
 const two=async(andSave=true)=>{
   const a=tmp(),b=tmp();
   await gPut(a,['alpha']);await gPut(b,['beta']);
   RV=view([item(a),item(b,true)]);if(andSave)writeDraft();renderRev();
 };
 const skip=async()=>{await chooseJoin(1,'skip');flushDraft()};
 const cancel=async()=>{
  if(RV?.busy)document.querySelector('[data-rvstop]').click();
  else if(RV){document.querySelector('[data-rvcancel]')?.click();if(RV?.ask)document.querySelector('[data-rvcancel]')?.click()}
  await barrier()
 };
 const old=async mode=>{
  const age='rv-'+(Date.now()-3*864e5)+'-obsolete';
  await gPut(age,['old']);
  if(mode==='broken')localStorage.setItem(RVK,'{"items":');
  if(mode==='retained'){
    const sample=item('');
    sample.carry={gk:age};
    RV=view([sample]);writeDraft()
  }
 };
 const inspect=async()=>{
  await barrier();
  const keys=await gTx('readonly',s=>s.getAllKeys());
  let saved;try{saved=JSON.parse(localStorage.getItem(RVK)||'null')}catch(e){saved={broken:true}}
  const uses=list=>(list||[]).flatMap(a=>[...a.m.map(x=>x.gk),a.carry?.gk].filter(Boolean));
  const keep=new Set([...uses(saved?.items),...uses(RV?.items)]);
  const temp=keys.filter(k=>k.startsWith('rv-'));
  const inventory=JSON.parse(localStorage.getItem(HK)||'[]');
  const u=inventory.find(x=>x.id==='kept');
  return {seeded:!!u,safe:!u||JSON.stringify(u)===JSON.stringify(unit())&&JSON.stringify(await gGet(key))===JSON.stringify(ref),temp:temp.length,
   orphan:saved?.broken?0:temp.filter(k=>!keep.has(k)).length,missing:[...keep].filter(k=>!keys.includes(k)).length,
   urls:made.size,busy:!!RV?.busy,leakedCache:(!RV&&facePixels.has(stamp('red')))?1:0,draft:!!saved};
 };
 const gen=async(mode='tiny',i=0)=>{
   const cv=document.createElement('canvas');
   cv.width=mode==='tiny'?320:1170;cv.height=mode==='tiny'?480:2532;
   if(mode.startsWith('detail')){cv.width=710;cv.height=1380}
   const x=cv.getContext('2d',{willReadFrequently:true});
   x.fillStyle='#fefadc';x.fillRect(0,0,cv.width,cv.height);
   if(mode.startsWith('detail')){
    x.fillStyle='rgb(105,91,68)';x.fillRect(60,35,590,55);
    x.fillStyle='#583216';x.fillRect(34,112,226,47);
    x.fillStyle='white';x.font='bold 23px sans-serif';x.fillText('テスト',51,142);
    x.fillStyle='black';x.fillRect(108,420,128,44);
    x.fillStyle='white';x.font='bold 23px sans-serif';x.fillText('12345',135,451);
    x.fillStyle='rgb(236,150,45)';x.fillRect(mode==='detail'?365:20,480,145,60);
    x.fillStyle='#583216';x.fillRect(14,562,266,3);x.fillRect(412,562,255,3);
    x.fillRect(317,558,50,12);x.fillStyle='#ddc4b6';x.fillRect(35,590,198,74);
   }
   if(mode==='noband'||mode==='selection'){
    x.fillStyle='#ddc4b6';x.fillRect(152,860,296,116);
    if(mode==='selection'){
     x.fillStyle='#ffff00';x.fillRect(455,210,5,370);
     x.fillStyle='#000';x.fillRect(480,410,175,46);
     x.fillStyle='#fff';x.font='bold 37px sans-serif';x.fillText('12345',503,446);
    }
   }
   if(mode==='read')for(const [j,name] of ['テスト親','祖父','祖母'].entries()){
    const y=152+j*530,px=j===0?182:230,left=j===0?152:178;
    x.fillStyle='#583216';x.fillRect(px,y,1072-px,56);x.fillStyle='white';x.font='bold 36px sans-serif';x.fillText(name,px+56,y+41);
    x.fillStyle='#d4b046';x.beginPath();x.arc(px-49,y+12,38,0,Math.PI*2);x.fill();
    for(let k=0;k<3;k++){
      x.fillStyle='#ddc4b6';x.fillRect(left+(j===0?312:295)*k,y+94,j===0?296:276,116);
    }
   }
   x.fillStyle='black';x.fillRect(90,cv.height-28,24+i,5);
   return new File([await new Promise(ok=>cv.toBlob(ok,'image/png'))],'shot-'+i+'.png',{type:'image/png'})
 };
 // Deterministically pause or fail at a point after the first real IndexedDB write.
 const staged=async(kind)=>{
  let reached,resume;
  const gate=new Promise(r=>reached=r),pause=new Promise(r=>resume=r);
  SHOT.warm=async()=>true;
  SHOT.readDetail=async img=>{
   const c=document.createElement('canvas');c.width=320;c.height=480;
   c.getContext('2d').drawImage(img,0,0);
   return {kind:'detail',root:{n:'練習',pw:'12345'},heads:[],cards:[{role:0,x0:4,y0:15,x1:90,y1:96}],frame:{W:320,H:480,c}}
  };
  SHOT.readDetailCards=async()=>[{role:0,k:'能力',n:'ちから',s:2}];
  SHOT.readTournaments=async()=>{reached();if(kind==='failure')throw Error('synthetic failure');if(kind==='stop'||kind==='append')await pause};
  const task=runShots([await gen()]).catch(()=>{});
  if(!await Promise.race([gate.then(()=>true),task.then(()=>false)]))throw Error('No image checkpoint');
  if(kind==='stop'||kind==='append'){await cancel();resume()}
  await task;flushDraft()
 };
 const check=async name=>{
   let expected=true;
   if(name==='branches'){
    const old=SHOT.readShot,slot=SHOT.readSlot,sourceDetail=SHOT.readDetail,log=[];
    SHOT.readShot=(...a)=>{const r=old(...a);log.push(['legacy',r.heads.length,r.cards.length]);return r};
    SHOT.readSlot=(...a)=>{const r=slot(...a);log.push(['slot',r.length]);return r};
    SHOT.readDetail=async(...a)=>{const r=await sourceDetail(...a);log.push(['detail',r?.kind||'-']);return r};
    const summary=[];
    for(const mode of ['detail','detailOther','read','selection','noband']){
     const file=await gen(mode),im=await createImageBitmap(file);
     const raw=old(im);im.close();
     await runShots([file]);flushDraft();
     summary.push({mode,raw:[raw.heads.length,raw.cards.length],path:log.splice(0),result:[RV.items.length,RV.slots.length,RV.bad.length],
      names:RV.items.map(s=>s.m.map(m=>m.raw)),powers:RV.slots.map(s=>s.pw),images:RV.items.map(s=>s.m.map(m=>!!m.gk))});
     await cancel()
    }
    const [detail,other,legacy,selection,empty]=summary;
    expected=JSON.stringify(summary.map(r=>r.result))===JSON.stringify([[1,0,0],[0,0,1],[1,0,0],[0,1,0],[0,0,1]])&&
     detail.path.length===1&&other.path.length===1&&detail.images[0][0]&&
     legacy.images[0].every(Boolean)&&legacy.raw[0]===3&&legacy.raw[1]===9&&
     selection.powers[0]==='12345'&&[selection,empty].every(r=>r.raw[0]===0&&r.raw[1]>0&&r.path.at(-1)[0]==='slot');
    return {...await inspect(),expected,summary}
   }else if(['failure','stop','append'].includes(name)){
     if(name==='append')await two();
     const prior=localStorage.getItem(RVK);await staged(name);
     expected=!RV?.busy&&localStorage.getItem(RVK)===prior&&(!prior||RV?.items?.length===2)
   }else if(name==='unsupported'){
     SHOT.warm=async()=>true;
     await runShots([await gen(),new File(['bad'],'malformed.jpg',{type:'image/jpeg'})]);
     flushDraft();expected=RV.bad.length===2&&!localStorage.getItem(RVK);await cancel()
   }else if(name==='cancel'){
     await two();await cancel();expected=!localStorage.getItem(RVK)
   }else if(name==='skipbad'){
     await two(false);RV.items[0].joinPending=true;RV.bad=[{why:'unsupported',im:stamp('green')}];writeDraft();
     await skip();await chooseJoin(0,'skip');flushDraft();expected=!localStorage.getItem(RVK)
   }else if(name==='corrupt'){
     RV=view([item(key)]);writeDraft();renderRev();await cancel();expected=!!(await gGet(key))
   }else if(name==='pending_edit'||name==='rename'){
     await two();
     const [a,b]=RV.items;
     if(name==='pending_edit'){
       a.pendingDetail=[{role:1,k:'地形',guess:'砂漠適性',s:2,edit:{role:1,k:'地形',n:'火山適性',s:'2'}}]
     }else{
       a.cardEdits={'[1,"能力|命中",1]':'[1,"能力|ライフ",2]'};
       b.cardEdits={'[1,"能力|命中",3]':'[1,"能力|ちから",2]'};
     }
     writeDraft();renderRev();
     const before=JSON.stringify(a.pendingDetail||a.cardEdits);
     const target=document.querySelector('[data-join="1"][data-how="add"][data-to="0"]');
     await chooseJoin(1,'add',target.dataset.to);flushDraft();
     expected=RV.items.length===2&&draftConflict(a,b)&&!overlapsShot(a,b)&&!cardDialog.open&&
        JSON.stringify(a.pendingDetail||a.cardEdits)===before;
   }else if(name==='slot_link'){
     let ok=true;
     for(const idx of [0,1]){
       const slot={side:2,family:[stamp('red'),stamp('blue'),stamp('green')],c:[],pwi:stamp('orange')};
       const parts=[item(''),item('')],linked=parts[idx];
       parts.forEach(s=>Object.assign(s,{sourceKind:'detail',pw:'',pwGuess:true,pwi:stamp('purple')}));
       attachSelection(linked,slot,true);
       linked.pwi=slot.pwi;linked.pw='54321';
       const joined=await combineShot(...parts);
       ok=ok&&joined.slotLink?.side===2&&joined.pw==='54321'&&joined.pwi===slot.pwi&&joined.m[0].assignedFace&&
        joined.m.every((m,i)=>m.altIc===slot.family[i]);
       RV=view([joined]);writeDraft();renderRev();
       reassignPower(0);flushDraft();
       ok=ok&&RV.slots.length===1&&RV.slots[0].pw==='54321'&&RV.slots[0].pwi===slot.pwi&&
        RV.slots[0].family.every((s,i)=>s===slot.family[i])&&!joined.pw&&!joined.slotLink&&joined.pwi===stamp('purple')
     }
     expected=ok;
   }else if(['manual','auto','quota','whole','full_images','full_auto'].includes(name)){
     await two();
     if(name==='whole')RV.items[0].m[0].whole=true;
     const full=name.startsWith('full_');
     if(full){
       const put=IDBObjectStore.prototype.put;
       IDBObjectStore.prototype.put=function(...args){
        if(args[0]?.length===2)throw new DOMException('quota','QuotaExceededError');
        return put.apply(this,args)
       }
     }
     const old=localStorage.getItem(RVK);
     if(name==='quota'){
      const write=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k===RVK)throw new DOMException('quota','QuotaExceededError');return write.call(this,k,v)}
     }
     if(name==='auto'||name==='full_auto'){
       RV.items=await joinShots(null,RV.items);writeDraft();renderRev()
     }else{
       const target=document.querySelector('[data-join="1"][data-how="add"][data-to="0"]');
       await chooseJoin(1,'add',target.dataset.to);flushDraft();
     }
     const saved=await gGet(RV.items[0].m[0].gk);
     expected=full?
      RV.items.length===2&&RV.items[1].joinPending&&saved?.[0]==='alpha'&&(await gGet(RV.items[1].m[0].gk))?.[0]==='beta':
      RV.items.length===1&&JSON.stringify(saved)==='["alpha","beta"]'&&(name!=='quota'||localStorage.getItem(RVK)===old);
   }else if(name==='saved'||name==='partial'){
     await two();RV.items[1].joinPending=false;RV.items[1].use=false;
     if(name==='saved'){await skipRegistrationSecond()}
     else{RV.items[1].n='保留';RV.items[1].m[0].n='保留';RV.items[1].m[0].raw='保留'}
     RV.items[0].asNew=true;RV.items[0].choice='new';RV.items[0].mode='new';
     writeDraft();renderRev();await saveRev();await barrier();
     const newUnit=HL.find(u=>u.id!=='kept');
     expected=!!newUnit&&JSON.stringify(await gGet(newUnit.id+':0'))==='["alpha"]'&&((name==='saved'&&!RV)||(name==='partial'&&RV?.items.length===1));
   }else if(name==='face'){
     const red=stamp('red');RV=view([item('')]);RV.items[0].m[0].ic=red;
     await faceQuery(red)?.ready;if(!facePixels.has(red))throw Error('No face cache');
     renderRev();await cancel();
     expected=!facePixels.has(red)&&!currentFaces().lookup.has(red);
   }
   const status=await inspect();
   if(name!=='fresh')status.safe=status.safe&&HL.some(u=>u.id==='kept');
   return {...status,expected}
 };
 async function skipRegistrationSecond(){RV.items[1].joinPending=true;await skip()}
 const state={prepare,seed,old,barrier,inspect,check,edit,two,skip,cancel,done:false,timing:null};
 state.timed=(mode,count)=>{
  state.done=false;
  (async()=>{
   const files=[];for(let i=0;i<count;i++)files.push(await gen(mode,i));
   const now=performance.now();await runShots(files);flushDraft();
   state.timing={ms:performance.now()-now,bad:RV.bad.length,items:RV.items.length,slots:RV.slots.length,read:RV.items.map(s=>s.m.map(m=>m.raw)),urls:made.size};
   state.done=true
  })().catch(e=>{state.timing={err:String(e)};state.done=true})
 };
 return state
})();
