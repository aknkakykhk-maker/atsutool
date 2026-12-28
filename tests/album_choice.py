"""Choose which old photos to display. No imports or edits of user data.

Run python tests/album_choice.py --engine webkit (or chromium).
"""
import argparse
import shutil

from playwright.sync_api import expect, sync_playwright

from album_cells import images
from compatibility import ROOT, URL, local_page


SNAPSHOT = """async () => {
 const db = await new Promise((resolve, reject) => {
   const r = indexedDB.open('lmf_shots', 1);
   r.onsuccess = () => resolve(r.result);
   r.onerror = () => reject(r.error);
 });
 try {
   const photos = await new Promise((resolve, reject) => {
     const tx = db.transaction('im'), store = tx.objectStore('im');
     const keys = store.getAllKeys(), data = store.getAll();
     tx.oncomplete = () => resolve([keys.result, data.result]);
     tx.onabort = () => reject(tx.error);
   });
   return [localStorage.lmf_hiden_v1, ...photos];
 } finally { db.close() }
}"""


def check(browser, width):
    page, errors = local_page(browser, ROOT, width, {320: 568, 390: 844, 430: 932}[width])
    loc = page.locator
    dialog = loc('#trioPicker')
    rows = loc('#trioPage .trioPart')
    checks = loc('#pickerPhotos input')
    grandpa = loc('#hsd .hmx').nth(1)

    def open_set():
        loc('[data-hopen="sample-three"]').first.tap()
        expect(loc('#hsd [data-hsv=d]')).to_have_attribute('aria-pressed', 'true')
        loc('#hsd [data-hsv=g]').tap()
        loc('#hsd [data-hsv=p]').tap()
        loc('#hsd .trioOpen').tap()

    def visible_photos(hidden):
        expect(dialog).not_to_be_visible()
        expect(rows).to_have_count(3, timeout=20000)
        for i, (row, original) in enumerate(zip(rows.all(), saved[2])):
            visible = original[:-1] if hidden and i == 1 else original
            actual = row.locator('.albumImage img').evaluate_all('imgs=>imgs.map(img=>img.src)')
            assert sorted(actual) == sorted(visible), (i, len(actual), len(visible))
            expect(row.locator('.albumImage')).to_have_count(2 if i == 1 and not hidden else 1)
        assert loc('#trioView').evaluate(
            'e=>e.scrollWidth<=e.clientWidth+1 && e.scrollHeight<=e.clientHeight+1')
        assert page.evaluate(SNAPSHOT) == saved

    def pick(hidden):
        loc('#trioChoose').tap()
        expect(dialog).to_be_visible()
        expect(checks).to_have_count(3)
        assert all('祖父' in s for s in loc('#pickerPhotos label').all_text_contents())
        assert checks.evaluate_all('xs=>xs.map(x=>x.checked)') == [True, True, not hidden]
        assert dialog.evaluate('e=>e.scrollWidth<=e.clientWidth+1')
        for button in ['#pickerBack', '#pickerApply']:
            expect(loc(button)).to_be_in_viewport()

    def close_album(hidden):
        loc('#trioClose').tap()
        expect(loc('#trio')).to_be_hidden()
        expect(grandpa.locator('.albumImage')).to_have_count(1 if hidden else 2)

    try:
        page.goto(URL + '#home')
        old = page.evaluate(images('star', .84))
        saved = page.evaluate(SNAPSHOT)
        assert saved[0] == old and list(map(len, saved[2])) == [1, 3, 1]
        page.goto(URL + '?album=choice#list')
        open_set()
        visible_photos(False)
        # One star differs. Both images must remain unless explicitly hidden.
        pick(False)
        checks.last.tap()
        checks.first.tap()
        expect(checks.nth(1)).to_be_disabled()
        loc('#pickerBack').tap()
        visible_photos(False)

        pick(False)
        loc('#pickerPhotos label').last.tap()
        expect(checks.last).not_to_be_checked()
        loc('#pickerApply').tap()
        visible_photos(True)
        loc('#trioZoom').tap()
        expect(loc('#trioZoom')).to_have_attribute('aria-pressed', 'true')
        expect(rows.nth(1).locator('.albumImage img')).to_have_count(2)
        loc('#trioZoom').tap()
        visible_photos(True)
        close_album(True)

        page.reload()
        open_set()
        visible_photos(True)
        pick(True)
        checks.last.tap()
        loc('#pickerApply').tap()
        visible_photos(False)
        close_album(False)
        page.reload()
        open_set()
        visible_photos(False)
        close_album(False)
        assert page.evaluate(SNAPSHOT) == saved and not errors, errors
        print('PASS album choice', browser.browser_type.name, width, flush=True)
    finally:
        page.close()


if __name__ == '__main__':
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = cli.parse_args()
    with sync_playwright() as pw:
        browser = pw[args.engine].launch(**({'executable_path': shutil.which('chromium')}
                                            if args.engine == 'chromium' else {}))
        try:
            for width in (320, 390, 430):
                check(browser, width)
        finally:
            browser.close()
