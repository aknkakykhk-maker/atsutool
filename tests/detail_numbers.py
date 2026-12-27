"""Offline Chromium test of synthetic parent power values on the public detail guide.

Run python tests/detail_numbers.py [--root PATH] [--baseline OTHER_CHECKOUT].
The guide's example number is overwritten before reading. No player images or saves.
A nonempty root.pw counts as automatic. Options alone are deferred. A layout rejection
is reported separately. Timings cover the detail header and power with an initialized
worker, excluding synthetic input generation and full-path cross-checks.
Compare checkouts in one invocation since font rendering varies by platform.
"""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
import random
import re
import shutil
from statistics import median
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
URL = 'http://localhost/index.html'
GUIDE = '/guide/guide-game-detail-first.png'
CONDITIONS = ('clean', 'small', 'dim', 'bright', 'shift', 'jpeg', 'damaged')
COUNT = 15 * len(CONDITIONS)


def cases(seed):
    rng = random.Random(seed)
    used = {12345}  # The guide's placeholder must never be scored.
    rows = []
    for i in range(15):
        lo, hi = (1000, 9999) if i in (3, 10) else (100000, 199999) if i == 12 else (10000, 79999)
        for mode in CONDITIONS:
            number = rng.randint(lo, hi)
            while number in used:
                number = rng.randint(lo, hi)
            used.add(number)
            rows.append(dict(index=i, mode=mode, value=str(number)))
    return rows


HARNESS = r"""
window.detailTest = (() => {
  const canvas=(w,h)=>Object.assign(document.createElement('canvas'),{width:w,height:h});
  const ctx=c=>c.getContext('2d',{willReadFrequently:true});
  const guide=new Image();
  let calls=[],failures=0,background;
  async function start(){
    guide.src='/guide/guide-game-detail-first.png';
    await guide.decode();
    if(guide.naturalWidth!==710||guide.naturalHeight!==1128)throw Error('Unexpected guide size');
    const sample=canvas(1,1), s=ctx(sample);
    s.drawImage(guide,106,410,1,1,0,0,1,1);
    background='rgb('+s.getImageData(0,0,1,1).data.slice(0,3).join(',')+')';
    const [worker,ready]=await Promise.all([SHOT.warm(),loadTemplates()]);
    if(!worker||!ready)throw Error('Local OCR or templates did not load');
    const recognize=worker.recognize.bind(worker);
    worker.recognize=async(...args)=>{
      try{
        const result=await recognize(...args);
        const {text,confidence}=result.data;
        calls.push([text.replace(/\s/g,''),confidence]);
        return result;
      }catch(e){failures++;throw e}
    };
  }
  async function make({index:i,mode,value}){
    const font=['Noto Sans CJK JP','Noto Sans','Liberation Sans','DejaVu Sans'][i%4];
    const text=value.slice(0,-3)+','+value.slice(-3);
    // Replace the full dark interior, preserving the guide's border and badge.
    // The original label has roughly 17 px digit advances and 22 px digit height.
    const panel=canvas(140*4,39*4), p=ctx(panel);
    p.scale(4,4);
    p.fillStyle=background;p.fillRect(0,0,140,39);
    p.font='700 32px "'+font+'",sans-serif';
    p.textBaseline='alphabetic';
    const metrics=p.measureText('0123456789');
    const advance=[17.1,17.5,16.8,17.2,17.4][i%5];
    const height=[22,22.4,21.4,22.2,21.7][i%5];
    const sx=10*advance/metrics.width;
    const sy=height/(metrics.actualBoundingBoxAscent+metrics.actualBoundingBoxDescent);
    const w=p.measureText(text).width*sx;
    const dx=mode==='shift'?[-5,4,6,-3,2][i%5]:0;
    const dy=mode==='shift'?[-4,2,-2,1,-3][i%5]:0;
    const left=(140-w)/2+dx, top=10+dy;
    p.save();p.translate(left,top);p.scale(sx,sy);
    p.fillStyle='white';p.fillText(text,0,metrics.actualBoundingBoxAscent);p.restore();
    let damage='';
    if(mode==='damaged'){
      damage=['left','right','split','top','bottom'][i%5];
      p.fillStyle=background;
      const x=left+w-2*advance;
      if(damage==='left')p.fillRect(left-1,0,1+advance*.42,39);
      if(damage==='right')p.fillRect(left+w-advance*.4,0,1+advance*.4,39);
      if(damage==='split')p.fillRect(x+advance*.43,0,advance*.21,39);
      if(damage==='top')p.fillRect(x,0,advance,top+height*.32);
      if(damage==='bottom')p.fillRect(x,top+height*.68,advance,15);
    }
    const original=canvas(710,1128), g=ctx(original);
    g.drawImage(guide,0,0);g.imageSmoothingQuality='high';
    g.drawImage(panel,100,393,140,39);
    // Transform the entire page to exercise the normal anchor and exposure checks.
    const scale=mode==='small'?[.8,.7,.6,.55,.9][i%5]:1;
    const light=mode==='dim'?[.62,.74,.85][i%3]:mode==='bright'?[1.1,1.16,1.23][i%3]:1;
    const quality=mode==='jpeg'?[.45,.6,.76,.84,.9][i%5]:null;
    const frame=canvas(Math.round(710*scale),Math.round(1128*scale)), f=ctx(frame);
    f.imageSmoothingQuality='high';
    f.filter='brightness('+light+')';f.drawImage(original,0,0,frame.width,frame.height);
    f.filter='none';
    if(quality){
      const image=new Image();
      image.src=frame.toDataURL('image/jpeg',quality);
      await image.decode();f.drawImage(image,0,0);
    }
    return {frame,font,text,damage,scale,light,quality,dx,dy};
  }
  async function parse(img){
    calls=[];
    const t=performance.now();
    try{
      const detail=await SHOT.readDetail(img);
      if(failures)throw Error('A recognition request failed');
      const root=detail?.root;
      return {kind:detail?.kind||'unrecognized',number:root?.pw||'',
              uncertain:!!root?.uncertainPower,options:root?.powerOptions||[],part:root?.powerPart||'',
              ms:Math.round((performance.now()-t)*10)/10,trace:calls};
    }finally{SHOT.releaseFrame(img)}
  }
  async function read(spec){
    const {frame,...info}=await make(spec);
    frame.__powerOnly=true;
    const quick=await parse(frame);
    let full=null;
    if(spec.check){
      // A fresh image, with no probe flag or frame cache, takes the ordinary path.
      const image=new Image();
      image.src=frame.toDataURL('image/png');
      await image.decode();
      const {trace,...result}=await parse(image);
      full=result;
    }
    frame.width=0;
    return {...info,...quick,full};
  }
  return {start,read,make};
})();
"""


