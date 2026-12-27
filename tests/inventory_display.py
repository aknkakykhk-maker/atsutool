"""Offline inventory layout, power labels and mobile controls, using fictional data."""
import argparse
import re
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page

WIDTHS = {320: 568, 390: 844, 430: 932}
ITEM = '#hl [data-hopen]'
GROUP = '春の大会の練習用'


def samples(count):
    rows = []
    for i in range(count):
        name = ('風の音', '星の王子さま', 'すごくながい名前の親モンスター', '日の光', '花の種', '夜空の星')[i % 6] + str(i+1)
        species = ('ライガー', 'ハム', 'モッチー', 'ドラゴン', 'スエゾー', 'ピクシー')[i % 6]
        power = str((98765, 876543, 7654321, 45678, 8888888, 633999)[i % 6] - i)
        if count == 2 and i == 1:
            power = '8888888'
        if i == 7:
            power = ''
        members = [dict(n=n, nb=6 if i % 2 else 0, t=['ウィナーズ杯'] if i % 2 else [])
                   for n in (name, '朝露'+str(i), '優しき風の精'+str(i))]
        rows.append(dict(id='ex'+str(i), n=name, pw=power, sp=[species, 'ピクシー', 'ゲル'],
                         grp=GROUP if i % 4 == 1 else '', m=members))
    return rows


# A span's textContent can still be correct when CSS has truncated the visible value.
# Measure only the digits, not a separate label or a visible "総合力" on another line.
GEOMETRY = """(items,power)=>{
 const rect=e=>e.getBoundingClientRect(),errors=[],top=rect(document.querySelector('#top')).bottom;
 const nav=rect(document.querySelector('#nav')).top;
 const full=items.filter(e=>rect(e).top>=top-1 && rect(e).bottom<=nav+1);
 const columns=items.filter(e=>Math.abs(rect(e).top-rect(items[0]).top)<1).length;
 for(const item of items){
   const id=item.dataset.hopen,pw=power[id],r=rect(item),span=item.querySelector('.gv,.hpw,.setMeta');
   if(!span||!rect(span).height||r.left < -1||r.right>innerWidth+1||r.width<44||r.height<44){
     errors.push([id,'missing or off-screen',rect(item).toJSON()]);continue
   }
   if(!pw){
     if(!/なし|未入力|未設定/.test(span.textContent))errors.push([id,'missing indicator',span.textContent]);
     continue
   }
   const w=document.createTreeWalker(span,NodeFilter.SHOW_TEXT);
   let t;
   while((t=w.nextNode())&&!t.data.includes(pw)){}
   if(!t){errors.push([id,pw,span.textContent]);continue}
   const range=document.createRange(),i=t.data.indexOf(pw);
   range.setStart(t,i);range.setEnd(t,i+pw.length);
   const digits=rect(range),box=rect(span);
   if(!digits.width||range.getClientRects().length!==1||digits.left<box.left-1||digits.right>box.right+1||
      digits.left<r.left-1||digits.right>r.right+1||digits.bottom>r.bottom+1||
      span.scrollWidth>span.clientWidth+1||span.scrollHeight>span.clientHeight+1)
     errors.push([id,pw,'clipped or wrapped',digits.width,span.scrollWidth,span.clientWidth]);
 }
 if(document.documentElement.scrollWidth>innerWidth+1)errors.push('horizontal scroll');
 return {errors,columns,full:full.length,room:Math.round(nav-rect(items[0]).top)}
}"""


