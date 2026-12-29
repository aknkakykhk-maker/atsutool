"""Old IDB screenshots with a repeated name strip and a repeated scroll row.

Use only the public, fictional trio_album fixture. Exercise the actual viewer,
not a matcher exposed in the application. Run with --webkit for the second engine.
"""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page
from trio_album import SETUP


def open_album_home(page, root):
    # Wait for the intercepted startup request before navigating again.
    # WebKit can reject a localhost route mid-navigation even after pagehide.
    if (root / 'version.json').is_file():
        with page.expect_response('**/version.json?check=*', timeout=10000) as reply:
            page.goto(URL + '#home')
        assert reply.value.ok and reply.value.json()['version']
    else:
        page.goto(URL + '#home')


def fixture(scale, change, bridge=False):
    start, end = SETUP.index(' const im='), SETUP.index(' const db=')
    # Two relatives can have the same name without sharing their rows.
    sample = """
    set.m[1].n = set.m[2].n;
    function header(rows){
      const src=page(rows), c=canvas(710,src.height+60),g=c.getContext('2d');
      g.fillStyle='#fefbda'; g.fillRect(0,0,c.width,c.height);
      g.fillStyle='#543218';g.fillRect(35,8,616,36);
      g.fillStyle='#fff';g.font='bold 22px sans-serif';g.fillText('Test family',78,34);
      g.drawImage(src,0,60);return c
    }
    async function jpeg(src,top,bottom,ratio){
      const pic=new Image();pic.src=src.toDataURL('image/jpeg',.91);await pic.decode();
      const trim=ratio===.84?1:0,w=Math.round(710*ratio),h=Math.round((bottom-top)*ratio);
      const dst=canvas(w-2*trim,h);
      dst.getContext('2d').drawImage(pic,0,top,710,bottom-top,-trim,0,w,h);
      return dst.toDataURL('image/jpeg',ratio===.84?.84:.85)
    }
    const full=header(a), last=a.slice(2).map(r=>r.map(c=>[...c]));
    if(CHANGE)last[0][1]=['ちから','能力'];
    const next=page(last), body=await jpeg(full,0,60+3*83+6,1);
    // Three blocks: start / end / middle, with one shared row on either side.
    const end=page([a[3],d[1],[a[2][1],a[3][2],a[0][0]]]);
    const middle=await jpeg(next,0,next.height,SCALE);
    const parts=BRIDGE?[body,await jpeg(end,0,end.height,1),middle]:
       [await jpeg(full,0,53,1),body,middle];
    if(BRIDGE&&SCALE<1)parts.reverse();
    const im=[
     [jpg(a,.91)],
     parts,
     [jpg(d,.89)]];
    """
    return SETUP[:start]+sample.replace('SCALE',str(scale)).replace('CHANGE',str(change).lower()).replace('BRIDGE',str(bridge).lower())+SETUP[end:]


def run(browser, root, scale, change, bridge=False):
    p, errors = local_page(browser, root, 390, 844)
    try:
        open_album_home(p, root)
        old = p.evaluate(fixture(scale, change, bridge))
        p.goto(URL+'?overlap=1#list')
        p.locator('[data-hopen="sample-three"]').first.click()
        p.locator('#hsd .trioOpen').click()
        rows = p.locator('#trio .trioPart')
        expect(rows).to_have_count(3)
        groups = rows.evaluate_all('s=>s.map(e=>e.querySelectorAll(".albumImage").length)')
        originals = rows.evaluate_all('s=>s.map(e=>e.querySelectorAll(".albumImage img").length)')
        assert groups == [1, 2 if change else 1, 1], (scale, change, groups)
        assert originals == [1, 3, 1], originals
        assert p.evaluate('localStorage.lmf_hiden_v1') == old
        assert p.locator('#trioView').evaluate('e=>e.scrollWidth<=e.clientWidth+1&&e.scrollHeight<=e.clientHeight+1')
        assert not errors, errors
        print('PASS bridge' if bridge else 'PASS overlap',scale,'different title' if change else 'repeated row',groups,flush=True)
    finally:
        p.close()


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('root', type=Path, nargs='?', default=ROOT)
    ap.add_argument('--webkit', action='store_true')
    args = ap.parse_args()
    with sync_playwright() as pw:
        b = pw.webkit.launch() if args.webkit else pw.chromium.launch(executable_path=shutil.which('chromium'))
        for ratio in (1, .98, .84):
            for different in (False, True):
                run(b,args.root,ratio,different)
        for ratio in (1, .98):
            for different in (False, True):
                run(b,args.root,ratio,different,bridge=True)
        b.close()
