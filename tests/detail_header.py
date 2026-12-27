"""Notification overlays and partially visible ancestor bands, using only public drawings."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright
import recognition as rec


CHECK = r"""async () => {
 const {sheet,rectangle,drawText,canvas}=recTest,r=recHarness,results={};
 const notice=g=>{
  rectangle(g,7,0,696,82,'#e9efff');
  drawText(g,'テスト用のお知らせ',20,40,19,'#181e38');
 };
 // Draw the four tab underlines, six independent stat rows and two fictitious ancestors.
 const draw=({tab=2,role=1,title='カエデ',other=false,stat=0,missing=false,blank=false}={})=>{
  const cv=sheet({tab,role}),g=cv.getContext('2d');
  for(let j=0;j<4;j++)rectangle(g,39+170*j,516,128,4,'#755439');
  for(let j=0;j<6;j++)if(!missing||j!==2)drawText(g,String(8123-j*213+(j===3?stat:0)),556,240+j*32,16,'#593110');
  notice(g);
  if(blank)rectangle(g,30,96,220,39,'#fefbda');
  rectangle(g,30,775,49,42,other?'#515ee4':'#53432e');
  rectangle(g,33,777,40,30,other?'#df9f32':'#9ccc70');
  drawText(g,other?'X':'R',55,794,27,'#fff','center');
  rectangle(g,156,788,494,30,'#593110');drawText(g,title,166,801,19);
  return cv
 };
 const read=async (page,options={})=>{
  // First page ends within the first ancestor band. The middle page has a complete
  // first ancestor but only the start of the second. The final page has the second.
  const c=draw(options),out=canvas(710,page==='full'||page==='end'?1000:788+(options.lines??20)),g=out.getContext('2d');
  rectangle(g,0,0,710,out.height,'#fefbda');
  if(page==='first')g.drawImage(c,0,0);
  else{
   g.drawImage(c,0,0,710,526,0,0,710,526);
   const last=draw({role:2,title:'スミレ'});
   g.drawImage(page==='end'?last:c,0,750,710,200,0,542,710,200);
   if(page==='middle')g.drawImage(last,0,750,710,70,0,750,710,70)
  }
  const v=await r.SHOT.readDetail(out);
  if(v?.kind!=='detail')return {kind:v?.kind};
  const rows=await r.SHOT.readDetailCards(v);
  return {kind:v.kind,s:r.detailDraft(v,rows,'drawing.png')}
 };
 const combine=async (...rows)=>r.foldDetails(structuredClone(rows));
 const first=(await read('first')).s,full=(await read('full')).s;
 const middle=(await read('middle')).s,end=(await read('end')).s;
 const valid=(s)=>s?.pw==='47892'&&s.m[0].n==='ライガー'&&!!s.statusKey;
 results.header=[first,full,middle,end].every(valid);
 results.clipped=first?.m[1].missing&&!first.m[1].n&&middle?.m[2].missing&&!middle.m[2].n;
 results.complete=full?.m[1].n==='カエデ'&&full.m[1].mpw==='29164'&&end?.m[2].n==='スミレ';
 for(const [name,opt] of Object.entries({noStats:{missing:true},noName:{blank:true},wrongTab:{tab:1}})){
  const {kind}=await read('first',opt);
  results[name]=kind===(opt.tab?'unsupportedDetail':'partialDetail')
 }
 // A dark notification can resemble a name band. Its text must not be used as a parent name.
 for(const h of [118,148]){
  const cv=draw(),ctx=cv.getContext('2d');
  rectangle(ctx,7,1,696,h,'#272727');drawText(ctx,'テスト通知',49,110,21);
  const view=await r.SHOT.readDetail(cv);
  results['overlay'+h]=view?.kind==='partialDetail'||view?.kind==='detail'&&!view.root.n&&!view.root.headKey
 }
 // Six opaque redaction bars are not six independent values.
 const masked=draw(),ctx=masked.getContext('2d');
 rectangle(ctx,536,228,84,201,'#fefbda');
 for(let j=0;j<6;j++)rectangle(ctx,555,234+j*32,35,12,'#593110');
 const covered=await r.SHOT.readDetail(masked);
 results.maskedStats=covered?.kind==='partialDetail'||covered?.kind==='detail'&&!covered.root.statusKey;
 const src=new Image();src.src='guide/guide-game-detail-first.png';await src.decode();
 const guide=canvas(src.width,src.height),g=guide.getContext('2d');g.drawImage(src,0,0);notice(g);
 results.masked=(await r.SHOT.readDetail(guide))?.kind==='partialDetail';
 if(!results.header)return results;
 results.band=r.detailBand(first,middle)&&r.detailBand(middle,end)&&r.detailBand(first,full);
 for(const [name,images] of Object.entries({forward:[first,middle,end],reverse:[end,middle,first],mixed:[middle,end,first]})){
  const cells=await combine(...images),a=cells[0];
  results[name]=cells.length===1&&a.joined===2&&a.m[1].n==='カエデ'&&a.m[2].n==='スミレ'&&
    a.pendingDetail.length===2&&a.m.map(m=>r.rgCards(m,{II:[],III:[]}).length).join()==='4,3,3'
 }
 const separate=async (a,b)=>{
  if(!a||!b)return false;
  const f=await combine(a,b),v=await combine(b,a);
  return !r.detailBand(a,b)&&!r.detailBand(b,a)&&f.length===2&&v.length===2
 };
 for(const [name,opt] of Object.entries({short:{lines:18},otherFace:{other:true},otherRole:{role:2},
        statDigit:{stat:1},statHundreds:{stat:500},kana:{title:'カエテ'}})){
  results[name]=await separate((await read('first',opt)).s,full)
 }
 for(const [name,prefix] of [['number','カエデ'],['longNumber','アオゾラのサンプル用']]){
  const a=(await read('first',{title:prefix+'1'})).s,b=(await read('full',{title:prefix+'2'})).s;
  results[name]=!!b?.m[1].n&&await separate(a,b)
 }
 const edited=structuredClone(full);edited.m[1].nT=true;
 results.manual=await separate(first,edited);
 // The form keeps missing=true when a value is typed before the next photo arrives.
 const manualName=structuredClone(first),manualPower=structuredClone(first);
 Object.assign(manualName.m[1],{n:'別の名前',nT:true});
 Object.assign(manualPower.m[1],{mpw:'23456',mpwT:true});
 results.manualMissingName=await separate(manualName,full);
 results.manualMissingPower=await separate(manualPower,full);
 const power=structuredClone(full);power.pw='12345';
 results.otherPower=await separate(first,power);
 return results
}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, default=rec.ROOT)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    args = parser.parse_args()
    fixture = Path(rec.__file__).with_suffix('.js').read_text()
    marker = 'window.recTest={'
    assert fixture.count(marker) == 1
    fixture = fixture.replace(marker, marker + 'sheet,rectangle,drawText,canvas,')
    rec.HARNESS = rec.HARNESS.replace('SHOT, runShots,', 'SHOT, runShots, detailBand,')
    with sync_playwright() as pw:
        browser = pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        with rec.site(browser, args.site.resolve(), warm=False) as page:
            page.set_default_timeout(120000)
            page.evaluate('(' + fixture + ')()')
            results = page.evaluate(CHECK)
            print(args.engine, results, flush=True)
            assert all(results.values()), [k for k, ok in results.items() if not ok]
        browser.close()


if __name__ == '__main__':
    main()
