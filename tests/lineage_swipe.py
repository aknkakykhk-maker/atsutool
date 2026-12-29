"""Switch the two grandparent lanes, verify parent 2 totals and apply all six slots."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright
from compatibility import ROOT, URL, local_page, source_data
from lineage_rank import Scores, pick_face
from mobile import WIDTHS


def check(browser, width, url, out):
    engine = browser.browser_type.name
    if url:
        p = browser.new_page(viewport=dict(width=width,height=WIDTHS[width]),is_mobile=True,
                             has_touch=True,locale='ja-JP',reduced_motion='reduce')
        errors = []
        p.on('pageerror',lambda e: errors.append(str(e)))
    else:
        p,errors = local_page(browser, ROOT, width, WIDTHS[width])
    p.goto((url or URL)+'#ref')
    loc = p.locator
    scores = Scores(source_data((ROOT/'index.html').read_text()),{})
    state = lambda: p.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')
    selected = lambda k: loc(f'[data-kin-slot={k}][aria-pressed=true]').get_attribute('data-kin-name')

    def swipe(right):
        grid = loc('#kinGrid').bounding_box()
        x = grid['x']+grid['width']*(.16 if right else .80)
        y = grid['y']+grid['height']*.45
        dx = grid['width']*(.64 if right else -.64)
        if engine=='chromium':
            cdp = p.context.new_cdp_session(p)
            for i in range(7):
                cdp.send('Input.dispatchTouchEvent',dict(type='touchMove' if i else 'touchStart',
                    touchPoints=[dict(x=x+dx*i/6,y=y)]))
                p.wait_for_timeout(28)
            p.wait_for_timeout(115)
            cdp.send('Input.dispatchTouchEvent',dict(type='touchEnd', touchPoints=[]))
            p.wait_for_timeout(220)
            cdp.detach()
        else:
            p.mouse.move(x,y)
            p.mouse.down()
            p.mouse.move(x+dx,y,steps=6)
            p.mouse.up()

    def fit(name):
        if out:
            p.screenshot(path=out/f'{engine}-{width}-{name}.png')
        assert p.evaluate("""()=>{
            const nav=document.querySelector('#nav').getBoundingClientRect().top;
            return document.documentElement.scrollWidth<=innerWidth &&
                [...document.querySelectorAll('.kinTitle,.kinTools button,.kinFoot button,#kinHint')].every(el=>{
                    const r=el.getBoundingClientRect();
                    return !r.width||r.bottom<=nav&&el.scrollWidth<=el.clientWidth+1
                })
        }"""),(engine,width,name)

    pick_face(p,'[data-kin-child]','ゴースト')
    loc('[data-kin-slot=g1][data-kin-name=キュービ]').tap()
    left = {k:selected(k) for k in ('g1','g2','p1','p2')}
    loc('#kinp1 [aria-pressed=true]').tap()
    expect(loc('[data-mini=p1]')).to_have_attribute('data-fixed','true')
    before,original = state(),loc('#kinSum strong').text_content()
    fit('first')
    swipe(True)
    expect(loc('#king3')).to_be_visible()
    assert state()==before and original==loc('#kinSum strong').text_content()
    assert selected('g3')==selected('g4')=='キュービ'
    loc('[data-kin-slot=g4][data-kin-name=キュービ]').tap()
    expect(loc('[data-mini=g4]')).to_have_attribute('data-fixed','true')
    loc('[data-kin-slot=g3][data-kin-name=ニャー]').tap()
    expect(loc('[data-kin-mirror]')).to_have_attribute('aria-pressed','false')
    assert selected('g4')=='キュービ'
    loc('[data-kin-slot=g4][data-kin-name=ザン]').tap()
    family = dict(left,c='ゴースト',g3='ニャー',g4='ザン',p2=selected('p2'))
    assert selected('p1')==left['p1']
    expected = scores.column(family,'p2')
    actual = loc('#kinp2 button').evaluate_all('els=>els.map(e=>[e.dataset.kinName,+e.dataset.kinValue])')
    assert len(actual)==34 and all(expected[n]==v for n,v in actual)
    assert float(loc('#kinSum strong').text_content())==max(expected.values())==expected[family['p2']]
    fit('second')
    swipe(False)
    expect(loc('#king1')).to_be_visible()
    assert all(selected(k)==left[k] for k in ('g1','g2','p1'))
    loc('[data-kin-page]').tap()
    assert selected('g3')=='ニャー' and selected('g4')=='ザン'
    loc('[data-kin-mirror]').tap()
    assert selected('g3')==selected('g4')=='キュービ'
    loc('[data-kin-mirror]').tap()
    assert selected('g3')=='ニャー' and selected('g4')=='ザン'
    loc('[data-kin-apply]').tap()
    assert all(state()[k]==v for k,v in family.items()),family
    assert not errors,errors
    p.close()
    print('PASS',engine,width,original,expected[family['p2']],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--url')
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.out:
        args.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        for engine in ('chromium','webkit'):
            b=pw[engine].launch(executable_path=shutil.which('chromium') if engine=='chromium' else None)
            for width in WIDTHS:
                check(b,width,args.url,args.out)
            b.close()