def instrument(source):
    # Use the application's actual arguments and nested function, including geometry,
    # exposure, and worker setup. Skip names, ancestors and cards only on tagged input.
    start = source.index('async function readDetail(')
    at = source.index('const root={statusKey:', start)
    # Copy the complete spread expression, including the off-screen guard on
    # cropped headers. Earlier versions called power directly without a guard.
    calls = re.findall(r'\.\.\.(\([^()\n]*\?\s*await power\([^()\n]+\)\s*:\s*\{\}\)|await power\([^()\n]+\))',
                       source[at:at + 700])
    if len(calls) != 1:
        raise ValueError('Expected one parent power expression in readDetail')
    probe = "if(img.__powerOnly)return {kind:'detail',root:" + calls[0] + "};\n "
    source = source[:at] + probe + source[at:]
    at = source.rindex('\n}\n</script>')
    return source[:at] + '\n' + HARNESS + source[at:]


def run(browser, root, samples, guide):
    source = instrument((root / 'index.html').read_text(encoding='utf-8'))

    def serve(route):
        url = urlsplit(route.request.url)
        if url.scheme in ('blob', 'data'):
            return route.continue_()
        if url.netloc != 'localhost':
            return route.abort()
        if url.path == '/index.html':
            return route.fulfill(content_type='text/html', body=source)
        if url.path == GUIDE:
            return route.fulfill(path=guide)
        path = (root / url.path.lstrip('/')).resolve()
        if path.is_relative_to(root / 'ocr') and path.is_file():
            return route.fulfill(path=path)
        return route.abort()

    context = browser.new_context(locale='ja-JP', service_workers='block')
    context.route('**/*', serve)
    page = context.new_page()
    errors = []
    page.on('pageerror', lambda err: errors.append(str(err)))
    data = []
    try:
        page.goto(URL + '#reg')
        page.evaluate('detailTest.start()')
        for i, spec in enumerate(samples, 1):
            row = page.evaluate('spec=>detailTest.read(spec)', spec)
            if errors:
                raise RuntimeError(errors[0])
            if row['full'] and any(row[k] != row['full'][k] for k in ('kind', 'number', 'options', 'part', 'uncertain')):
                raise AssertionError(f'Power-only and full detail disagree: {spec} {row}')
            if row['kind'] != 'detail':
                status = 'rejected'
            elif not row['number']:
                status = 'held'
            else:
                status = 'correct' if row['number'] == spec['value'] else 'wrong'
            data.append(dict(**spec, **row, status=status))
            if i % (100 if len(samples) > COUNT else 21) == 0:
                print(i, 'read', dict(Counter(r['status'] for r in data)), flush=True)
    finally:
        context.close()
    if not any(r['trace'] for r in data):
        raise RuntimeError('No parent power OCR requests observed')
    return data


