"""Fit whole names on one line across every inventory face size."""
import argparse
import shutil
from pathlib import Path
from playwright.sync_api import expect, sync_playwright
from compatibility import ROOT, URL, local_page
from inventory_display import WIDTHS, samples

NAMES = ['星', 'つばさ', '雪山の風', 'ハムの大冒険', '夜明けの大冒険', '夕暮れの大魔法使', '八文字の名前です', 'ＷＷＷＷＷＷＷＷ',
         '０１２３４５６７', 'か\u3099き\u3099く\u3099け\u3099こ\u3099さしす', '花と月の旅人たち', '長くても残したい昔の名前']
CHECK = """async tiles=>{
 await document.fonts.ready;
 await new Promise(done=>requestAnimationFrame(()=>requestAnimationFrame(done)));
 return tiles.flatMap(t=>{
  const e=t.querySelector(':scope>b'),r=document.createRange(),box=t.getBoundingClientRect();
  r.selectNodeContents(e);
  const rect=r.getBoundingClientRect(),top=t.querySelector('.gf').getBoundingClientRect().bottom,
    bottom=t.querySelector('.gv').getBoundingClientRect().top;
  if((!e.textContent.startsWith('長く')&&rect.height>parseFloat(getComputedStyle(e).lineHeight)+2)||
     rect.left<box.left||rect.right>box.right||rect.top<top||rect.bottom>bottom||rect.width<3)
   return [[e.textContent,rect.width,rect.height,rect.left-box.left,box.right-rect.right]];
  return []
 })
}"""


def check(browser, width, root, out):
    page, errors = local_page(browser, root, width, WIDTHS[width], scale=2)
    try:
        rows = samples(len(NAMES))
        for row, name in zip(rows, NAMES):
            row['n'] = row['m'][0]['n'] = name
            row['grp'] = ''
        page.goto(URL+'#home')
        page.evaluate("r=>{localStorage.lmf_hiden_v1=JSON.stringify(r)}", rows)
        page.goto(URL+'?names#list')
        tiles = page.locator('#hl .gt')
        expect(tiles).to_have_count(len(rows))
        page.locator('[data-hgv=g]').tap()
        for cols in range(3, 6 if width < 360 else 7):
            page.locator(f'#faceSize [data-tiles="{cols}"]').tap()
            expect(page.locator('#hl')).to_have_attribute('data-tiles', str(cols))
            bad = tiles.evaluate_all(CHECK)
            if out and cols in (4, 5, 6):
                page.screenshot(path=out / f'{browser.browser_type.name}-{width}-{cols}.png')
            print(browser.browser_type.name, width, cols, bad, flush=True)
            assert not bad
            assert sorted(page.locator('#hl .gt>b').all_text_contents()) == sorted(NAMES)
        assert page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)') == rows
        assert not errors
    finally:
        page.close()


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--out', type=Path)
    args = cli.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        for browser in (pw.chromium.launch(executable_path=shutil.which('chromium')), pw.webkit.launch()):
            for width in WIDTHS:
                check(browser, width, ROOT, args.out)
            browser.close()
