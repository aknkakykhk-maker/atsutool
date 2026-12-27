"""Score an external, hand-labelled family in fresh local browser contexts.

Provide paths and labels in a JSON file outside either checkout. Never writes files,
prints names, or sends pictures to a server. See docs/recognition.md.
"""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path
import shutil
from statistics import median

from playwright.sync_api import sync_playwright
from recognition import ROOT, site

# Scale, JPEG quality, brightness, left/right/top margins in pixels.
VARIANTS = {
    'original': None,
    'small': [.77, .84, 1, 0, 0, 0],
    'dark': [1, .78, .72, 33, 65, 37],
    'bright': [1.31, .86, 1.14, 0, 0, 21],
}
TRANSFORM = """async v=>{
  const [scale,q,brightness,left,right,top]=v, files=[];
  for(const [i,file] of Array.from(document.querySelector('#fixture').files).entries()){
    const src = new Image();src.src=URL.createObjectURL(file);
    try {
      await src.decode();
      const c=document.createElement('canvas');
      const w=Math.round(src.width*scale),h=Math.round(src.height*scale);
      c.width=w+left+right; c.height=h+top;
      const g=c.getContext('2d');
      g.fillStyle='#111';g.fillRect(0,0,c.width,c.height);
      if('filter' in g)g.filter='brightness('+brightness+')';
      g.drawImage(src,left,top,w,h);
      if(!('filter' in g)&&brightness!==1){
        const pic=g.getImageData(left,top,w,h),d=pic.data;
        for(let j=0;j<d.length;j+=4){d[j]*=brightness;d[j+1]*=brightness;d[j+2]*=brightness}
        g.putImageData(pic,left,top)
      }
      files.push(new File([await new Promise(ok=>c.toBlob(ok,'image/jpeg',q))],i+'.jpg',{type:'image/jpeg'}));
    } finally { URL.revokeObjectURL(src.src) }
  }
  const t=performance.now();
  recHarness.runShots(files).then(()=>{window.trialSeconds=(performance.now()-t)/1000});
}"""
READ = """()=>{
 const r=recHarness, v=r.review();
 return {rejected:v.bad.length,sets:v.items.map(s=>({
   held:!!s.joinPending, names:s.m.map(m=>m.n),power:s.pw,
   unresolved:s.pendingDetail?.length||0,
   cards:s.m.flatMap((m,i)=>r.rgCards(m,r.ucnt(s)).map(c=>[i,c.k,c.n,c.s]))
 }))};
}"""


def score(data, truth):
    """Credit each label at most once. Explicitly show split/pending reads."""
    expected = Counter(map(tuple, truth['cards']))
    sets = data['sets']
    found = Counter(tuple(c) for s in sets for c in s['cards'])
    names = truth.get('names', [])
    power = truth.get('power')
    return dict(sets=len(sets), held=sum(s['held'] for s in sets), rejected=data['rejected'],
                unresolved=sum(s['unresolved'] for s in sets),
                matched=(found & expected).total(), expected=expected.total(),
                extra=(found - expected).total(),
                names=sum(bool(v) and {s['names'][i] for s in sets if s['names'][i]}=={v}
                          for i,v in enumerate(names)),
                power={str(s['power']) for s in sets if s['power']}=={str(power)} if power else None)


def run(browser, root, images, variant, truth):
    with site(browser, root, mobile=True, warm=False) as p:
        p.set_viewport_size(dict(width=390, height=844))
        p.set_default_timeout(100000)
        p.locator('#hshot').wait_for(state='attached')
        if variant=='original':
            start=p.evaluate('performance.now()')
            p.locator('#hshot').set_input_files(images)
            p.wait_for_function('recHarness.review()?.busy===false')
            elapsed=p.evaluate('performance.now()')-start
        else:
            p.evaluate("""()=>{
              const input=document.createElement('input');
              input.id='fixture';input.type='file';input.multiple=true;input.hidden=true;
              document.body.appendChild(input)
            }""")
            p.locator('#fixture').set_input_files(images)
            p.evaluate(TRANSFORM,VARIANTS[variant])
            p.wait_for_function('Number.isFinite(window.trialSeconds)')
            elapsed=p.evaluate('window.trialSeconds*1000')
        return score(p.evaluate(READ),truth),round(elapsed/1000,3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('manifest',type=Path)
    parser.add_argument('--site',type=Path,default=ROOT)
    parser.add_argument('--baseline',type=Path)
    parser.add_argument('--engine',choices=('chromium','webkit'),default='chromium')
    parser.add_argument('--runs',type=int,default=1)
    parser.add_argument('--variants',nargs='+',choices=VARIANTS,default=list(VARIANTS))
    args=parser.parse_args()
    roots=[('current',args.site.resolve())]
    if args.baseline:
        roots.insert(0,('prior',args.baseline.resolve()))

    def external(path):
        f=path.resolve()
        if any(f.is_relative_to(root) for _,root in roots):
            parser.error('Keep private labels and pictures outside the served directories.')
        if not f.is_file():
            parser.error('Missing local fixture file.')
        return f

    source=external(args.manifest)
    truth=json.loads(source.read_text(encoding='utf-8'))
    groups=[[external(source.parent/f) for f in group] for group in truth['groups']]
    if not groups or not all(groups) or not truth['cards'] or args.runs<1:
        parser.error('At least one non-empty group, card and run are required.')
    times=defaultdict(list)
    with sync_playwright() as pw:
        b=pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        try:
            for i in range(args.runs):
                order=list(enumerate(groups,1))
                for variant in args.variants:
                    for j,images in (order[::-1] if i%2 else order):
                        for version,root in (roots[::-1] if i%2 else roots):
                            result,seconds=run(b,root,images,variant,truth)
                            key=(version,variant,j)
                            times[key].append(seconds)
                            print(*key,i+1,json.dumps(result),seconds,flush=True)
        finally:
            b.close()
    for key,values in times.items():
        print(*key,'median',median(values))


if __name__=='__main__':
    main()
