"""通知の写り込み、縮小、暗さ、強い圧縮を、公開の見本画像に重ねて読む。

python tests/disturb.py [--site 比べる版] [--engine webkit] [--json 出力]
見本画像は guide/ の6枚だけ。個人の画像は使わない。通知は自分で描いた絵で、
隠れた札は「読めない」が正しい。数は、直すのに使った画像での物で、知らない画像での実力ではない。
"""
import argparse
import json
import shutil
from collections import Counter
from pathlib import Path

from playwright.sync_api import sync_playwright
from recognition import LABELS, POWERS, ROOT, site

READ = r'''async ([name,o])=>{
 const r=recHarness,im=new Image();im.src='guide/guide-game-'+name+'.png';await im.decode();
 const k=o.scale||1,c=document.createElement('canvas');c.width=Math.round(im.width*k);c.height=Math.round(im.height*k);
 const g=c.getContext('2d');g.imageSmoothingQuality='high';g.drawImage(im,0,0,c.width,c.height);
 if(o.light&&o.light!==1){const p=g.getImageData(0,0,c.width,c.height),d=p.data;for(let i=0;i<d.length;i+=4){d[i]*=o.light;d[i+1]*=o.light;d[i+2]*=o.light}g.putImageData(p,0,0)}
 if(o.fade){g.fillStyle='rgba(255,255,255,'+o.fade+')';g.fillRect(0,0,c.width,c.height)}
 if(o.banner!=null){
  // iPhone の通知の大きさ（幅390に対して、左右8、高さ約72）。
  const u=c.width/390,x=8*u,y=o.banner*u,w=c.width-16*u,h=72*u,dark=o.dark;
  g.fillStyle=dark?'rgba(38,38,42,.95)':'rgba(246,246,248,.95)';g.beginPath();g.roundRect(x,y,w,h,20*u);g.fill();
  g.fillStyle='#34a853';g.beginPath();g.roundRect(x+12*u,y+17*u,38*u,38*u,9*u);g.fill();
  g.fillStyle=dark?'#fff':'#111';g.textBaseline='middle';g.textAlign='left';
  g.font='600 '+14*u+'px "Noto Sans CJK JP",sans-serif';g.fillText('お知らせ',x+62*u,y+26*u);
  g.font=14*u+'px "Noto Sans CJK JP",sans-serif';g.fillText('荷物が届きました 12:34',x+62*u,y+47*u);
 }
 const file=new File([await new Promise(f=>c.toBlob(f,o.jpeg?'image/jpeg':'image/png',o.jpeg||1))],'photo.'+(o.jpeg?'jpg':'png'),{type:o.jpeg?'image/jpeg':'image/png'});
 r.reset();const t=performance.now();await r.runShots([file]);const ms=Math.round(performance.now()-t);
 const v=r.review(),its=v.items,m=its[0]?.m||[];
 return {ms,bad:v.bad.map(b=>b.why),sets:its.length,hold:its.filter(s=>s.joinPending).length,names:m.map(x=>x.n),
  powers:[its[0]?.pw||v.slots[0]?.pw||'',m[1]?.mpw||'',m[2]?.mpw||''],
  pending:its.flatMap(s=>(s.pendingDetail||[]).map(p=>[p.role,p.k,p.s,p.guess,p.options||[]])),
  // 「だれの札か」を聞いている画像の札は、まだ決めていない。
  asked:its.filter(s=>s.joinPending).reduce((n,s)=>n+s.m.reduce((n,x)=>n+r.rgCards(x,{II:[],III:[]}).length,0),0),
  cards:its.filter(s=>!s.joinPending).flatMap(s=>s.m.flatMap((x,i)=>r.rgCards(x,{II:[],III:[]}).map(e=>[i,e.k,e.n,e.s])))}
}'''
CASES = {
    'そのまま': {},
    '通知（明るい・上）': dict(banner=6), '通知（暗い・上）': dict(banner=6, dark=True),
    '通知（名前の帯の上）': dict(banner=60), '通知（札の上）': dict(banner=300),
    '通知（下のほう）': dict(banner=480, dark=True),
    '縮小60%': dict(scale=.6, jpeg=.85), '縮小50%': dict(scale=.5, jpeg=.9), '拡大160%': dict(scale=1.6, jpeg=.9),
    '暗い55%': dict(light=.55, jpeg=.9), '暗い40%': dict(light=.40), '明るい125%': dict(light=1.25, jpeg=.9),
    '白っぽい': dict(fade=.18), '強い圧縮': dict(jpeg=.42), '縮小75%と強い圧縮': dict(scale=.75, jpeg=.5),
}


def score(name, row):
    want, got = Counter(LABELS[name]), Counter(tuple(c) for c in row['cards'])
    hit = got & want
    # ノーブルの固有名だけが読めない札は、誤りではなく「名前は未確認」と数える。
    part = Counter()
    for (o, k, _, s), n in (want - hit).items():
        if k == 'ノーブル':
            part[o, k, k, s] += n
    part &= got - hit
    wrong = sorted((got - hit - part).elements(), key=str)
    power = sum(row['powers'][r] == '12345' for r in POWERS.get(name, []))
    bad_power = sum(row['powers'][r] not in ('', '12345') for r in POWERS.get(name, []))
    return hit.total(), wrong, power, bad_power, sum(bool(n) for n in row['names'])


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--site', type=Path, default=ROOT)
    p.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    p.add_argument('--report', action='store_true', help='数だけ出して、合否を決めない')
    args = p.parse_args()
    total, failed = sum(map(len, LABELS.values())), []
    with sync_playwright() as pw:
        b = pw.webkit.launch() if args.engine == 'webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        with site(b, args.site.resolve()) as page:
            page.set_default_timeout(180000)
            for label, o in CASES.items():
                hits = power = ms = pend = asked = 0
                wrong, notes = [], []
                for name in LABELS:
                    row = page.evaluate(READ, [name, o])
                    h, w, pw_ok, pw_bad, names = score(name, row)
                    hits += h; power += pw_ok; ms += row['ms']; pend += len(row['pending']); asked += row['asked']
                    wrong += [(name, *x) for x in w]
                    if pw_bad: wrong.append((name, 'power', row['powers']))
                    if names: wrong.append((name, 'name', row['names']))
                    if row['bad']: notes.append(name + ': ' + row['bad'][0][:40])
                    if args.report: print('  ', name, h, '/', len(LABELS[name]), 'pending', row['pending'], 'sets', row['sets'], row['hold'], flush=True)
                print(f'{label}: 札 {hits}/{total} 総合力 {power}/8 名前を聞く {pend} だれの札か聞く {asked} 誤り {len(wrong)} {ms/1000:.1f}秒', wrong or '', notes or '', flush=True)
                if wrong: failed.append((label, wrong))
        b.close()
    assert args.report or not failed, failed


if __name__ == '__main__':
    main()
