"""Browser tests for catalog data, explicit selections, kit backups and lookup on mobile.

python tests/monster_book.py [--out /tmp/guide] [--mirror /path/to/offline/mirror]
The optional mirror check uses catalog references as supplemental inputs, never as real screenshots.
"""
import argparse
import base64
import hashlib
import json
import re
import shutil
from pathlib import Path

from playwright.sync_api import expect,sync_playwright
import recognition as rec

ROOT = rec.ROOT
rec.HARNESS = rec.HARNESS.replace(
    'SHOT, runShots,', 'SHOT, monsterBook, bookSymbol, bookTiles, transferUnits, liveBackup, draftConflict, combineShot, runShots,')
SIZES = {390:844, 320:568, 430:932}


def check_data(page):
    assert not page.evaluate("performance.getEntriesByType('resource').some(r=>r.name.includes('/portraits/'))")
    tiles = page.evaluate("""async()=>{
       const {bookTiles,bookSymbol,monsterBook}=recHarness;
       for(const url of bookTiles){
         const im=new Image();im.src=url;await im.decode();
         if(im.naturalWidth!==384||im.naturalHeight!==384)throw Error(url)
       }
       const el=document.createElement('div');
       return monsterBook.list.map((x,i)=>{
         el.innerHTML=bookSymbol(x);
         const {backgroundImage,backgroundPosition}=el.firstChild.style;
         if(!backgroundImage.includes(bookTiles[Math.floor(i/36)])||
            backgroundPosition!==(i%6*20)+'% '+(Math.floor(i/6)%6*20)+'%')throw Error(x.n);
         return backgroundImage+' '+backgroundPosition
       })
    }""")
    assert len(set(tiles)) == len(tiles) == 373
    v = page.evaluate("""async()=>{
       const r=recHarness,b=r.monsterBook;
       const fields=b.list.map(x=>x.id);
       for(const x of b.list){
        if(b.byId.get(x.id)!==x||b.search(x.n)[0]!==x||!(/^[A-G]{9}$/).test(x.ranks))throw Error(x.id);
        const u=r.hnorm({m:[{n:x.n}],sp:[x.sp],sub:[x.calc],book:[x.id]});
        const [v]=r.transferUnits(JSON.stringify([u]));
        if(v.book[0]!==x.id||b.current(v,0)!==x)throw Error('backup '+x.id)
       }
       const input=(n,grp)=>({m:[0,1,2].map(()=>({missing:false,n,nb:0,t:[],fx:[],dc:[]})),grp});
       const a=input('テスト'),s=input('テスト','地形');
       if(r.draftConflict(a,s)||(await r.combineShot(a,s)).grp!=='地形'||
         (await r.combineShot(s,a)).grp!=='地形'||!r.draftConflict(s,input('テスト','赤')))throw Error('groups');
       return [fields.length,new Set(fields).size,new Set(b.list.map(x=>x.n)).size,
        new Set(b.list.map(x=>x.sp)).size,b.list.filter(x=>x.calc==='レア等').length]
    }""")
    assert v == [373,373,373,34,139], v
    html=(ROOT/'index.html').read_text()
    file,digest = re.search(r"const bookFile='(ocr/faces-([0-9a-f]{12})\.bin)'",html).groups()
    data=(ROOT/file).read_bytes()
    assert hashlib.sha256(data).hexdigest().startswith(digest)
    assert len(data)==373*(4+3*69)
    print('373 unique names, 34 main, 139 other sub, 3357 aptitude ranks, backup and group conflict OK')


