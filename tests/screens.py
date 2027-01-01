"""Faces per row, first-screen contents and the folded settings, using fictional data."""
import argparse
import re
import shutil

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page
from inventory_display import samples

SIZES = {320: (568, 0, 0), 390: (844, 47, 34), 430: (932, 59, 34)}

TILES = '''()=>{
 const R=e=>e.getBoundingClientRect(),bad=[],tiles=[...document.querySelectorAll('#hl .gt')];
 for(const t of tiles){
  const r=R(t),face=R(t.querySelector('.gf')),name=R(t.querySelector(':scope>b')),power=R(t.querySelector('.gv'));
  if(r.left<-1||r.right>innerWidth+1)bad.push([t.dataset.hopen,'off-screen']);
  if(face.bottom>name.top+1||name.bottom>power.top+1)bad.push([t.dataset.hopen,'overlap',face.bottom,name.top,name.bottom,power.top]);
  if(Math.abs(face.width-face.height)>1)bad.push([t.dataset.hopen,'face is not round']);
  for(const e of t.querySelectorAll('b,.gv,.gain,.sortInfo,.hgrBadge')){
   const x=R(e);
   if(x.left<r.left-1||x.right>r.right+1||x.bottom>r.bottom+1||e.scrollWidth>e.clientWidth+1&&getComputedStyle(e).display!=='inline')
    bad.push([t.dataset.hopen,e.className||e.tagName,'clipped',e.textContent])
  }
 }
 const top=R(tiles[0]).top;
 return {bad,columns:tiles.filter(t=>Math.abs(R(t).top-top)<1).length,face:Math.round(R(tiles[0].querySelector('.gf')).width),
  full:tiles.filter(t=>R(t).bottom<=R(document.querySelector('#nav')).top+1).length}
}'''


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    parser.add_argument('--width', type=int, choices=SIZES, default=390)
    parser.add_argument('--out')
    args = parser.parse_args()
    width, (height, top, bottom) = args.width, SIZES[args.width]
    with sync_playwright() as pw:
        browser = (pw.chromium.launch(executable_path=shutil.which('chromium'))
                   if args.engine == 'chromium' else pw.webkit.launch())
        page, errors = local_page(browser, ROOT, width, height, scale=1)
        page.set_default_timeout(12000)
        page.add_init_script("""document.addEventListener('DOMContentLoaded',()=>{const s=document.createElement('style');
          s.textContent=':root{--sat:%dpx!important;--sab:%dpx!important}';document.head.append(s)})""" % (top, bottom))
        loc = page.locator
        tap = lambda css: loc(css).first.tap()
        visits = [0]

        def shot(name):
            if args.out:
                page.screenshot(path=f'{args.out}/{args.engine}-{width}-{name}.png')

        def finish_update_check():
            # WebKit reports aborted in-flight version checks when changing fixtures.
            page.wait_for_function("performance.getEntriesByType('resource').some(r=>r.name.includes('/version.json?check='))")

        def visit(fragment, rows=(), **state):
            visits[0] += 1
            page.goto(URL + '?seed=' + str(visits[0]) + '#home')
            finish_update_check()
            page.evaluate('''([rows,state])=>{for(const k of ['lmf_hiden_v1','lmf_aisho_v1'])localStorage.removeItem(k);
              if(rows.length)localStorage.lmf_hiden_v1=JSON.stringify(rows);localStorage.lmf_aisho_v1=JSON.stringify(state)}''', [list(rows), state])
            page.goto(URL + '?visit=' + str(visits[0]) + '#' + fragment)
            finish_update_check()

        def rect(css):
            return loc(css).first.evaluate('e=>{const r=e.getBoundingClientRect();return [r.top,r.bottom,r.left,r.right]}')

        nav = lambda: rect('#nav')[0]

        # 手持ちの顔。横の数を選ぶとその場で変わり、次に開いた時も、セットが少ない時も同じ大きさ。
        rows = samples(24)
        visit('list', rows)
        saved = page.evaluate('localStorage.lmf_hiden_v1')
        first = 4 if width < 360 else 5
        layout = page.evaluate(TILES)
        assert layout['columns'] == first and not layout['bad'], (width, 'first view', layout)
        assert layout['full'] >= (4 if width == 320 else 10), layout  # 2段・3段になる長い名前を含む
        expect(loc('#faceSize')).to_be_hidden()
        tap('[data-hgv=g]')
        expect(loc('#faceSize')).to_be_visible()
        expect(loc('[data-hgv=g]')).to_have_attribute('aria-expanded', 'true')
        shot('sizes')
        choices = [3, 4, 5] if width < 360 else [3, 4, 5, 6]
        expect(loc('#faceSize button')).to_have_count(len(choices))
        faces = {}
        for count in choices:
            tap(f'#faceSize [data-tiles="{count}"]')
            expect(loc(f'#faceSize [data-tiles="{count}"]')).to_have_attribute('aria-pressed', 'true')
            layout = page.evaluate(TILES)
            assert layout['columns'] == count and not layout['bad'], (width, count, layout)
            faces[count] = layout['face']
            shot(f'tiles{count}')
            box = loc('#faceSize button').first.bounding_box()
            assert box['height'] >= 43.5 and box['width'] >= 43.5, box
        assert list(faces.values()) == sorted(faces.values(), reverse=True) and len(set(faces.values())) == len(faces), faces
        chosen = choices[-1]
        tap(f'#faceSize [data-tiles="{chosen}"]')
        assert page.evaluate('localStorage.lmf_tiles_v1') == str(chosen)
        assert page.evaluate('localStorage.lmf_hiden_v1') == saved
        page.reload()
        finish_update_check()
        page.goto(URL + '?again=1#list')
        finish_update_check()
        assert page.evaluate(TILES)['columns'] == chosen
        for few in (1, 2, 3):
            visit('list', rows[:few])
            layout = page.evaluate(TILES)
            assert layout['face'] == faces[chosen] and not layout['bad'], (few, layout)
        tap('[data-hgv=l]')
        expect(loc('#hl .hrw')).to_have_count(3)
        tap('[data-hgv=g]')
        expect(loc('#faceSize')).to_be_hidden()
        page.evaluate("localStorage.setItem('lmf_tiles_v1','999')")
        page.goto(URL + '?broken=1#list')
        finish_update_check()
        assert loc('#hl').get_attribute('data-tiles') == str(choices[-1])
        page.evaluate("localStorage.removeItem('lmf_tiles_v1')")

        # 印の意味は、名前と並べて出す。
        visit('list', rows)
        assert re.search(r'相性\s*＋[\d.]+', loc('#hl .gt').first.inner_text())
        tap('[data-hgv=l]')
        text = loc('#hl .hrw').nth(1).inner_text()
        assert all(word in text for word in ('共通', 'ノーブル', '相性')), text

        # ホーム。入口が全部、下のタブに隠れずに最初の画面へ入る。
        visit('home', rows)
        shot('home')
        targets = ['#home .hpHero', '#home .hpLearn', '#home .k-plan', '#home .k-tribe', '#home .k-rev', '#home .k-ref', '#home [data-pairs-open]', '#home [data-go=list]']
        if width != 320:
            targets.append('#home .hcs2')
        for css in targets:
            box = rect(css)
            assert box[1] <= nav() + 1 and box[2] >= -1 and box[3] <= width + 1, (width, css, box, nav())
        clipped = page.evaluate('''()=>[...document.querySelectorAll('#home button,#home a')].filter(e=>[...e.querySelectorAll('b,span')].some(
          x=>x.getBoundingClientRect().right>e.getBoundingClientRect().right+1)).map(e=>e.textContent)''')
        assert not clipped, clipped

        # 逆引き。設定は1つのボタンにたたみ、一覧が最初の画面の上のほうから始まる。
        noble = dict(a3=3, a2=2, an0=3, an1=2, an2=4, b3=2, b2=1, bn0=5, bn1=1, bn2=0)
        visit('rev', rows, **noble)
        for step in (1, 2):
            if step == 2:
                tap('#hd [data-step="2"]')
                page.evaluate('scrollTo(0,0)')
            shot(f'reverse{step}')
            expect(loc('#pickSet')).to_be_hidden()
            seen = page.evaluate('''()=>{const nav=document.querySelector('#actb:not([hidden])')?.getBoundingClientRect().top??document.querySelector('#nav').getBoundingClientRect().top;
              const rows=[...document.querySelectorAll('#rail .r')].filter(r=>r.getBoundingClientRect().height),top=document.querySelector('#top').getBoundingClientRect().bottom;
              return {above:Math.round(rows[0].getBoundingClientRect().top-top),rows:rows.filter(r=>r.getBoundingClientRect().bottom<=nav+1).length}}''')
            print(args.engine, width, 'reverse step', step, seen, flush=True)
            assert seen['above'] <= (175 if step == 1 else 145), seen
            assert seen['rows'] >= {320: (2, 4), 390: (4, 8), 430: (5, 9)}[width][step-1], seen
        tap('#ph [data-pickset]')
        expect(loc('#pickSet')).to_be_visible()
        shot('settings')
        tap('#pickSet [data-subkey]')
        tap('#sh_sub [data-subval="ハム"]')
        expect(loc('#pickSet')).to_be_visible()
        expect(loc('#ph [data-pickset] b')).to_have_text('1')
        tap('#ph [data-pickset]')
        expect(loc('#pickSet')).to_be_hidden()
        expect(loc('#ph [data-pickset] b')).to_have_text('1')
        tap('#hd [data-step="1"]')
        tap('#plan [data-act=g1]')
        expect(loc('#ph [data-same]')).to_have_attribute('aria-pressed', 'true')
        tap('#ph [data-same]')
        expect(loc('#ph [data-same]')).to_have_attribute('aria-pressed', 'false')
        assert page.evaluate('document.body.scrollWidth<=innerWidth')
        assert not errors, errors
        browser.close()
    print('PASS', args.engine, width, 'faces', faces)


if __name__ == '__main__':
    main()
