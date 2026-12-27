"""Regression check for attaching a selection's number to illustrated guide photos.

Run python tests/power_link.py [--root PATH] [--webkit]. All image inputs are in
guide/v9. These are examples of the workflow and do not measure OCR accuracy.
"""
import argparse
from pathlib import Path
import shutil
import sys

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
# The parent and grandparents have 15, 12 and 12 cards respectively.
CASES = {
    'together': 'nab',
    'selection-first': 'n ab',
    'selection-last': 'ab n',
    'continuation-first': 'b n a',
    'resume-selection': 'n reload ab',
    'resume-list': 'ab reload n',
    'duplicates': 'n nab',
    'manual': 'n edit ab',
    'unlinked': 'nab undo reload b',
}

STATE = """()=>{
 const h=recHarness,v=h.review(),s=v.items[0];
 return {
   sets:v.items.length, bad:v.bad.length,
   cards:s?.m.map(m=>h.rgCards(m,{II:[],III:[]}).length),
   names:s?.m.map(m=>m.n), power:s?.pw||'', guess:!!s?.pwGuess,
   linked:!!s?.slotLink, faces:s?.m.map(m=>!!m.altIc), slots:v.slots.map(a=>a.pw)
 }
}"""


# No saved vectors are available on resuming a draft. Use the actual three thumbnails.
FAMILY = """async()=>{
 const h=recHarness, original=h.review().items[0],slot=window.sampleNumber;
 const item=(indices=[0,1,2])=>({m:indices.map(i=>({ic:original.m[i].ic}))});
 // A second hypothetical slot keeps the parent but exchanges the two ancestors.
 const A=slot,B={...A,pw:'86420',side:2,matchPower:'86420',family:[A.family[0],A.family[2],A.family[1]]};
 const check=async(items,held,expected)=>{
  const paired=await h.pairSelectionPowers(items,[],held,s=>s.pwi);
  return paired.size===expected.filter(Boolean).length&&items.every((it,i)=>
   expected[i]?it.pw===expected[i]&&it.pwGuess&&it.slotLink?.side===(it.pw===A.pw?1:2):!it.pw&&!it.slotLink);
 };
 return {
  distinct:await check([item([0,2,1]),item()],[A,B],[B.pw,A.pw]),
  reversed:await check([item(),item([0,2,1])],[B,A],[A.pw,B.pw]),
  wrongFamily:await check([item()],[B],[]),
  wrongParent:await check([item([1,1,2])],[A],[]),
  ambiguousNumbers:await check([item()],[A,{...A,side:2,pw:B.pw,matchPower:B.pw}],[]),
  ambiguousLists:await check([item(),item()],[A],[]),
  unreadNumber:await check([item()],[A,{...A,side:2,pw:''}],[]),
  cleared:await check([{...item(),pwT:true}],[A],[]),
  detail:await check([{...item(),sourceKind:'detail'}],[A],[]),
  partial:await check([{m:[item().m[0],item().m[1],{}]}],[A],[]),
  joinPending:await check([item(),{...item(),joinPending:true}],[A],[])
 };
}"""

# Transform the number screen independently from the list, then exercise both
# fresh and resumed pairings. Ratios apply to the synthetic guide image only.
VARIANT = """async ([scale,luma,quality])=>{
 const r=recHarness,orig=r.review().items[0],num=new Image();
 num.src='guide/v9/photo-number.webp';await num.decode();
 const canvas=document.createElement('canvas');canvas.width=Math.round(num.width*scale);canvas.height=Math.round(num.height*scale);
 const g=canvas.getContext('2d');g.drawImage(num,0,0,canvas.width,canvas.height);
 const im=g.getImageData(0,0,canvas.width,canvas.height);
 for(let i=0;i<im.data.length;i+=4)for(let k=0;k<3;k++)im.data[i+k]*=luma;
 g.putImageData(im,0,0);
 const pic=new Image();pic.src=canvas.toDataURL('image/jpeg',quality);await pic.decode();
 const slots=r.SHOT.readSlot(pic);
 for(const s of slots)s.pw=await r.SHOT.ocrNum(s.canvas);
 const family={m:orig.m.map(({ic})=>({ic}))},fresh={m:orig.m.map(({ic})=>({ic})),vec:orig.vec};
 const matched=await r.pairSelectionPowers([family],slots,[],()=>'');
 const again=await r.pairSelectionPowers([fresh],slots,[],()=>'');
 r.SHOT.releaseFrame(pic);
 return matched.size===1&&family.pw==='12345'&&again.size===1&&fresh.pw==='12345'
}"""


