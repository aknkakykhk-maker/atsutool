"""Measure automatic and deferred power-number readings from synthetic selection crops.

Python Playwright and Chromium are required. No screenshots or remote servers are used.
Run python tests/slot_numbers.py [--root PATH] [--baseline OTHER_CHECKOUT].
A nonempty SHOT.ocrNum return counts as automatic. Suggestions alone count as deferred.
Use --matrix for paired comparisons of each distinct number across all five modes.
Repeat --seed to keep the last set disjoint from earlier sets as well as the default values.
Font rendering differs between systems. Compare both checkouts in a single invocation.
"""
import argparse
from collections import Counter
import json
from math import ceil
from pathlib import Path
import random
import shutil
from statistics import median
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright


ROOT = Path(__file__).resolve().parents[1]
URL = 'http://localhost/index.html'
CONDITIONS = ('clean', 'jpeg', 'dim', 'bright', 'damaged')
# Every column has 2 three-, 7 four-, 9 five- and 2 six-digit examples.
# Different values in each column, common width, font and positioning within a row.
ROWS = [
    "128 433 692 565 159",
    "847 353 813 438 896",
    "1000 6548 2666 5770 7137",
    "1633 2654 3017 8812 1410",
    "2791 4614 7503 6666 3962",
    "6130 1322 9216 2147 9807",
    "9620 7149 9350 3490 7407",
    "4180 4262 4058 4463 8888",
    "5520 9300 9243 8819 8581",
    "18341 17526 34604 57065 97859",
    "26005 76336 96299 22784 11194",
    "34457 53198 97079 28088 23468",
    "85418 85607 10503 89223 59146",
    "28613 19922 47196 49307 71381",
    "42862 76085 40861 17796 99815",
    "83805 57175 65101 51788 80210",
    "76371 49555 87021 18537 99999",
    "80007 33756 42688 42653 54211",
    "160002 214733 979269 172585 406940",
    "574876 749207 766103 191349 654414",
]
ORDER = (9, 2, 11, 5, 0, 14, 18, 7, 10, 3, 17, 12, 1, 15, 19, 6, 8, 13, 4, 16)


def cases():
    rows = [row.split() for row in ROWS]
    assert len({v for row in rows for v in row}) == len(rows) * len(CONDITIONS)
    return [dict(index=i, mode=mode, value=rows[i][j])
            for i in ORDER for j, mode in enumerate(CONDITIONS)]


def seeded_cases(seeds):
    fixed = cases()
    samples = fixed
    used = {row['value'] for row in fixed}
    for seed in seeds:
        rng = random.Random(seed)
        samples = []
        for spec in fixed:
            scale = 10 ** (len(spec['value']) - 1)
            value = str(rng.randrange(scale, scale * 10))
            while value in used:
                value = str(rng.randrange(scale, scale * 10))
            used.add(value)
            samples.append(dict(spec, value=value))
    return samples


