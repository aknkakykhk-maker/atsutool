"""Exercise the face picker on the reference tab without altering a saved plan."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page, source_data
from lineage_rank import CHILD, pick_face


def exercise(browser, root, width, height, out):
    names = source_data((root / 'index.html').read_text())[0]
    page, errors = local_page(browser, root, width, height, scale=2)
    loc = page.locator
    page.goto(URL + '#home')
    own = ['ピクシー', 'ドラゴン', 'ケンタウロス', 'ザン']
    prefs = dict(v3=1, gsame1=1, c='ドラゴン', own=own, ownScope='gp', ownOn=True, ex=['ピクシー'], exs='gp')
    page.evaluate('s=>localStorage.lmf_aisho_v1=JSON.stringify(s)', prefs)
    page.goto(URL + '?faces=1#ref')
    dialog = loc('#speciesDialog')

    def save(tag):
        if out:
            page.screenshot(path=out / f'{width}-{tag}.png', animations='disabled')

    def state():
        return page.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')

    def open_grid(selector, choices):
        button = loc(selector)
        expect(button).to_have_attribute('aria-haspopup', 'dialog')
        current = button.get_attribute('value')
        button.locator('.rankIcon').tap()
        expect(dialog).to_be_visible()
        expect(loc('#speciesTitle')).to_have_text(button.get_attribute('data-title'))
        expect(loc('#speciesGrid [aria-pressed=true]')).to_have_attribute('data-kind', current)
        labels = loc('#speciesGrid [data-kind]').all_text_contents()
        assert set(labels) == set(choices) and len(labels) == len(choices), labels
        assert dialog.evaluate("""async dialog => {
            const rect=e=>e.getBoundingClientRect();
            const grid=dialog.querySelector('#speciesGrid'), b=rect(grid);
            const selected=rect(grid.querySelector('[aria-pressed=true]'));
            if(rect(dialog).top < -1 || rect(dialog).bottom>innerHeight+1 ||
                grid.scrollWidth>grid.clientWidth+1 || selected.top < b.top-1 || selected.bottom>b.bottom+1)
                throw Error('Outside grid '+JSON.stringify([rect(dialog),b,selected,grid.scrollWidth,grid.clientWidth]));
            const urls=new Set();
            for(const button of grid.children){
                const icon=button.querySelector('.rankIcon');
                if(!icon || rect(icon).width<28 || rect(button).width<44 || rect(button).height<44 ||
                    button.scrollWidth>button.clientWidth+1 || button.scrollHeight>button.clientHeight+1)
                    throw Error('Bad cell '+button.innerText+' '+[rect(icon).width,button.clientWidth,button.clientHeight,button.scrollWidth,button.scrollHeight]);
                const url=getComputedStyle(icon).backgroundImage.slice(5,-2);
                if(!url.startsWith('data:image/'))throw Error('Face source '+url.slice(0,25));
                urls.add(url);
            }
            await Promise.all([...urls].map(src=>{
                const img=new Image();img.src=src;return img.decode();
            }));
            if(urls.size!==grid.children.length)throw Error('Duplicate icon '+urls.size);
            return true;
        }"""), (width, selector, choices)

    try:
        initial = state()
        assert initial['calcArea']=='ref'
        for cancel in ('close', 'escape', 'back'):
            open_grid(CHILD, names)
            if cancel == 'close':
                save('child-picker')
                loc('#speciesClose').tap()
            elif cancel == 'escape':
                page.keyboard.press('Escape')
            else:
                page.go_back()
            expect(dialog).not_to_be_visible()
            expect(loc(CHILD)).to_be_focused()
            assert state() == initial
        pick_face(page, CHILD, 'ユグドラシル')
        assert state()['calcPages']['plan']['c'] == 'ドラゴン'
        assert state()['calcPages']['plan']==initial['calcPages']['plan'] and state()['c']==initial['c']
        loc('[data-kin-detail]').tap()
        left, right = '[data-kin-alt=g3]', '[data-kin-alt=g4]'
        for button in (left, right):
            expect(loc(button)).to_be_disabled()
        loc('[data-kin-sync]').tap()
        for button, value in [(left, 'ケンタウロス'), (right, 'ザン')]:
            open_grid(button, own[1:])
            save('allowed-' + loc(button).get_attribute('data-kin-alt'))
            loc(f'#speciesGrid [data-kind="{value}"] .rankIcon').tap()
            expect(loc(button)).to_have_attribute('value', value)
        save('linked-filters')
        loc('[data-kin-detail]').tap()
        loc('#kinHint [data-kin-free]').tap()
        loc('[data-kin-detail]').tap()
        open_grid(right, names)
        save('alternate-picker')
        loc('#speciesGrid [data-kind=アローヘッド]').tap()
        family = state()['kin']
        save('alternate')
        assert [family[k] for k in ('c', 'g3', 'g4')] == ['ユグドラシル', 'ケンタウロス', 'アローヘッド']
        # Picking an already selected child must not reset a hand-picked parent.
        loc('[data-kin-detail]').tap()
        loc('[data-kin-slot=p1]').nth(1).tap()
        current = state()
        pick_face(page, CHILD, 'ユグドラシル')
        assert state() == current
        loc('[data-rt=mon]').tap()
        if not loc('#rpick [data-rm=ザン]').is_visible():
            loc('#rpick [data-rmo]').tap()
        expect(loc('#rpick [data-rm] img')).to_have_count(34)
        loc('#rpick [data-rm=ザン] img').tap()
        expect(loc('#rpick [data-rmo] b')).to_have_text('ザン')
        expect(loc('#rmon .rr img')).to_have_count(66)
        loc('[data-rt=family]').tap()
        assert state()['kin'] == current['kin'] and state()['calcPages']['plan']['c'] == 'ドラゴン'
        assert not errors, errors
        print('PASS', width, height, 'face images, cancel, back, filters, same child and 1v1', flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = parser.parse_args()
    if args.out:
        args.out.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        b = (pw.webkit.launch(executable_path=pw.webkit.executable_path) if args.engine == 'webkit'
             else pw.chromium.launch(executable_path=shutil.which('chromium')))
        for size in ((320, 436), (390, 844), (430, 932)):
            exercise(b, args.root.resolve(), *size, args.out)
        b.close()
