"""ホームの5つの入口の絵が、同じ大きさで、切れず、字を押し出さずに出るかを見る。

python tests/home_pictures.py [--engine webkit] [--width 390] [--out 空のフォルダー]
"""
import argparse
import json
import re
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, sample, serve

SIZES = {320: (568, 720), 360: (640, 740), 375: (667,), 390: (664, 844), 430: (932,)}
DOORS = ['[data-tab=plan]', '[data-tribe-open]', '[data-tab=rev]', '[data-tab=ref]', '[data-pairs-open]']
# 絵ごとの、顔と「？」の数。？はこれから探す物
FACES = [(1, 2), (3, 2), (2, 1), (0, 0), (2, 0)]

ICONS = json.loads(re.search(r'^const IC=(\{.*\});$', (ROOT/'index.html').read_text(encoding='utf-8'), re.M)[1])
LOOK = """async ([doors,unknown])=>{
  const bad=[],out=[],root=document.querySelector('#home');
  for(const q of doors){
    const d=root.querySelector('.easyIntent'+q),b=d.getBoundingClientRect(),svg=d.querySelector('.easyIcon svg'),p=svg.getBoundingClientRect(),name=d.querySelector('b').textContent;
    const scale=Math.min(p.width/56,p.height/48),pics=[...svg.querySelectorAll('image')];
    for(const i of pics){const im=new Image();im.src=i.getAttribute('href');await im.decode().catch(()=>bad.push(name+' の顔が読めない'));if(!document.querySelector(i.getAttribute('clip-path').slice(4,-1)))bad.push(name+' の丸が無い')}
    for(const e of svg.querySelectorAll('circle:not(clipPath *),rect,path,text')){
      const r=e.getBoundingClientRect(),w=parseFloat(getComputedStyle(e).strokeWidth)||0,s=getComputedStyle(e).stroke==='none'?0:w*scale/2;
      if(r.left-s<p.left-.6||r.right+s>p.right+.6||r.top-s<p.top-.6||r.bottom+s>p.bottom+.6)bad.push(name+' の絵が端で切れる '+e.outerHTML.slice(0,60))
    }
    if(p.top<b.top||p.bottom>b.bottom)bad.push(name+' の絵が札からはみ出す');
    const words=[...d.querySelectorAll('.hct b,.hct span')].map(e=>{const r=document.createRange();r.selectNodeContents(e);return [e,r.getClientRects(),r.getBoundingClientRect()]}),arrow=d.querySelector('.easyArrow').getBoundingClientRect();
    for(const [e,lines,t] of words){
      if(lines.length>1)bad.push(name+' の字が2行に割れる '+e.textContent);
      if(t.left<p.right+3||t.right>arrow.left)bad.push(name+' の字が絵か矢印に重なる '+e.textContent)
    }
    out.push({name,size:[p.width,p.height].map(v=>Math.round(v*10)/10),left:Math.round(p.left*10)/10,faces:pics.filter(i=>i.getAttribute('href')!==unknown).length,asks:pics.filter(i=>i.getAttribute('href')===unknown).length})
  }
  const ids=[...document.querySelectorAll('#home clipPath')].map(e=>e.id);
  if(new Set(ids).size!==ids.length)bad.push('丸の名前が重なる');
  return {bad,out}
}"""


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    parser.add_argument('--width', type=int, choices=SIZES)
    parser.add_argument('--out')
    args = parser.parse_args()
    out = Path(args.out) if args.out else None
    if out:
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
    server, url = serve(ROOT)
    with sync_playwright() as pw:
        browser = getattr(pw, args.engine).launch()
        for width, heights in SIZES.items():
            if args.width not in (None, width):
                continue
            for height in heights:
                context = browser.new_context(viewport=dict(width=width, height=height), is_mobile=True, has_touch=True, locale='ja-JP', device_scale_factor=3)
                page = context.new_page()
                errors = []
                page.on('pageerror', lambda e: errors.append(str(e)))
                page.goto(url)
                page.evaluate('v=>{localStorage.clear();localStorage.lmf_hiden_v1=JSON.stringify(v)}', sample(3))
                page.goto(url + '?pictures=1')
                page.locator('#home .easyChoices').wait_for()
                page.evaluate('document.fonts.ready')
                seen = page.evaluate(LOOK, [DOORS, ICONS['レア等']])
                assert not seen['bad'], (width, height, seen['bad'])
                assert [(d['faces'], d['asks']) for d in seen['out']] == FACES, seen['out']
                assert len({tuple(d['size']) for d in seen['out']}) == len({d['left'] for d in seen['out']}) == 1, seen['out']
                if out:
                    page.screenshot(path=out/f'home-{args.engine}-{width}x{height}.png')
                # 組み合わせの絵の一番上は、前に選んだ子の顔になる。
                first = '#home .k-plan .easyIcon image >> nth=0'
                assert page.locator(first).get_attribute('href') == ICONS['ウンディーネ']
                page.evaluate("()=>localStorage.setItem('lmf_aisho_v1',JSON.stringify({c:'ハム',p1:'ライガー',lk:{p1:true}}))")
                page.wait_for_function("performance.getEntriesByType('resource').some(r=>r.name.includes('/version.json?check='))")
                page.goto(url + '?pictures=2#home')
                expect(page.locator('#home .k-plan em')).to_be_visible()
                assert page.locator(first).get_attribute('href') == ICONS['ハム']
                assert not page.evaluate(LOOK, [DOORS, ICONS['レア等']])['bad']
                assert not errors, errors
                print(args.engine, width, height, seen['out'][0]['size'], 'ok', flush=True)
                context.close()
        browser.close()
    server.shutdown()


if __name__ == '__main__':
    main()