# Generate the original white digits on a dark tag, then reproduce readSlot's crop,
# inversion, high-quality interpolation, and 20 px padding on every side.
HARNESS = r"""
window.numberTest = (() => {
  const cv = (w,h) => Object.assign(document.createElement('canvas'),{width:w,height:h});
  const ctx = c => c.getContext('2d',{willReadFrequently:true});
  const fonts = ['Arial','DejaVu Sans','Noto Sans CJK JP','Liberation Sans'];
  async function make({index:i,mode,value}) {
    const width=[70,72,68,74,66][i%5], height=[14,15,14,15,13][i%5];
    const boosted = cv(width*4,height*4), g = ctx(boosted);
    const font = fonts[i%fonts.length];
    const text = [6,13,17].includes(i)? value.slice(0,-3)+','+value.slice(-3) : value;
    g.scale(4,4);
    g.fillStyle='#111'; g.fillRect(0,0,width,height);
    g.font='700 24px "'+font+'", sans-serif';
    g.textAlign='left'; g.textBaseline='alphabetic';
    const metrics=g.measureText(text), h=height*[.65,.69,.71,.66][i%4];
    const advance=width*[.126,.132,.135,.129][i%4];
    const w=advance*(value.length+(text.includes(',') ? .4 : 0));
    const left=(width-w)/2+(i%3-1)*.28, top=(height-h)/2+(i%4-1.5)*.13;
    g.save(); g.translate(left,top);
    g.scale(w/metrics.width,h/(metrics.actualBoundingBoxAscent+metrics.actualBoundingBoxDescent));
    g.fillStyle='#fbfbfb';
    g.fillText(text,0,metrics.actualBoundingBoxAscent);
    g.restore();
    let damage='';
    if(mode==='damaged') {
      damage=['left','right','middle','top','bottom'][i%5];
      g.fillStyle='#111';
      if(damage==='left')g.fillRect(left-1,0,1+advance*.4,height);
      if(damage==='right')g.fillRect(left+w-advance*.42,0,1+advance*.42,height);
      if(damage==='middle')g.fillRect(left+(Math.floor(value.length/2)+.39)*advance,0,advance*.22,height);
      if(damage==='top')g.fillRect(left+advance,0,advance,top+h*.3);
      if(damage==='bottom')g.fillRect(left+advance,top+h*.68,advance,h*.4);
    }
    const tag=cv(width,height), t=ctx(tag);
    t.imageSmoothingQuality='high';
    t.drawImage(boosted,0,0,width,height);
    if(mode==='dim'||mode==='bright'){
      const im=t.getImageData(0,0,width,height);
      const factor=mode==='dim'?[.64,.73,.83][i%3]:[1.15,1.3,1.45][i%3];
      const offset=mode==='bright'?[10,25,40][i%3]:0;
      for(let j=0;j<im.data.length;j+=4){
        const v=im.data[j]*factor+offset;
        im.data[j]=im.data[j+1]=im.data[j+2]=v;
      }
      t.putImageData(im,0,0);
    }
    if(mode==='jpeg'){
      const image=new Image();
      image.src=tag.toDataURL('image/jpeg',[.45,.6,.75,.84][i%4]);
      await image.decode(); t.drawImage(image,0,0);
    }
    const cw=216, ch=Math.round(cw*height*.8/(width-height*.5));
    const crop=cv(cw+40,ch+40), x=ctx(crop);
    x.fillStyle='#000'; x.fillRect(0,0,crop.width,crop.height);
    x.imageSmoothingQuality='high';
    x.drawImage(tag,height*.25,height*.10,width-height*.5,height*.80,20,20,cw,ch);
    const pix=x.getImageData(0,0,crop.width,crop.height), p=pix.data;
    for(let j=0;j<p.length;j+=4){
      const v=255-(.299*p[j]+.587*p[j+1]+.114*p[j+2]);
      p[j]=p[j+1]=p[j+2]=v;
    }
    x.putImageData(pix,0,0);
    return {crop,font,damage,text};
  }
  let calls=[];
  async function start(){
    const worker=await SHOT.warm();
    if(!worker)throw Error('Local OCR worker did not load');
    const recognize=worker.recognize.bind(worker);
    worker.recognize=async(...args)=>{
      const result=await recognize(...args);
      const {text,confidence}=result.data;
      calls.push([text.trim().replace(/\s/g,''),confidence]);
      return result;
    };
  }
  async function read(spec) {
    const {crop,font,damage,text}=await make(spec);
    calls=[];
    const start=performance.now();
    const number=await SHOT.ocrNum(crop);
    const ms=performance.now()-start;
    return {number,ms:Math.round(ms*10)/10,options:crop.options||[],partial:crop.partial||'',calls:calls.length,
            first:calls[0]||[],font,damage,text};
  }
  return {start,read,make};
})();
"""


def run(browser, root, samples):
    source = (root / 'index.html').read_text(encoding='utf-8')
    at = source.rindex('\n}\n</script>')
    source = source[:at] + '\n' + HARNESS + source[at:]

    def serve(route):
        url = urlsplit(route.request.url)
        if url.scheme in ('blob', 'data'):
            return route.continue_()
        if url.hostname != 'localhost':
            return route.abort()
        if url.path == '/index.html':
            return route.fulfill(content_type='text/html', body=source)
        path = (root / url.path.lstrip('/')).resolve()
        if path.is_relative_to(root) and path.is_file():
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
        page.evaluate('numberTest.start()')
        for i, spec in enumerate(samples, 1):
            row = page.evaluate('spec=>numberTest.read(spec)', spec)
            if errors:
                raise RuntimeError(errors[0])
            if not row['number']:
                status = 'held'
            elif row['number'] == spec['value']:
                status = 'correct'
            else:
                status = 'wrong'
            data.append(dict(**spec, **row, status=status))
            if i % (100 if len(samples) > 100 else 20) == 0:
                print(i, 'read', dict(Counter(r['status'] for r in data)), flush=True)
    finally:
        context.close()
    if not any(r['calls'] for r in data):
        raise RuntimeError('No OCR requests observed. Check the worker and input format.')
    return data