def ui(page,width,out):
    l=page.locator
    page.set_viewport_size({'width':width,'height':SIZES[width]})
    def tap(q):
        el=l(q).first
        el.evaluate("el=>el.scrollIntoView({block:'center',behavior:'instant'})")
        el.tap()
    def take(name):
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        assert page.evaluate("[...document.querySelectorAll('dialog[open]')].every(e=>e.scrollWidth<=e.clientWidth)")
        if out and width==390:
            out.mkdir(parents=True,exist_ok=True)
            page.wait_for_timeout(350)  # Wait for the touch highlight to fade.
            page.screenshot(path=out/(name+'.png'),animations='disabled')
    tap('#hreg [data-hadd]')
    l('#he_m0').fill('あおぞら')
    tap('[data-book-open="e|0"]')
    expect(l('#bookTotal')).to_have_text('373体')
    tap('[data-book-more]')
    expect(l('#monsterBook article')).to_have_count(42)
    l('#bookQuery').fill('ももん&はむすけ')
    expect(l('#bookTotal')).to_have_text('1体')
    l('#bookQuery').fill('えーでる')
    expect(l('#bookTotal')).to_have_text('1体')
    l('#bookAura').select_option('青')
    expect(l('#bookTotal')).to_have_text('0体')
    l('#bookAura').select_option('赤')
    l('#bookMain').tap()
    l('#speciesGrid [data-kind="プラント"]').tap()
    tap('#monsterBook article summary')
    expect(l('#monsterBook .bookStats > span')).to_have_count(9)
    expect(l('#monsterBook article a')).to_have_attribute('rel','noopener noreferrer')
    take('book-detail')
    tap('#monsterBook [data-book-id="2180"]')
    expect(l('#he_m0')).to_have_value('あおぞら')
    expect(l('[data-hsp="0"]')).to_have_attribute("value",'プラント')
    expect(l('[data-hsub="0"]')).to_have_attribute("value",'レア等')
    take('book-selected')
    tap('[data-heo="1"]')
    tap('[data-book-open="e|1"]')
    l('#bookQuery').fill('ざん')
    tap('#monsterBook [data-book-id="3434"]')
    expect(l('#he_m1')).to_have_value('ザン')
    tap('[data-heo="2"]')
    l('#he_m2').fill('ライガー')
    expect(l('[data-hsp="2"]')).to_have_attribute("value",'')
    tap('[data-book-suggest="e|2"][data-book-id="0909"]')
    expect(l('[data-hsub="2"]')).to_have_attribute("value",'ライガー')
    page.reload()
    tap('#nav [data-tab=home]')
    tap('#home .resume[data-direct-manual]')
    expect(l('[data-hsub="2"]')).to_have_attribute("value",'ライガー')
    tap('[data-hsave]')
    l('#hl [data-hopen]').first.wait_for()
    expect(l('#hl [data-hopen] .bookIcon').first).to_have_attribute('aria-label','エーデルロート')
    assert not page.evaluate('recHarness.library()[0].ic.some(Boolean)')
    found=page.evaluate("""()=>{
       const r=recHarness,copy=r.transferUnits(r.liveBackup())[0],u=r.library()[0];
       return [u.book,copy.book,u.n,u.m.map(m=>m.n),copy.sub,copy.sp]
    }""")
    assert found==[['2180','3434','0909']]*2+['あおぞら',['あおぞら','ザン','ライガー'],
        ['レア等','ザン','ライガー'],['プラント','ザン','ライガー']],found
    for text in ['あおぞら','えーでるろーと','赤オーラ','幻霊','ノーブル','ざん','らいがー']:
        l('#hq').fill(text)
        expect(l('#hl [data-hopen]')).to_have_count(1)
    tap('#hl [data-hopen]')
    tap('#setf [data-hedit]')
    tap('[data-book-open="e|0"]')
    l('#bookQuery').fill('ざん')
    tap('#bookRename')
    tap('#monsterBook [data-book-id="3434"]')
    expect(l('#he_m0')).to_have_value('ザン')
    tap('[data-hsp="0"]')
    tap('#speciesGrid [data-kind="ゴーレム"]')
    expect(l('[data-book-member="e|0"]')).not_to_contain_text('ザン')
    tap('[data-hsave]')
    page.wait_for_function("recHarness.library()[0].sp[0]==='ゴーレム'")
    row=page.evaluate('()=>recHarness.library()[0]')
    assert row['book']==['','3434','0909'] and row['m'][0]['n']=='ザン'
    print('search, select, keep alias, rename, reload, restore, unlink OK',width,flush=True)


