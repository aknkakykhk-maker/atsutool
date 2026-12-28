"""Four independently scrollable family ranks keep the same row boundary.

Use the real Home -> 早引き相性表 entry, then select low ranks/scroll/resize.
Also ensure the neighbouring 1対1 and 34×34 全表 keep their geometry.
No real user screenshots or saved data are used. Run with --engine webkit
or --engine chromium.
"""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from compatibility import ROOT, URL, local_page

VIEWS = [(320, 568, 20, 0), (390, 844, 47, 34), (430, 932, 59, 34)]
LANES = ('king1', 'king2', 'kinp1', 'kinp2')
MEASURE = """() => {
  const bounds = e=>e.getBoundingClientRect();
  return [...document.querySelectorAll('.kinRows')].map(list=>{
    const r=bounds(list), rows=[...list.children], h=bounds(rows[0]).height;
    const lines=rows.map(row=>bounds(row).top-r.top);
    const residual=lines.reduce((a,b)=>Math.abs(a)<=Math.abs(b)?a:b, Infinity);
    const chosen=rows.findIndex(row=>row.getAttribute('aria-pressed')==='true');
    const cur=bounds(rows[chosen]),last=bounds(rows[rows.length-1]);
    return {id:list.id, h, top:r.top, phase:residual, first:Math.round(list.scrollTop/h),
            selected:chosen+1, selectedVisible:cur.top>=r.top-1 && cur.bottom<=r.bottom+1,
            lastVisible:last.top>=r.top-1 && last.bottom<=r.bottom+1,
            count:rows.length,maxScroll:list.scrollHeight-list.clientHeight,scroll:list.scrollTop};
  })
}"""


def settle(page):
    page.evaluate("document.fonts.ready.then(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))))")
    # Let native scroll snapping and IntersectionObserver settle rather than
    # asserting against the transient position while a gesture is moving.
    page.wait_for_timeout(250)


def check(page, tag, stats, out=None):
    settle(page)
    metrics = page.evaluate(MEASURE)
    assert len(metrics) == 4
    assert [m['id'] for m in metrics] == list(LANES)
    assert all(m['count'] == 34 and m['h'] >= 44 for m in metrics), (tag, metrics)
    assert max(m['top'] for m in metrics)-min(m['top'] for m in metrics) <= .1, (tag, metrics)
    # CSS scrollTop uses integer pixels in these engines. Subpixel divergence
    # is expected, but a fraction of a *row* is not (previously 15–25px).
    err = max(abs(m['phase']) for m in metrics)
    assert err <= 1.0, (tag, metrics)
    assert max(m['phase'] for m in metrics)-min(m['phase'] for m in metrics) <= 1.0, (tag, metrics)
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'), tag
    stats.append(err)
    if out:
        page.screenshot(path=out / f'{tag}.png', animations='disabled')
    return metrics


def pair_tables(page):
    loc = page.locator
    loc('[data-rt=mon]').tap()
    if not loc('#rpick .chips').count():
        loc('[data-rmo="1"]').tap()
    for i, name in enumerate(('ユグドラシル','ケンタウロス')):
        if i and not loc('#rpick .chips').count():
            loc('[data-rmo="1"]').tap()
        loc('[data-rm='+name+']').tap()
        for slot in ('p1','p2','g1','g2','g3','g4'):
            loc('#refSlot').select_option(slot)
            settle(page)
            mon = page.evaluate("""()=>{
              const cols=[...document.querySelectorAll('#rmon .rm2>div')],r=e=>e.getBoundingClientRect();
              const a=[...cols[0].querySelectorAll('.rr')],b=[...cols[1].querySelectorAll('.rr')];
              const cells=[...document.querySelectorAll('#rmon .rmh,#rmon .rr,#rmon .rr .n,#rmon .rr .v')];
              const overflow=cells.filter(e=>e.scrollWidth>e.clientWidth+1||e.scrollHeight>e.clientHeight+1).map(e=>e.textContent.trim());
              return {count:[a.length,b.length],delta:Math.max(...a.map((e,i)=>Math.abs(r(e).top-r(b[i]).top))),
                height:Math.max(...a.map((e,i)=>Math.abs(r(e).height-r(b[i]).height))),overflow}
            }""")
            assert mon['count'] == [33, 33] and mon['delta']<=1 and mon['height']<=1 and not mon['overflow'], (name,slot,mon)
        left=loc('#rmon .rm2>div').first.locator('.rr').last
        right=loc('#rmon .rm2>div').last.locator('.rr').last
        right.scroll_into_view_if_needed()
        expect(left).to_be_in_viewport(ratio=.98)
        expect(right).to_be_in_viewport(ratio=.98)
    loc('[data-rt=all]').tap()
    for zoom in (False, True, False):
        if (loc('#mx').get_attribute('class') or '').split().count('large') != int(zoom):
            loc('#mxzoom').tap()
        loc('.mxw').evaluate("e=>{e.scrollLeft=465;e.scrollTop=334}")
        settle(page)
        mx = page.evaluate("""()=>{
          const t=document.querySelector('#mx'),r=e=>e.getBoundingClientRect(),a=[...t.tHead.rows[0].cells].slice(1),rows=[...t.tBodies[0].rows];
          return {count:[a.length,rows.length],column:Math.max(...a.map((e,i)=>Math.abs(r(e).left-r(rows[0].cells[i+1]).left))),row:Math.max(...rows.map(e=>Math.abs(r(e.cells[0]).top-r(e.cells[1]).top))),overflow:document.documentElement.scrollWidth>innerWidth}
        }""")
        assert mx['count']==[34,34] and mx['column']<=1 and mx['row']<=1 and not mx['overflow'], mx


