# 直す前と後を、同じ見本・同じ状態で撮る。見本は公開しているガイドの物だけ
from lib import *
import sys,pathlib
sys.path.insert(0,'app/tests')
from compare_reread import OLD
from playwright.sync_api import expect
P=[pathlib.Path('app/guide/v9')/f'photo-{n}.webp' for n in 'ab']
with sync_playwright() as pw:
    for name,url in (('before',BASE),('after',APP)):
        p=open_page(pw,'webkit',390,url,insets=False);p.set_default_timeout(30000)
        p.goto(url+'#home')
        with p.expect_file_chooser() as fc: p.locator('#home [data-photo-start]').first.tap()
        fc.value.set_files(P);p.locator('#recentRead').wait_for(timeout=120000);p.evaluate(OLD)
        p.goto(url+'#list');p.reload();p.locator('#hl [data-hopen]').first.tap();p.locator('#hsd [data-scompare="0"]').tap()
        p.locator('#scBody .scResults .rgHCard').first.wait_for();p.wait_for_timeout(500);shot(p,f'{name}-open')
        if name=='after':
            p.locator('[data-scread]').tap();expect(p.locator('[data-scsave]')).to_be_enabled(timeout=120000);p.wait_for_timeout(400);shot(p,'after-read')
        print(name,p.errors);p.context.browser.close()
