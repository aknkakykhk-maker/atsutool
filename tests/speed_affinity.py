"""Local mobile Chromium comparison. No hooks in the app, no real saved data."""
import argparse
import json
import shutil
import statistics
from pathlib import Path

from playwright.sync_api import sync_playwright
from mobile import ROOT, serve

ACTIONS = [
    ('kid', '#home [data-tab=plan]'),
    ('kid_search', '#pkid [data-aff-find]', 'どらごん'),
    ('parents', '#lc [data-c=ドラゴン]'),
    ('parent_search', '#pick [data-aff-find]', 'ゆぐどらしる'),
    ('choose_parent', '#l1 [data-n=ユグドラシル]'),
    ('grand', '#plan [data-act=g1]'),
    ('next_parent', '#plan [data-act=p2]'),
    ('cols', '#pick [data-cols="1"]'),
    ('cols_search', '#pick [data-aff-find]', 'ざん'),
    ('one', '#pick [data-cols="0"]'),
    ('reverse', '#nav [data-tab=rev]'),
    ('rank', '#hd [data-step="2"]'),
    ('rank_search', '#pick [data-aff-find]', 'ざん'),
    ('rank_choose', '#rvkw [data-rvc=ザン]'),
    ('result', '#actb [data-opt]'),
    ('home', '#nav [data-tab=home]'),
    ('resume', '#home [data-tab=plan]'),
]
CHECK = {
    'kid': ('#lc [data-c]', 34),
    'kid_search': ('#lc [data-c].affFound', 1),
    'parents': ('#l1 [data-p]', 34),
    'parent_search': ('#l1 [data-p].affFound', 1),
    'grand': ('#lg [data-g]', 34),
    'next_parent': ('#l2 [data-p]', 34),
    'cols_search': ('#rail button[data-g].affFound', 4),
    'rank': ('#rvkw [data-rvc]', 34),
    'rank_search': ('#rvkw [data-rvc].affFound', 1),
    'result': ('#res .hero', 1),
}

MEASURE = """async ([name,selector,value])=>{
 const e=document.querySelector(selector);
 if(!e?.getClientRects().length)throw Error(name+' '+selector);
 const start=performance.now();
 if(value===undefined)e.click();
 else {
  e.value=value;
  e.dispatchEvent(new Event('input',{bubbles:true}))
 }
 void document.body.offsetHeight;
 const duration=performance.now()-start;
 await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
 return duration
}"""


def run(browser, url):
    page = browser.new_page(viewport={"width": 390, "height": 844}, is_mobile=True,
                            has_touch=True, locale="ja-JP")
    errors = []
    page.on('pageerror', lambda e: errors.append(str(e)))
    cdp = page.context.new_cdp_session(page)
    cdp.send('Network.enable')
    cdp.send('Network.setBlockedURLs', {'urls': ['https://*']})
    page.goto(url)
    page.wait_for_function("performance.getEntriesByName('first-contentful-paint').length")
    times = {}
    for action in ACTIONS:
        name = action[0]
        # v10では「1枠ずつ・3列」が「設定」の中にある。開く手間は測る時間に入れない。
        settings = page.locator('#pick [data-pickset][aria-expanded=false]')
        if name == 'cols' and settings.count():
            settings.tap()
        # New versions open the result directly from the ranking.
        if name == 'result' and page.locator('#res .hero').is_visible():
            times[name] = 0
        else:
            times[name] = page.evaluate(MEASURE, action)
        assert not errors, (name, errors)
        if name in CHECK:
            selector, expected = CHECK[name]
            count = page.locator(selector).count()
            assert count == expected, (name, count, expected)
    times['all_actions'] = sum(times.values())
    times['reverse_and_rank'] = times['reverse'] + times['rank']
    page.close()
    return times


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('before', type=Path)
    parser.add_argument('--after', type=Path, default=ROOT)
    parser.add_argument('--runs', type=int, default=9)
    parser.add_argument('--chromium', default=shutil.which('chromium'))
    args = parser.parse_args()
    if args.runs < 1:
        parser.error('--runs must be positive')
    servers = dict(before=serve(args.before.resolve()), after=serve(args.after.resolve()))
    results = {name: [] for name in servers}
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=args.chromium)
        print(browser.version, flush=True)
        for i in range(args.runs):
            for name in list(servers)[::(-1 if i % 2 else 1)]:
                times = run(browser, servers[name][1])
                results[name].append(times)
                print(name, i+1, json.dumps({k:round(v,2) for k,v in times.items()}), flush=True)
        browser.close()
    for name, rows in results.items():
        servers[name][0].shutdown()
        print(name, 'median', {k:round(statistics.median(r[k] for r in rows), 2) for k in rows[0]})


if __name__=='__main__':
    main()