def exercise(browser, root, view, out=None):
    width,height,top,bottom=view
    page, errors=local_page(browser, root, width, height)
    page.goto(URL+'#home')
    loc=page.locator
    loc('#home [data-easy-rank]').tap()
    page.evaluate("""([a,b])=>{const s=document.documentElement.style;s.setProperty('--sat',a+'px');s.setProperty('--sab',b+'px')}""",[top,bottom])
    stats=[]
    check(page,'initial',stats)
    # Intentionally land between two ranks, simulating the end of a partial-row scroll.
    loc('#king1').evaluate("e=>e.scrollTop=e.firstElementChild.getBoundingClientRect().height*7.4")
    sc=check(page,'scroll-g1',stats)
    assert sc[0]['first']>0 and all(x['first']==0 for x in sc[1:]), sc
    loc('#king1 button').nth(8).tap()
    g=check(page,'grand9',stats)
    assert [x['selected'] for x in g[:2]]==[9,9],g
    loc('#kinp1 button').nth(17).tap()
    after=check(page,'parent18',stats,out)
    assert after[2]['selected']==18 and after[3]['first']==0,after
    selected=[x['selected'] for x in after]
    loc('[data-kin-jump=p1]').tap()
    j=check(page,'jump',stats)
    assert [x['selected'] for x in j]==selected and j[2]['selectedVisible'],j
    loc('[data-kin-detail]').tap()
    d=check(page,'detail',stats)
    assert [x['selected'] for x in d]==selected and d[2]['selectedVisible'],d
    loc('[data-kin-detail]').tap()
    check(page,'detail-close',stats)
    # Scroll just the rightmost list to its actual end. Changing the layout
    # must keep the last rank visible and other selections untouched.
    loc('#kinp2').evaluate("e=>e.scrollTop=e.scrollHeight")
    end=check(page,'right-end',stats)
    assert end[3]['lastVisible'] and end[0]['first']>0,end
    for delta in (-48,17,0):
        page.set_viewport_size(dict(width=width,height=height+delta))
        metrics=check(page,f'resize-{delta}',stats)
        assert metrics[3]['lastVisible'] and [m['selected'] for m in metrics]==selected,metrics
    loc('[data-kin-jump=p2]').tap()
    jumped=check(page,'right-jump',stats)
    assert jumped[3]['selectedVisible'] and jumped[0]['first']>0,jumped
    # Preserve the stored choices, not any half-row scroll offset.
    page.reload()
    page.evaluate("""([a,b])=>{const s=document.documentElement.style;s.setProperty('--sat',a+'px');s.setProperty('--sab',b+'px')}""",[top,bottom])
    restored=check(page,'reload',stats)
    assert [x['selected'] for x in restored]==selected and restored[0]['selectedVisible'] and restored[2]['selectedVisible'],restored
    pair_tables(page)
    assert not errors,errors
    print(f'PASS {width}px: {len(stats)} family states, max row boundary difference {max(stats):.3f}px; 1対1, 34×34 all, both scroll directions and zoom')
    page.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--engine',choices=('chromium','webkit'),default='chromium')
    parser.add_argument('--root', type=Path,default=ROOT)
    parser.add_argument('--out',type=Path)
    args=parser.parse_args()
    if args.out:args.out.mkdir(parents=True,exist_ok=True)
    with sync_playwright() as pw:
        executable=shutil.which('chromium') if args.engine=='chromium' else pw.webkit.executable_path
        browser=pw[args.engine].launch(executable_path=executable)
        for view in VIEWS:
            out=(args.out / str(view[0])) if args.out else None
            if out:out.mkdir(exist_ok=True)
            exercise(browser,args.root.resolve(),view,out)
        browser.close()
