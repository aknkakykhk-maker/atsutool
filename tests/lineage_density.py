"""Count fully visible, actionable ranks in each lane, including phone safe areas."""
import argparse
from pathlib import Path
import shutil

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page


# Width, height, simulated top and bottom safe areas, minimum visible rows.
VIEWS = [
    (320, 568, 0, 0, 6), (390, 844, 0, 0, 12), (430, 932, 0, 0, 14),
    (320, 568, 20, 0, 6), (390, 844, 47, 34, 10), (430, 932, 59, 34, 12),
]
METRICS = """() => {
  const box=e=>e.getBoundingClientRect(), nav=box(document.querySelector('#nav'));
  return [...document.querySelectorAll('.kinRows')].map(e=>{
    const r=box(e);
    const visible=[...e.children].filter(el=>{
      const b=box(el);
      return b.height>=44 && b.width>=44 && b.top>=r.top-.1 && b.bottom<=Math.min(r.bottom,nav.top)+.1
        && el.contains(document.elementFromPoint(b.left+b.width/2,b.top+b.height/2));
    });
    return {rows:visible.length, height:Math.round(r.height), first:visible[0]?.dataset.kinName};
  });
}"""


def run(browser, root, out, *, baseline=False):
    page, errors = local_page(browser, root)
    page.goto(URL + '#ref')
    loc = page.locator
    expect(loc('#kinGrid')).to_be_visible()
    counts = []
    for w, h, top, bottom, target in VIEWS:
        page.set_viewport_size(dict(width=w, height=h))
        page.evaluate("""([t,b])=>{
          const style=document.documentElement.style;
          style.setProperty('--sat',t+'px');style.setProperty('--sab',b+'px');
          return document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))));
        }""", [top,bottom])
        metrics = page.evaluate(METRICS)
        n = min(m['rows'] for m in metrics)
        print('before' if baseline else 'after', f'{w}x{h}', top, bottom, metrics[0]['height'], n, 'full rows')
        if out:
            page.screenshot(path=out / f'{"old" if baseline else "new"}-{w}-{top}.png', animations='disabled')
        if not baseline:
            assert len(metrics) == 4 and n >= target, metrics
            assert all(m['first'] and m['rows'] == n for m in metrics)
            assert page.evaluate('document.documentElement.scrollHeight<=innerHeight+1 && !scrollY')
        counts.append(n)
    if not baseline:
        # Jump to the selected row after independent scrolling of just one lane.
        lane = loc('#kinp2')
        lane.evaluate("el=>el.scrollTop=el.scrollHeight")
        expect(lane.locator('button').last).to_be_in_viewport()
        expect(loc('.kinp2 .kinTitle strong')).to_be_visible()
        assert loc('#king1').evaluate('el=>el.scrollTop') == 0
        loc('[data-kin-jump=p2]').tap()
        expect(lane.locator('[aria-pressed=true]')).to_be_in_viewport(ratio=.99)
        expect(loc('.kinp2 .kinTitle small')).to_be_visible()
        assert len(set(counts)) > 1
        # A restored low-ranked choice must not be pushed out of view when
        # ResizeObserver fits a whole number of rows after the first layout.
        page.set_viewport_size(dict(width=320, height=568))
        page.add_init_script("document.addEventListener('DOMContentLoaded',()=>document.documentElement.style.setProperty('--sat','20px'))")
        loc('#kinChild').tap()
        loc('#speciesGrid [data-kind=ケンタウロス]').tap()
        selected = loc('#king2 [data-kin-name=ガリ]')
        selected.tap()
        page.reload()
        expect(selected).to_have_attribute('aria-pressed','true')
        page.wait_for_function("parseFloat(document.querySelector('#kinGrid').style.getPropertyValue('--kin-row'))>44")
        expect(selected).to_be_in_viewport(ratio=.98)
        expect(loc('.king2 .kinTitle small')).to_be_visible()
        for _ in range(2):
            loc('[data-kin-detail]').tap()
            page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
            expect(selected).to_be_in_viewport(ratio=.98)
        lane.evaluate("el=>el.scrollTop=el.scrollHeight")
        for height in (588, 527, 568):
            page.set_viewport_size(dict(width=320, height=height))
            page.evaluate('new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))')
            expect(lane.locator('button').last).to_be_in_viewport(ratio=.98)
            expect(selected).to_be_in_viewport(ratio=.98)
    assert not errors, errors
    page.close()
    return counts


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--baseline', type=Path)
    parser.add_argument('--out', type=Path)
    parser.add_argument('--engine', choices=('chromium', 'webkit'), default='chromium')
    opt = parser.parse_args()
    if opt.out:
        opt.out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        browser = pw[opt.engine].launch(executable_path=shutil.which('chromium')
                                       if opt.engine == 'chromium' else pw.webkit.executable_path)
        prior = run(browser, opt.baseline.resolve(), opt.out, baseline=True) if opt.baseline else None
        now = run(browser, opt.root.resolve(), opt.out)
        if prior:
            assert all(n > p for n, p in zip(now, prior)), (prior, now)
        browser.close()