def exercise(browser, root, width, out):
    page, errors = local_page(browser, root, width, WIDTHS[width], scale=2)
    if browser.browser_type.name == 'webkit':
        # On a shared CPU, WebKit can wait over 4 s for the next stable frame
        # before delivering a tap. Keep Playwright's hit tests and all result assertions.
        page.set_default_timeout(15000)
    loc = page.locator
    items = loc(ITEM)

    def shot(name):
        if out:
            page.screenshot(path=out/f'{width}-{name}.png', animations='disabled')

    def start(count):
        rows = samples(count)
        page.evaluate('''r=>{localStorage.clear();localStorage.lmf_hiden_v1=JSON.stringify(r)}''', rows)
        page.goto(URL + '?display=' + str(count) + '#list')
        expect(items).to_have_count(min(count, 24))
        page.evaluate('document.fonts.ready')
        return rows

    def check(rows, label, first=False):
        layout = items.evaluate_all(GEOMETRY, {r['id']: r['pw'] for r in rows})
        assert not layout['errors'], (width, label, layout['errors'][:4])
        if first:
            minimum = min(len(rows), layout['columns'] * (1 if width == 320 else 2))
            assert layout['full'] >= minimum, (width, label, layout)
            print(width, label, layout['room'], 'px for list,', layout['full'], 'fully visible', flush=True)
        assert not errors, errors

    def switch(view):
        loc(f'[data-hgv={view}]').tap()
        expect(loc(f'[data-hgv={view}]')).to_have_attribute('aria-pressed', 'true')
        expect(loc('#hvwg [aria-pressed=true]')).to_have_count(1)

    def clear(count=15):
        loc('#hcnt [data-hfc]').tap()
        expect(loc('#hq')).to_have_value('')
        expect(loc('#hcnt')).to_be_hidden()
        expect(items).to_have_count(count)

    try:
        page.goto(URL + '#home')
        for count in [2, 15, 63]:
            rows = start(count)
            shot(str(count))
            check(rows, count, first=True)
            expect(loc('#hl .gt')).to_have_count(min(count, 24))
            expect(items.first).to_have_accessible_name(re.compile(rows[0]['n']))
            expect(items.first).to_have_accessible_name(re.compile(r'総合力\s*' + rows[0]['pw']))
            # A wider digit advance can reveal clipping even when desktop fonts fit.
            spacing = '#hl :is(.gv,.hpw,.setMeta){letter-spacing:.12em!important}'
            styles = page.add_style_tag(content=spacing)
            check(rows, 'wide faces')
            if count == 15:
                shot('wide')
            styles.evaluate('s=>s.remove()')
            if count > 24:
                loc('[data-uxmore]').tap()
                expect(items).to_have_count(48)
                loc('[data-uxmore]').tap()
                expect(items).to_have_count(63)
                expect(loc('[data-uxmore]')).to_have_count(0)
                check(rows, 'all pages')
                page.evaluate('scrollTo(0,0)')
            switch('l')
            expect(loc('#hl .hpw')).to_have_count(min(count, 24))
            check(rows, 'rows')
            if count == 15:
                shot('rows')
                styles = page.add_style_tag(content=spacing)
                check(rows, 'wide rows')
                styles.evaluate('s=>s.remove()')
            switch('g')
            check(rows, 'faces')

        rows = start(15)
        for control in ['#hq', '#hfb', '#ivToggle', '#groupToggle', '#hsob', '[data-hgv=g]', '[data-hgv=l]']:
            el = loc(control)
            expect(el).to_have_accessible_name(re.compile(r'\S'))
            assert el.evaluate('''e=>{
              const r=e.getBoundingClientRect();
              return r.width>=44&&r.height>=44&&r.left>=-1&&r.right<=innerWidth+1&&
               document.elementFromPoint(r.x+r.width/2,r.y+r.height/2)?.closest('button,input')===e
            }'''), (control, width, el.bounding_box())
        loc('#hq').fill('風の音')
        expect(items).to_have_count(3)
        check(rows, 'name matches')
        loc('#hq').fill('該当する名前なし')
        expect(items).to_have_count(0)
        loc('#hl [data-hfc]').tap()
        expect(items).to_have_count(15)
        loc('#hfb').tap()
        expect(loc('#sh_hflt')).to_be_visible()
        loc('#sh_hflt #huxquick [data-uxfilter=noble]').tap()
        loc('#hfg').tap()
        expect(items).to_have_count(7)
        check(rows, 'filtered')
        expect(loc('#hcnt')).to_have_attribute('aria-live', 'polite')
        expect(loc('#hcnt')).to_contain_text('7件')
        clear()
        loc('#groupToggle').tap()
        loc('[data-hgr-filter]').select_option('g:' + GROUP)
        expect(items).to_have_count(4)
        clear()
        loc('#hsob').tap()
        loc('[data-hso=sp]').tap()
        check(rows, 'species sort')
        expect(loc('#hl .gt .sortInfo').first).to_have_text(re.compile(r'\S'))
        loc('#hsob').tap()
        loc('[data-hso=nb]').tap()
        check(rows, 'noble sort')
        expect(loc('#hl .gt .gv').first).to_have_text(rows[1]['pw'])
        loc('#hsob').tap()
        loc('[data-hso=pw]').tap()
        check(rows, 'power sort')
        expect(loc('#hl .gt .gv').first).to_have_text(str(max(int(r['pw'] or 0) for r in rows)))
        loc('#ivToggle').press('Enter')
        expect(loc('#ivToggle')).to_have_attribute('aria-expanded', 'true')
        expect(loc('#groupToggle')).to_have_attribute('aria-expanded', 'false')
        expect(loc('[data-inv-side=a]')).to_be_visible()
        expect(loc('[data-inv-side=b]')).to_be_visible()
        assert page.evaluate('JSON.parse(localStorage.lmf_hiden_v1)') == rows
        assert not errors, errors
        print('PASS', width, '5–7 digits, wide text, 2/15/63 sets, views, filters, sorting and controls', flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    parser.add_argument('--width', type=int, choices=WIDTHS)
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine == 'webkit'
                   else pw.chromium.launch(executable_path=shutil.which('chromium')))
        for width in [args.width] if args.width else WIDTHS:
            exercise(browser, args.root.resolve(), width, args.out)
        browser.close()