def report(data):
    print('mode        correct held wrong   p50ms   p95ms   calls')
    for mode in (*CONDITIONS, 'all'):
        rows = [s for s in data if mode == 'all' or s['mode'] == mode]
        if not rows:
            continue
        counts = Counter(s['status'] for s in rows)
        times = sorted(s['ms'] for s in rows)
        print(f"{mode:10s} {counts['correct']:8} {counts['held']:4} {counts['wrong']:5}"
              f" {median(times):7.1f} {times[ceil(.95*len(times))-1]:7.1f}"
              f" {sum(s['calls'] for s in rows):7d}")
    for s in data:
        if s['status'] == 'wrong':
            print('Wrong', s['mode'], s['damage'], s['text'], '->', s['number'], s['font'],
                  'calls', s['calls'], 'first', s['first'])
    held = [s for s in data if s['status'] == 'held']
    print('Correct option among held:', sum(s['value'] in s['options'] for s in held), '/', len(held))
    parts=[s for s in held if s['partial']]
    bad=[s for s in parts if len(s['partial'])!=len(s['value']) or s['partial'].count('？')!=1
         or any(a not in ('？',b) for a,b in zip(s['partial'],s['value']))]
    print('One digit missing:',len(parts),'wrong visible digits:',len(bad))
    for row in bad:
        print('Incorrect hint:',row['value'],row['partial'])
    print('Held without options', sum(not s['options'] for s in held),
          'wrong options only', sum(bool(s['options']) and s['value'] not in s['options'] for s in held))
    for comma in [False, True]:
        rows = [s for s in data if s['mode'] != 'damaged' and (',' in s['text']) == comma]
        print('Intact,', 'comma' if comma else 'plain', dict(Counter(s['status'] for s in rows)))
    print('OCR calls per input', dict(sorted(Counter(s['calls'] for s in data).items())))
    print('Total OCR seconds', round(sum(s['ms'] for s in data) / 1000, 2),
          'of which held', round(sum(s['ms'] for s in held) / 1000, 2), flush=True)


def compare(baseline, current):
    transitions = Counter()
    new_errors = 0
    for old, new in zip(baseline, current, strict=True):
        assert all(old[k] == new[k] for k in ['value', 'mode', 'font', 'damage', 'text'])
        transitions[(old['status'], new['status'])] += 1
        if old['number'] == new['number']:
            continue
        if new['status'] == 'wrong':
            new_errors += 1
        print('Changed', new['mode'], new['damage'], new['text'],
              old['number'] or 'held', '->', new['number'] or 'held',
              ('options ' + ','.join(new['options'])) if not new['number'] and new['options'] else '')
    print('Transitions', dict(transitions))
    print('New or changed wrong reads', new_errors)
    return new_errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    parser.add_argument('--limit', type=int, default=100, help='Number of unique values, 1 to 100')
    parser.add_argument('--matrix', action='store_true', help='Read every value under all five conditions')
    parser.add_argument('--seed', type=int, action='append', default=[],
                        help='Test new numbers, excluding those from previous --seed options')
    parser.add_argument('--json', type=Path, help='Save per-case numeric observations')
    parser.add_argument('--fail-on-regression', action='store_true', help='Fail on a new or changed wrong value')
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error('--limit must be between 1 and 100')
    if args.fail_on_regression and not args.baseline:
        parser.error('--fail-on-regression requires --baseline')
    if len(args.seed) > 44:  # 900 possible three-digit numbers, 20 per set
        parser.error('Too many seeds for disjoint three-digit values')
    samples = seeded_cases(args.seed)[:args.limit]
    if args.matrix:
        samples = [dict(s, mode=mode) for s in samples for mode in CONDITIONS]
    results = {}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium,
                                     args=['--disable-background-networking',
                                           '--host-resolver-rules=MAP * ~NOTFOUND,EXCLUDE localhost'])
        try:
            print('Chromium', browser.version, flush=True)
            for tag, root in [('baseline', args.baseline), ('current', args.root)]:
                if root:
                    print(tag, flush=True)
                    results[tag] = run(browser, root.resolve(), samples)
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