def report(data):
    print('mode       correct held wrong rejected  p50ms  p95ms calls')
    for mode in (*CONDITIONS, 'all'):
        rows = [s for s in data if mode == 'all' or s['mode'] == mode]
        if not rows:
            continue
        counts = Counter(s['status'] for s in rows)
        times = sorted(s['ms'] for s in rows)
        print(f"{mode:10s} {counts['correct']:7} {counts['held']:4} {counts['wrong']:5}"
              f" {counts['rejected']:8} {median(times):6.1f} {times[ceil(.95*len(times))-1]:6.1f}"
              f" {sum(len(s['trace']) for s in rows):5}")
    for s in data:
        if s['status'] in ('wrong', 'rejected'):
            print(s['status'], s['mode'], s['damage'], s['text'], '->', s['number'] or s['kind'],
                  s['font'], s['trace'])
    held = [s for s in data if s['status'] == 'held']
    print('Correct option among held', sum(s['value'] in s['options'] for s in held), '/', len(held))
    print('Held without options', sum(not s['options'] for s in held),
          'wrong options only', sum(bool(s['options']) and s['value'] not in s['options'] for s in held))
    print('Full detail matched', sum(s['check'] for s in data))
    partial = [s for s in held if s['part']]
    errors = [s for s in partial if s['part'].count('？') != 1 or
              not re.fullmatch(s['part'].replace('？', r'\d'), s['value'])]
    print('One-digit hints', len(partial), 'wrong visible digits', len(errors))
    for s in errors:
        print('Hint mismatch', s['value'], s['part'], s['mode'])
    print('Warm header + power seconds', round(sum(s['ms'] for s in data) / 1000, 2), flush=True)


def compare(baseline, current):
    transitions = Counter()
    new_errors = 0
    for old, new in zip(baseline, current, strict=True):
        assert all(old[k] == new[k] for k in ['value', 'mode', 'font', 'damage', 'text'])
        transitions[(old['status'], new['status'])] += 1
        if old['number'] == new['number'] and old['kind'] == new['kind']:
            continue
        if new['status'] in ('wrong', 'rejected'):
            new_errors += 1
        print('Changed', new['mode'], new['damage'], new['text'],
              old['number'] or old['status'], '->', new['number'] or new['status'])
    print('Transitions', dict(transitions))
    print('New or changed mistakes or rejections', new_errors)
    return new_errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--limit', type=int, default=COUNT, help=f'Number of unique values, 1 to {COUNT}')
    parser.add_argument('--seed', type=int, default=20261227)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--matrix', action='store_true', help='Read each value under all seven conditions')
    modes.add_argument('--mode', choices=CONDITIONS, help='Apply one condition to every value')
    parser.add_argument('--full', action='store_true', help='Cross-check every value instead of one per mode')
    parser.add_argument('--json', type=Path, help='Save per-case numeric observations')
    parser.add_argument('--fail-on-regression', action='store_true', help='Fail on new wrong values or rejections')
    args = parser.parse_args()
    if not 1 <= args.limit <= COUNT:
        parser.error(f'--limit must be between 1 and {COUNT}')
    if args.fail_on_regression and not args.baseline:
        parser.error('--fail-on-regression requires --baseline')
    samples = cases(args.seed)[:args.limit]
    if args.matrix:
        samples = [dict(s, mode=mode) for s in samples for mode in CONDITIONS]
    if args.mode:
        samples = [dict(s, mode=args.mode) for s in samples]
    seen = set()
    for spec in samples:
        spec['check'] = args.full or spec['mode'] not in seen
        seen.add(spec['mode'])
    results = {}
    guide = args.root.resolve() / GUIDE.lstrip('/')
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium,
                                     args=['--disable-background-networking',
                                           '--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE localhost'])
        try:
            print('Chromium', browser.version, 'seed', args.seed, flush=True)
            for tag, root in [('baseline', args.baseline), ('current', args.root)]:
                if root:
                    print(tag, flush=True)
                    results[tag] = run(browser, root.resolve(), samples, guide)
                    report(results[tag])
        finally:
            browser.close()
    regressions = compare(results['baseline'], results['current']) if args.baseline else 0
    if args.json:
        args.json.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
    if args.fail_on_regression and regressions:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
