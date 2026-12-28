"""図鑑を加工した補助試験。実スクショでの精度比較とは分けて記録する。

python tests/face_alignment.py [--engine webkit]
"""
import argparse
import shutil

from playwright.sync_api import sync_playwright

import recognition as rec

rec.HARNESS = rec.HARNESS.replace('SHOT, runShots,', 'SHOT, monsterBook, bookTiles, runShots,')


def evaluate(page):
    return page.evaluate(r"""async () => {
        const {monsterBook:b, bookTiles, IC}=recHarness;
        const canvas=document.createElement('canvas');
        canvas.width=canvas.height=64;
        const ctx=canvas.getContext('2d');
        const icons=new Set();
        for(const v of b.list){
            const base=v.n.replace(/[（(][^()（）]+[）)]$/u,'');
            if(base===v.n)continue;
            const a=b.list.find(x=>x.n===base&&x.sp===v.sp&&x.sub===v.sub);
            if(a){icons.add(a);icons.add(v)}
        }
        async function rank(ic,scene){
            const q=b.query(ic,scene);await q.ready;
            if(!q.done||q.failed)throw Error('missing catalog');
            const m=[{n:''}],u={m,ic:[ic],review:{m,sourceKind:scene?'detail':'list'}};
            const choices=b.suggestions(u,0).choices;
            if(q.candidates[0]?.edge&&choices.length&&!choices[0].weak)throw Error('edge must stay provisional');
            return choices
        }
        const rows=[];
        for(const x of icons){
            const ref=new Image();ref.src=bookTiles[Math.floor(x.at/36)];await ref.decode();
            for(const [scale,dx,dy,scene] of [[1,0,0,false],[.94,-3,0,false],[1.15,0,3,false],[1,0,12,true]]){
                ctx.fillStyle='#eddfb7';ctx.fillRect(0,0,64,64);
                ctx.save();
                if(!scene){ctx.beginPath();ctx.arc(32,32,26,0,Math.PI*2);ctx.clip()}
                ctx.drawImage(ref,x.at%6*64,Math.floor(x.at/6)%6*64,64,64,
                              32+dx-scale*32,32+dy-scale*32,64*scale,64*scale);
                ctx.restore();
                if(!scene){ctx.fillStyle='#a24881';ctx.fillRect(39,0,25,24)}
                const choices=await rank(canvas.toDataURL('image/jpeg',.81),scene);
                const at=choices.findIndex(c=>c.entry===x);
                rows.push({at,scene,first:choices[0]?.entry.n===x.n,n:choices.length})
            }
        }
        // 別の絵柄の血統アイコンには、同種を描いたものもある。顔の確定を許さない。
        const samples=Object.values(IC).filter(Boolean);
        let weak=0;
        for(const ic of samples){
            const choices=await rank(ic,true);
            if(choices.some(c=>!c.weak))throw Error('unrelated drawing promoted');
            if(choices.length)weak++
        }
        for(const fill of ['#fff','#111','#e5bd16','#5678bb']){
            ctx.fillStyle=fill;ctx.fillRect(0,0,64,64);
            if((await rank(canvas.toDataURL(),true)).length)throw Error('solid color matched')
        }
        return {rows,weak,icons:samples.length}
    }""")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = pw.webkit.launch() if args.engine == 'webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            with rec.site(browser, rec.ROOT, mobile=True) as page:
                result = evaluate(page)
        finally:
            browser.close()
    rows = result['rows']
    print(args.engine, 'catalog only', len(rows), 'top', sum(row['first'] for row in rows),
          'inside', sum(row['at'] >= 0 for row in rows), 'weak on other art', result['weak'], '/', result['icons'])
    assert result['icons'] == 35 and result['weak'] <= 2, result
    assert len(rows) >= 16 and all(row['at'] == 0 for row in rows), rows
    assert all(row['n'] > 1 for row in rows if not row['scene']), rows


if __name__ == '__main__':
    main()