def face_negatives(page):
    result=page.evaluate("""async()=>{
       const r=recHarness,b=r.monsterBook,canvas=document.createElement('canvas');
       const g=canvas.getContext('2d');canvas.width=canvas.height=64;
       const tests=Object.values(r.IC).filter(Boolean);
       tests.push(canvas.toDataURL());
       for(const color of ['#fff','#111','#e5bd16','#5678bb']){
        g.fillStyle=color;g.fillRect(0,0,64,64);tests.push(canvas.toDataURL())
       }
       let seen=0;
       for(const ic of tests){
        const q=b.query(ic);await q.ready;
        if(q.failed)throw Error('load');
        if(b.suggestions({m:[{n:''}],ic:[ic]},0).choices.length)seen++;
       }
       return [tests.length,seen]
    }""")
    print('different art, blank, transparent',result,flush=True)
    assert result == [40,0], result


def missing_assets(page):
    # No loss of typed names or access to the text catalog on a stale/partial response.
    for response in [b'', b'wrong' * 16000, None]:
        page.route('**/faces-*.bin', lambda r: r.fulfill(status=200,body=response)
                   if response is not None else r.abort())
        page.reload()
        rec.start(page)
        state=page.evaluate("""async()=>{
          const r=recHarness,b=r.monsterBook;
          window.probe={ic:[r.IC.ハム],m:[{n:'ハム'}]};
          const q=b.prepare(probe,0);await q.ready;
          return [q.failed,b.suggestions(probe,0).choices[0]?.entry.n,b.search('ザン')[0].n]
        }""")
        assert state==[True,'ハム','ザン'],state
        page.unroute('**/faces-*.bin')
        assert page.evaluate("""async()=>{
           const b=recHarness.monsterBook;b.retry();
           const q=b.prepare(probe,0);await q.ready;
           return !!q.done&&!q.failed&&q.candidates.length>0
        }""")
    print('empty, damaged, missing catalog → name search and retry OK',flush=True)


def references(page,mirror):
    # These are the strategy-site icons, processed with a circular mask, scale and JPEG changes.
    labels=page.evaluate('()=>recHarness.monsterBook.list.map(x=>x.id)')
    hits=[]
    for first in range(0,len(labels),12):
        batch=labels[first:first+12]
        urls=['data:image/jpeg;base64,'+base64.b64encode((mirror/(i+'.jpg')).read_bytes()).decode() for i in batch]
        hits.extend(page.evaluate("""async ([batch,urls])=>{
          const b=recHarness.monsterBook,out=[];
          for(const [j,url] of urls.entries()){
           const el=new Image();el.src=url;await el.decode();
           const cv=document.createElement('canvas');cv.width=cv.height=56;
           const g=cv.getContext('2d');
           g.fillStyle='#e9d5af';g.fillRect(0,0,56,56);
           g.save();g.beginPath();g.arc(28,28,24,0,2*Math.PI);g.clip();
           g.filter='brightness(.88)';g.drawImage(el,0,2,56,56);g.restore();
           g.fillStyle='#773678';g.fillRect(33,0,23,19);
           const ic=cv.toDataURL('image/jpeg',.73);
           const q=b.query(ic);await q.ready;
           const candidates=b.suggestions({m:[{n:''}],ic:[ic]},0).choices;
           out.push({rank:candidates.findIndex(c=>c.entry.id===batch[j]),given:candidates.length,
            different:q.candidates.find(c=>c.entry.id!==batch[j])?.score||0})
          }
          return out
        }""",[batch,urls]))
    top=sum(v['rank']==0 for v in hits)
    inside=sum(v['rank']>=0 for v in hits)
    blank=sum(not v['given'] for v in hits)
    print('reference-derived only',len(hits),'top',top,'in choices',inside,'empty',blank,
          'nonmatches >= threshold',sum(v['different']>=.755 for v in hits),flush=True)
    assert len(hits)==373 and top>=340 and inside>=top


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--mirror',type=Path)
    parser.add_argument('--only',choices=['data','ui','refs'])
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args=parser.parse_args()
    with sync_playwright() as pw:
        browser=pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        if args.only in [None,'data','refs']:
            with rec.site(browser,ROOT,mobile=True) as page:
                check_data(page)
                missing_assets(page)
                face_negatives(page)
                if args.mirror:references(page,args.mirror)
        if args.only in [None,'ui']:
            for w in SIZES:
                with rec.site(browser,ROOT,mobile=True) as page:ui(page,w,args.out)
        browser.close()
