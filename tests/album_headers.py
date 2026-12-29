"""Two old photos of one relative. Use the public guide and fictional names only."""
import argparse
import shutil

from playwright.sync_api import expect, sync_playwright

from album_cells import images
from album_overlap import open_album_home
from album_choice import SNAPSHOT
from compatibility import ROOT, URL, local_page


def fixture(case):
    # The first of two almost identical images may end inside the last row.
    # A change to one title or star must override the other 11 matches.
    if case.startswith('prefix-'):
        js = images(case.split('-')[1], .84)
        start, end = js.index("    const next="), js.index(" const db=")
        # A narrower re-encoded copy, cut off just below the third row.
        return js[:start] + """
        const crop=await jpeg(header([...a.slice(0,2),...last]),0,60+3*83+19,.84);
        const im=[[jpg(a,.91)], [full.toDataURL('image/jpeg',.91),crop], [jpg(d,.89)]];
        """ + js[end:]
    js = images(case, .84)
    start = js.index("    const next=")
    end = js.index(" const db=", start)
    return js[:start] + """
    const test=CASE;
    async function source(later) {
      if(test==='heart'||test==='dots'||test==='star'){
        return later?header([...a.slice(0,2),...last]):full;
      }
      const cut=!later&&test==='partial';
      const pic=new Image();pic.src='guide/v9/photo-'+(cut?'a':'b')+'.webp';await pic.decode();
      const out=canvas(710,444);
      const g=out.getContext('2d');g.fillStyle='#fefbda';g.fillRect(0,0,710,444);
      g.drawImage(pic,90,cut?1050:143,1000,626,0,0,710,444);
      return out
    }
    const top=test==='margin'?19:0;
    const ref=await source(false),other=await source(true),copy=canvas(710,other.height+top);
    const g=copy.getContext('2d');g.fillStyle='#fefbda';g.fillRect(0,0,710,copy.height);
    g.drawImage(other,0,top);
    if(['heart','dots','star'].includes(test)){
      g.fillStyle='#fc3532';g.font='bold 30px sans-serif';g.fillText('♥',25,34)
    }
    const im=[[jpg(a,.91)],[ref.toDataURL('image/jpeg',.91),copy.toDataURL('image/jpeg',.84)],[jpg(d,.89)]];
    """.replace('CASE', repr(case)) + js[end:]


def check(browser, case):
    page, errors = local_page(browser, ROOT)
    try:
        open_album_home(page, ROOT)
        page.evaluate(fixture(case))
        saved = page.evaluate(SNAPSHOT)
        page.goto(URL + '?two=1#list')
        page.locator('[data-hopen="sample-three"]').first.tap()
        page.locator('#hsd .trioOpen').tap()
        rows = page.locator('#trioPage .trioPart')
        expect(rows).to_have_count(3)
        grandpa = rows.nth(1)
        different = case.removeprefix('prefix-') in ('dots', 'star')
        expect(grandpa.locator('.albumImage')).to_have_count(2 if different else 1)
        expect(grandpa.locator('.albumImage img')).to_have_count(2)
        expect(page.locator('#trioChoose')).to_be_visible(visible=different)
        assert page.evaluate(SNAPSHOT) == saved, (case, "saved originals changed")
        assert not errors, (case, errors)
        print(case, 'separate' if different else 'automatic', 'OK')
    finally:
        page.close()


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = cli.parse_args()
    with sync_playwright() as pw:
        browser = pw[args.engine].launch(**({'executable_path': shutil.which('chromium')}
                                            if args.engine == 'chromium' else {}))
        for variant in ('margin', 'partial', 'heart', 'dots', 'star', 'prefix-same', 'prefix-dots', 'prefix-star'):
            check(browser, variant)
        browser.close()
