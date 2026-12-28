"""Compare the stitched and individual views on old, fictional IDB photos."""
import argparse
import shutil

from playwright.sync_api import expect, sync_playwright
from album_overlap import fixture
from compatibility import local_page, URL, ROOT


def images(change, scale):
    js = fixture(scale, False)
    original = "if(false)last[0][1]=['ちから','能力'];"
    assert js.count(original) == 1
    if change == 'dots':
        return js.replace(original, "last[0][1]=['かじこさ','能力'];")
    if change == 'star':
        js = js.replace(original, "last[0][1]=['かしこさ','能力2'];")
        assert js.count("g.fillText('★★★',x+w/2,y+70)") == 1
        return (js.replace("g.fillStyle=colors[kind]", "g.fillStyle=colors[kind==='能力2'?'能力':kind]")
                .replace("g.fillText('★★★',x+w/2,y+70)", "g.fillText(kind==='能力2'?'★★☆':'★★★',x+w/2,y+70)"))
    return js


def check(browser, scale, change):
    page, errors = local_page(browser, ROOT, 390, 844)
    loc = page.locator
    try:
        page.goto(URL+'#home')
        old = page.evaluate(images(change, scale))
        page.goto(URL+'?cuts=1#list')
        loc('[data-hopen="sample-three"]').first.tap()
        expect(loc('#hsd [data-hsv=d]')).to_have_attribute('aria-pressed', 'true')
        loc('#hsd [data-hsv=g]').tap()
        loc('#hsd [data-hsv=p]').tap()
        people = loc('#hsd .hmx')
        expect(people).to_have_count(3)
        separate = change != 'same'
        grandpa = people.nth(1)
        expect(grandpa.locator('.albumImage')).to_have_count(2 if separate else 1)
        loc('#hsd [data-hlight="cards"]').tap()
        expect(people.nth(0).locator('.allCuts canvas')).to_have_count(12)
        expect(grandpa.locator('.allCuts canvas')).to_have_count(15 if separate else 12)
        expect(people.nth(2).locator('.allCuts canvas')).to_have_count(6)
        expect(grandpa.locator('.allCuts .note')).to_have_count(1 if separate else 0)
        # First row in the original picture is blue, green, pink, in this order.
        colors = grandpa.locator('.allCuts canvas').evaluate_all("""cs=>cs.slice(0,3).map(c=>{
            const [r,g,b]=c.getContext('2d').getImageData(c.width*.15,c.height*.2,1,1).data;
            return b>r&&b>g?'blue':g>r&&g>b?'green':r>g&&r>b?'pink':'unknown'
        })""")
        assert colors == ['blue','green','pink'], (colors, scale, change)
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth+1')
        loc('#hsd [data-hlight="all"]').tap()
        loc('#hsd [data-hsv=p]').tap()
        expect(grandpa.locator('.albumImage')).to_have_count(2 if separate else 1)
        assert page.evaluate("localStorage.lmf_hiden_v1") == old
        assert not errors, errors
        print(scale, change, 'OK', flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = cli.parse_args()
    with sync_playwright() as pw:
        browser = pw[args.engine].launch(**({'executable_path': shutil.which('chromium')}
                                            if args.engine == 'chromium' else {}))
        for ratio in (.98, .84):
            for variant in ('same', 'dots', 'star'):
                check(browser, ratio, variant)
        browser.close()
