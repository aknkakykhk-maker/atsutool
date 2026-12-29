"""Multiple source photos, short mobile comparison and label wrapping on public guide data."""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from compare_photos import EXTRA
from mobile import ROOT, WIDTHS, serve
from saved_append import READ


BOUNDS = """host=>{
 const saved=host.id==='scBody', rect=e=>e.getBoundingClientRect();
 const last=saved?rect(host).bottom:rect(document.querySelector('#hrev .rvf')).top;
 const boxes=[...host.querySelectorAll(saved?'.scPhoto,.scResults':'[data-dpics],.rgResults')];
 return boxes.map(box=>{
  const pane=rect(box),child=rect(box.querySelector('.fitContent'));
  return Math.max(pane.top-child.top,child.bottom-pane.bottom,child.right-pane.right,
                  pane.left-child.left,pane.bottom-last,pane.bottom-innerHeight,-pane.top)
 })
}"""

# Render samples through the application's comparison renderer, with no storage writes.
LABELS = """host=>{
 const grid=host.querySelector('.rgCardGrid');
 const pairs=[['トーブルの護り手','モングラ'],['ワールド','モンスターズ杯'],
              ['四大大会','完全制覇'],['桔梗賞','制覇'],['モンスター','ダービー']];
 const old=grid.innerHTML;
 try{
  grid.innerHTML=pairs.map(([a,b],i)=>rgRenderCard({n:a+b,k:i?'大会':'陣営',key:a+b,s:3,shared:i?3:0},0,i)).join('');
  fitComparison(host);
  return [...grid.querySelectorAll('.rgHCard')].map((card,i)=>{
   const name=card.querySelector('.rgCardName'),texts=[...name.children],rect=e=>e.getBoundingClientRect();
   const stars=rect(card.querySelector('.rgStars')),box=rect(card);
   return texts.length===2&&name.textContent===pairs[i].join('')&&card.dataset.rgkey===name.textContent&&
    texts.every((t,j)=>t.textContent===pairs[i][j]&&t.scrollWidth<=t.clientWidth+1)&&
    rect(texts[0]).bottom<=rect(texts[1]).top+1&&rect(texts[1]).bottom<=stars.top+1&&
    rect(name).left>=box.left&&rect(name).right<=box.right
  })
 }finally{grid.innerHTML=old;fitComparison(host)}
}"""


def check(p, url, sizes, out):
    errors = []
    p.on('pageerror', lambda err: errors.append(str(err)))
    p.set_default_timeout(30000)
    loc = p.locator
    p.goto(url+'#home')
    with p.expect_file_chooser() as fc:
        loc('#home [data-photo-start]').first.tap()
    fc.value.set_files([ROOT/'guide/v9'/f'photo-{n}.webp' for n in ('number', 'a', 'b')])
    loc('[data-intake]').wait_for(timeout=120000)
    p.wait_for_function('!!localStorage.lmf_hiden_draft')
    originals = p.evaluate(EXTRA)
    p.reload()
    loc('[data-qcards="1"]').tap()

    def verify(selector):
        host = loc(selector)
        expect(host.locator('.rgHCard')).to_have_count(12)
        expect(host.locator('.albumPager')).to_be_visible(timeout=15000)
        expect(host.locator('.fitContent')).to_have_count(2)
        shown = host.locator('.albumImage:visible img')
        sources = shown.evaluate_all('els=>els.map(e=>e.src)')
        assert originals[1] in sources and originals[-1] not in sources, 'expected the 12-card source ahead of 15'
        for w,h in sizes:
            p.set_viewport_size({'width':w,'height':h})
            # Wait for layout after the viewport event, also on mobile WebKit.
            p.evaluate('new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(()=>done())))')
            p.wait_for_timeout(300)
            tag = f'{p.context.browser.browser_type.name}-{w}x{h}-{selector[1:]}'
            if out:
                p.screenshot(path=out/(tag+'.png'))
            limits = host.evaluate(BOUNDS)
            assert len(limits)==2 and max(limits)<=1, (tag,limits)
            assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
            labels = host.evaluate(LABELS)
            assert labels == [True]*5, (tag,labels)
            print(tag, 'fit and titles OK')
        arrow = host.locator('.albumPager button').last
        arrow.tap()
        p.wait_for_timeout(300)
        assert originals[-1] in shown.evaluate_all('els=>els.map(e=>e.src)')
        assert max(host.evaluate(BOUNDS))<=1
        arrow.tap()

    verify('.rgCompare')
    loc('[data-quick-save]').first.tap()
    loc('#recentRead').wait_for()
    saved = p.evaluate('localStorage.lmf_hiden_v1')
    p.reload()
    p.goto(url+'#list')
    loc('#hl [data-hopen]').first.tap()
    loc('#hsd [data-scompare="1"]').tap()
    verify('#scBody')
    assert p.evaluate('localStorage.lmf_hiden_v1') == saved
    assert p.evaluate(READ)['images'][1] == originals
    assert not errors, errors


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--out',type=Path)
    parser.add_argument('--width',type=int,choices=WIDTHS)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    sizes = list(WIDTHS.items())+[(390,744)]
    if args.width:
        sizes = [s for s in sizes if s[0]==args.width]
    server, url = (None,args.url) if args.url else serve(ROOT)
    try:
        with sync_playwright() as pw:
            for engine in ('chromium','webkit'):
                b = pw[engine].launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
                try:
                    check(b.new_page(viewport={'width':390,'height':744}, is_mobile=True, has_touch=True,
                                     reduced_motion='reduce',locale='ja-JP'),url,sizes,args.out)
                finally:
                    b.close()
    finally:
        if server:
            server.shutdown()
            server.server_close()
