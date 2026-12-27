"""Exercise role choice for cropped, redacted real list pages and reject guide illustrations."""
import argparse
from collections import Counter
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright
from recognition import site, ROOT, LABELS
from detail_bounds import read as read_edges

READ = """async ([name,top,bottom])=>{
  const src=new Image();src.src='guide/'+name+'.png';await src.decode();
  const c=document.createElement('canvas');c.width=src.width;c.height=src.height-top-bottom;
  c.getContext('2d').drawImage(src,0,-top);
  const file=new File([await new Promise(ok=>c.toBlob(ok))],'photo.png',{type:'image/png'});
  const r=recHarness;r.reset();await r.runShots([file]);
}"""
VIEW = """()=>{
 const r=recHarness,v=r.review(),s=v.items[0];
 return {count:v.items.length,roles:[...document.querySelectorAll('[data-legacyrole]')].map(x=>Number(x.dataset.legacyrole.split('|')[1])),
  used:!!s?.use,hold:!!s?.joinPending,enabled:!!document.querySelector('[data-rvsave]:enabled'),
  bad:v.bad.length,redacted:s?.m.some(m=>!!m.n),slots:v.slots.length,
  cards:s?.m.flatMap((m,i)=>r.rgCards(m,{II:[],III:[]}).map(t=>[i,t.k,t.n,t.s]))||[]}
}"""


def choose(p, role):
    """持ち主を選ぶボタンは「この画像だけで進める」の中。使う人と同じように、開いてから押す。"""
    button=p.locator(f'[data-legacyrole="0|{role}"]')
    if not button.is_visible():
        p.locator('summary',has_text='この画像だけで進める').tap()
    button.tap()


def check(browser, root, prior):
    scores=Counter()
    with site(browser,root,mobile=True) as p:
        p.set_default_timeout(10000)
        def read(name,t=0,b=0):
            p.evaluate(READ,[name,t,b])
            return p.evaluate(VIEW)
        for top in (334,526,559,577,581,584,589,592,595,598,603):
            row=read('guide-game-legacy-next',top,34)
            scores['one_band']+=1
            scores['ask']+=int(2 in row['roles'] and row['hold'] and not row['used'] and not row['enabled'])
            scores['as_parent']+=int(any(c[0]==0 for c in row['cards']) and row['used'])
            if prior:
                continue
            assert scores['one_band']==scores['ask'], (top,row)
            choose(p,2)
            p.locator('[data-join="0"][data-how=new]').tap()
            row=p.evaluate(VIEW)
            assert row['count']==1 and row['used'] and not row['hold'] and not row['redacted'], (top,row)
            assert Counter(map(tuple,row['cards']))==Counter(LABELS['legacy-next'][3:]),(top,row)
            scores['chosen']+=1
        for example in ('game-common','game-full'):
            row=read(example)
            scores['blocked_illustration']+=int(not row['count'] and not row['slots'] and row['bad']==1)
            if not prior:
                assert scores['blocked_illustration']==(1 if example=='game-common' else 2),row
        if not prior:
            for name in ('legacy-first','legacy-next'):
                for left,right in ((22,22),(24,24),(36,12),(34,26),(42,30)):
                    row=read_edges(p,[left,right,88,44],name)
                    assert not any(row['names']),row
                    assert Counter(map(tuple,row['cards']))==Counter(LABELS[name]),(left,right,row)
                    scores['horizontal']+=1
            for role,top,bottom in [(0,174,683),(0,151,760),(0,0,760),(1,603,34)]:
                row=read('guide-game-legacy-first' if role==0 else 'guide-game-legacy-next',top,bottom)
                if row['hold']:
                    assert role in row['roles'],row
                    choose(p,role)
                    if role:
                        p.locator('[data-join="0"][data-how=new]').tap()
                    row=p.evaluate(VIEW)
                assert row['used'] and not row['hold'] and not row['redacted'] and row['cards'],row
                assert all(c[0]==role for c in row['cards']),row
                if role==0:
                    assert Counter(map(tuple,row['cards']))==Counter(LABELS['legacy-first'][:3]),row
                scores['other_role']+=1
        print('prior' if prior else 'current',dict(scores))


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--site',type=Path,default=ROOT)
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args=parser.parse_args()
    with sync_playwright() as pw:
        b=pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            if args.baseline:
                check(b,args.baseline,True)
            check(b,args.site,False)
        finally:
            b.close()
