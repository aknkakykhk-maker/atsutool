"""Read real, redacted detail screens after removing parts of their borders.

A page is scored on visible labels, role, stars and any wrong number or fabricated name.
This only uses the supplied public game guides. Screen crops aren't new families.
"""
import argparse
from collections import Counter
from pathlib import Path
import shutil

from playwright.sync_api import sync_playwright
from recognition import site, ROOT, LABELS


def read(p, crop, name):
    return p.evaluate("""async ([box,name])=>{
        const src=new Image();
        src.src='guide/guide-game-'+name+'.png';await src.decode();
        const [left,right,upper,bottom]=box;
        const c=document.createElement('canvas');
        c.width=src.width-left-right;c.height=src.height-upper-bottom;
        c.getContext('2d').drawImage(src,-left,-upper);
        const file=new File([await new Promise(resolve=>c.toBlob(resolve))],'screen.png',{type:'image/png'});
        const r=recHarness;r.reset();
        await r.runShots([file]);
        const rv=r.review(),s=rv.items[0],x=s?.m||[];
        const cards=x.flatMap((m,i)=>r.rgCards(m,{II:[],III:[]}).map(t=>[i,t.k,t.n,t.s]));
        return {kind:s?.sourceKind||(s?'legacy':'unknown'),count:rv.items.length,
          cards,names:x.map(m=>m.n),powers:[s?.pw,...x.slice(1).map(m=>m.mpw)],errors:rv.bad.length}
    }""", [crop, name])


def evaluate(b, root, baseline):
    with site(b, root) as p:
        score = Counter()
        for key, bounds in [
                ('left', (20, 2, 0, 0)), ('right', (2, 19, 0, 0)),
                ('both', (18, 24, 0, 0)), ('no-title', (8, 5, 180, 0)),
                ('paper', (0, 0, 516, 0)), ('title-cut', (0, 0, 31, 0))]:
            subtotal = Counter()
            for name, expected in LABELS.items():
                if not name.startswith('detail-'):
                    continue
                row = read(p, bounds, name)
                if key == 'paper' and not baseline:
                    assert not row['powers'][0] and not row['names'][0], 'No parent field remains'
                actual = Counter(map(tuple, row['cards']))
                reference = Counter(expected)
                result = Counter(hit=(actual & reference).total(), wrong=(actual - reference).total(),
                                 max=len(expected), masked=sum(map(bool,row['names'])),
                                 wrong_power=sum(1 for n in row['powers'] if n and n != '12345'),
                                 detail=int(row['kind']=='detail' and row['count']==1))
                if result['hit'] != result['max'] or result['wrong'] or result['wrong_power'] or result['masked']:
                    print(name, dict(result), flush=True)
                subtotal.update(result)
            print('prior' if baseline else 'current', key, dict(subtotal), flush=True)
            score.update(subtotal)
        print('all', dict(score), flush=True)
        if not baseline:
            assert score['wrong'] == score['wrong_power'] == score['masked'] == 0
            assert score['detail'] == 18
            assert score['hit'] == score['max']


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--site', type=Path, default=ROOT)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--engine', choices=['chromium','webkit'], default='chromium')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            if args.baseline:
                evaluate(browser, args.baseline, True)
            evaluate(browser, args.site, False)
        finally:
            browser.close()
