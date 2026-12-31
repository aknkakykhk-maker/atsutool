"""Capture the guide from local HTML, using synthetic affinity selections only.

Without --guide or --docs this script does not write any files. For a paired
example, pass --before pointing at a checkout of 1919529 and --docs DIR.
"""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

from compatibility import ROOT, URL, local_page
from score_rules import Rules

HIGHLIGHT = 'outline:3px solid #d7381b;outline-offset:1px;box-shadow:0 0 0 5px white'


def capture(browser, root, guide=None, docs=None, old=False):
    tag = 'before' if old else 'after'
    page, errors = local_page(browser, root, 390, 1080, scale=2)
    rules = Rules.of(root)
    best = rules.best('ドラゴン')[0][0]
    first, second = (rules.best('ドラゴン', parent)[0][0] for parent in ('ユグドラシル', 'デュラハン'))
    gain, small = rules.gain(9, 6, 6), rules.gain(3, 3, 3)
    l = page.locator

    def click(sel):
        l(sel).first.click()

    def bounds(sel):
        return l(sel).first.bounding_box()

    def bottom(sel):
        b = bounds(sel)
        return b['y'] + b['height']

    def save(dest, name, *, start=0, end=0, selector=None, outline=None):
        if dest is None:
            return
        if outline:
            old_style = l(outline).first.evaluate("(e,s)=>{const old=e.style.cssText;e.style.cssText+=';'+s;return old}", HIGHLIGHT)
        if selector:
            l(selector).first.screenshot(path=dest / (name + '.png'), animations='disabled')
        else:
            assert 0 <= start < end <= page.viewport_size['height'], (name, start, end)
            page.screenshot(path=dest / (name + '.png'), animations='disabled',
                            clip={'x':0,'y':start,'width':390,'height':end-start})
        if outline:
            l(outline).first.evaluate('(e,s)=>e.style.cssText=s', old_style)
        assert not errors, errors

    def example(name, **kwargs):
        save(docs, f'compat-{name}-{tag}', **kwargs)

    def start():
        page.goto(URL + '#plan')
        page.evaluate("localStorage.removeItem('lmf_aisho_v1')")
        page.goto(URL + '?empty=1#plan')
        page.evaluate('document.fonts.ready')

    def bonuses():
        click('#ph [data-sheet=ex]')
        for key, value in {'a3':2,'a2':1,'an0':2,'b3':1,'b2':2,'bn0':1}.items():
            l('#' + key).fill(str(value))
        click('#sh_ex .shx')
        assert f'{small:g}' in l('#ph .bdTotal').inner_text()

    start()
    dragon = '#lc [data-c="ドラゴン"]'
    save(guide, 'kid', end=bottom(dragon)+8, outline=dragon)
    click(dragon)
    save(guide, 'guide-plan-candidate', end=bottom('#l1 .r:nth-child(2)')+1)
    click('#ph [data-pickset]')
    save(guide, 'sub-start', start=bounds('#plan')['y']-3, end=bottom('#ph .pt.tools')+7,
         outline='#ph [data-subkey=mode]')
    search = l('#pick [data-aff-find]')
    search.fill('ゆぐどらしる')
    search.blur()
    save(guide, 'guide-plan-search', end=bottom('#l1 [data-n="ユグドラシル"]')+9, outline='#ph .affSearch')
    search.fill('')
    click('#pick [data-aff-mode]')
    click('#l1 [data-n="ユグドラシル"]')
    click('[data-ac-next]')
    click('#l1 [data-n="デュラハン"]')
    assert f'{abs(first - second):g}点' in l('.acDiff').inner_text()
    save(guide, 'guide-plan-compare', selector='#affCompareBody')
    # Equal-sized crops of actual dialogs. A shorter viewport reveals differences
    # in the amount of information visible without scrolling.
    page.set_viewport_size({'width':390, 'height':844})
    example('compare', selector='#sh_affCompare')
    page.set_viewport_size({'width':390, 'height':1080})
    click('#sh_affCompare .shx')
    click('#pick [data-aff-mode]')
    click('#l1 [data-n="ユグドラシル"]')
    click('#plan [data-act=g1]')
    example('grandparent', end=bottom('#lg button:nth-child(3)')+1)
    click('#actb [data-opt]')
    if not old: click('[data-combo-pick="0"]')
    click('#res .aqAll summary')
    for key, value in {'a3':5,'a2':4,'b3':4,'b2':2,'an0':3,'an1':2,'bn0':1}.items():
        l(f'#res [data-affnum="{key}"]').select_option(str(value))
    page.evaluate("document.activeElement.blur()")
    assert l('#res .agNowBadge strong').inner_text() == f'{best + gain:g}'
    assert f'{best:g}' in l('#res .agEnd.base').inner_text()
    assert f'{gain:g}' in l('#res .agGain').inner_text()
    save(guide, 'guide-plan-gauge', selector='#res .affGraph')
    save(guide, 'guide-plan-quick', selector='#res .affQuick')
    example('gauge', selector='#res .hero')
    if guide:
        start()
        click(dragon)
        bonuses()
        save(guide, 'guide-plan-bonus', end=bottom('#l1 .r:nth-child(2)')+1, outline='#ph .bonusDoor')
        click('#nav [data-tab=rev]')
        click('#ph [data-pickset]')
        click('#ph [data-copy-plan]')
        save(guide, 'guide-reverse-pick', end=bottom('#l1 .r')+1, outline='#ph .bonusDoor')
        click('#actb [data-step="2"]')
        top = max(rules.best(child)[0][0] for child in rules.names)
        assert f'{top + small:g}' in l('#rvkw .scoreLine').first.inner_text()
        save(guide, 'guide-reverse-rank', end=bottom('#rvkw .r:nth-child(4)')+1, outline='#ph .bonusDoor')
        start()
        click('#lc [data-c="ピクシー"]')
        save(guide, 'hand-shortcut', end=bottom('#ph .pt.tools')+7, outline='#ph [data-hpick=a]')
        click('#l1 [data-p=p1]')
        page.set_viewport_size({'width':390,'height':844})
        save(guide, 'auto', start=bounds('#actb')['y'], end=844, outline='#actb [data-opt]')
    assert not errors, errors
    page.close()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--before', type=Path)
    parser.add_argument('--guide', type=Path)
    parser.add_argument('--docs', type=Path)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    args = parser.parse_args()
    for dest in (args.guide, args.docs):
        if dest is not None:
            dest.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        if args.before:
            capture(browser, args.before.resolve(), docs=args.docs, old=True)
        capture(browser, args.root.resolve(), guide=args.guide, docs=args.docs)
        browser.close()