def select(page, images, group, first):
    if first and page.locator('#beforeSave').count():
        page.locator('#beforeSave').check()
    previous = page.evaluate('recHarness.run()')
    files = [dict(name=f'{j}-{code}.webp', mimeType='image/webp', buffer=images[code])
             for j, code in enumerate(group)]
    page.locator('#hshot' if first else '#hshot2').set_input_files(files)
    page.wait_for_function('last=>recHarness.run()>last && recHarness.idle()', arg=previous)


def check(page, images, case):
    first = True
    for command in CASES[case].split():
        if command == 'reload':
            page.reload()
            # The portrait lookup redraws the file input when a draft first opens.
            page.evaluate('recHarness.ready()')
            assert page.evaluate('recHarness.review()?.back === true')
        elif command == 'edit':
            page.locator('[data-slotpw]').fill('54321')
        elif command == 'undo':
            if not page.locator('[data-reassign]:visible').count():
                page.locator('[data-quick-full=power]:visible').first.tap()
            page.locator('[data-reassign]:visible').first.tap()
        else:
            select(page, images, command, first)
            if case == 'selection-first' and first:
                page.evaluate('()=>{window.sampleNumber=recHarness.review().slots[0]}')
            first = False
    result = page.evaluate(STATE)
    slots = {'manual': ['54321'], 'unlinked': ['12345'], 'duplicates': ['12345', '12345']}.get(case, [])
    linked = not slots
    assert result == {
        'sets': 1, 'bad': 0, 'names': ['さくら', 'こはく', 'すず'],
        'cards': [15, 12, 12], 'power': '12345' if linked else '',
        'linked': linked, 'guess': linked, 'faces': [linked] * 3, 'slots': slots,
    }, (case, result)
    if case == 'selection-first':
        guard = page.evaluate(FAMILY)
        assert all(guard.values()), guard
        print('PASS', len(guard), 'family checks', flush=True)
        variants = [[0.91, 0.93, 0.96], [1, 0.83, 0.92], [0.8, 1, 0.9]]
        for parameters in variants:
            assert page.evaluate(VARIANT, parameters), parameters
        print('PASS', len(variants), 'resized and dimmed selections', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--case', choices=CASES, action='append')
    parser.add_argument('--webkit', action='store_true')
    args = parser.parse_args()
    root = args.root.resolve()
    guide = root / 'guide' / 'v9'
    images = {code: (guide / f'photo-{name}.webp').read_bytes()
              for code, name in [('a', 'a'), ('b', 'b'), ('n', 'number')]}
    sys.path.insert(0, str(root / 'tests'))
    import recognition
    recognition.HARNESS = recognition.HARNESS.replace('SHOT, runShots,', '''SHOT, runShots,
      pairSelectionPowers, run:()=>RUN, idle:()=>!readingShots&&!hWriting,
      ready:async()=>{if(RV)await prepareReview(RV.items,RV.slots)},''')
    with sync_playwright() as driver:
        browser = (driver.webkit.launch() if args.webkit else
                   driver.chromium.launch(executable_path=shutil.which('chromium')))
        try:
            for case in args.case or CASES:
                with recognition.site(browser, root, mobile=True, warm=False) as page:
                    page.set_default_timeout(90000)
                    check(page, images, case)
                print('PASS', case, flush=True)
        finally:
            browser.close()


if __name__ == '__main__':
    main()
