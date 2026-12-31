"""Exercise candidate selection and the three independent calculators via public controls."""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from mobile import ROOT, WIDTHS, serve
from score_rules import Rules


def exercise(browser, url, width, out=None):
    engine = browser.browser_type.name
    p = browser.new_page(viewport={'width': width, 'height': WIDTHS[width]},
                         is_mobile=True, has_touch=True, locale='ja-JP')
    p.set_default_timeout(12000)
    errors = []
    p.on('pageerror', lambda error: errors.append(str(error)))
    loc = p.locator

    def tap(selector):
        loc(selector).first.tap()

    def state():
        return p.evaluate('JSON.parse(localStorage.lmf_aisho_v1)')

    def tab(name):
        tap(f'#nav [data-tab={name}]')
        expect(loc('#nav [aria-current=page]')).to_have_attribute('data-tab', name)

    def capture(label):
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth+1')
        if out:
            out.mkdir(parents=True, exist_ok=True)
            p.screenshot(path=out/f'{engine}-{width}-{label}.png')

    rules = Rules.of(ROOT)
    (best, family), (second, other) = rules.best('ドラゴン')[:2]
    p.goto(url+'#plan')
    tap('#lc [data-c=ドラゴン]')
    before = state()
    tap('#actb [data-opt]')
    rows = loc('#comboDialog [data-combo-pick]')
    expect(rows).to_have_count(10)
    expect(loc('#comboCount')).to_have_value('10')
    expect(rows.first.locator('.comboScore strong')).to_have_text(f'{best:g}{rules.mark("j2", best)}')
    expect(rows.first.locator('.comboMember b')).to_have_text(list(family))
    capture('list')
    tap('[data-combo-close]')
    assert state() == before
    tap('#actb [data-opt]')
    for sort, count in [('left', 5), ('right', 20), ('pp', 30), ('total', 10)]:
        loc('#comboCount').select_option(str(count))
        loc('#comboSort').select_option(sort)
        expect(rows).to_have_count(count)
        assert loc('#comboRows').evaluate('el=>el.scrollWidth<=el.clientWidth+1')
        # The two sides each show three full names and equally sized faces, even for duplicates.
        assert rows.evaluate_all("""rs => rs.every(row=>{
          const members=[...row.querySelectorAll('.comboMember')];
          const roles=['親①','祖父','祖母','親②','祖父','祖母'];
          const sizes=new Set();
          return members.length===6 && members.every((m,i)=>{
            const icon=m.querySelector('img.pi'), name=m.querySelector('b');
            const box=m.closest('.comboSide').getBoundingClientRect();
            sizes.add([icon.width,icon.height,getComputedStyle(name).fontSize].join('/'));
            return icon.width>=19 && icon.naturalWidth>0 && sizes.size===1 &&
              m.querySelector('small').textContent===roles[i] && name.textContent &&
              name.getClientRects().length===1 && name.getBoundingClientRect().right<=box.right &&
              icon.getBoundingClientRect().left>=box.left;
          })
        })"""), (engine,width,sort)
        families = rows.evaluate_all("""rs => rs.map(row =>
          [...row.querySelectorAll('.comboSide')].map(s=>s.querySelector('b').textContent).sort().join('/'))""")
        assert len(set(families)) == count
        scores = rows.evaluate_all("""(rs, total) => rs.map(row=>{
          const e=row.querySelector('.comboScore');
          return total ? parseFloat(e.querySelector('strong').textContent) : +e.lastChild.textContent.split(' ').at(-1)
        })""", sort == 'total')
        assert scores == sorted(scores, reverse=True)
    assert state() == before
    selected = rows.nth(1).locator('.comboMember b').all_text_contents()
    rows.nth(1).locator('.comboMember img').last.tap()
    result = loc('#res .agNowBadge strong')
    expect(result).to_have_text(f'{second:g}')
    chosen = state()
    assert {chosen['p1'], chosen['p2']} == {other[0], other[3]}
    assert selected == [chosen[k] for k in ('p1','g1','g2','p2','g3','g4')]
    capture('chosen')
    tap('[data-result-back]')
    rows.first.tap()
    expect(result).to_have_text(f'{best:g}')
    tap("#res .aqAll summary")
    loc('#res [data-affnum=a3]').select_option('1')
    expect(result).to_have_text(f'{best + rules.three:g}')
    # A V12h plan had no per-tab snapshots. Keep the plan on migration.
    p.evaluate('''()=>{
        const data=JSON.parse(localStorage.lmf_aisho_v1);
        delete data.calcPages; delete data.calcArea; delete data.comboReturn;
        localStorage.lmf_aisho_v1=JSON.stringify(data)
    }''')
    p.reload()
    expect(result).to_have_text(f'{best + rules.three:g}')
    tab('rev')
    assert not any(state()['lk'].values()) and not float(state()['a3'])
    capture('empty')
    tap('#l1 [data-n=ハム]')
    locks = state()['lk']
    tap('#actb [data-step="2"]')
    search = loc('#pick [data-aff-find]')
    search.fill('ごーれむ')
    child = loc('#rvkw [data-rvc=ゴーレム]')
    score = child.locator('.scoreLine').evaluate('e=>e.firstChild.textContent')
    child.tap()
    expect(result).to_have_text(score)
    expect(loc('#nav [aria-current=page]')).to_have_attribute('data-tab', 'rev')
    capture('reverse')
    p.reload()
    expect(result).to_have_text(score)
    tap('[data-result-back]')
    expect(search).to_have_value('ごーれむ')
    assert state()['lk'] == locks and state()['p1'] == 'ハム'
    tap('#ph [data-aff-clear]')
    last = loc('#rvkw [data-rvc]').last
    last.scroll_into_view_if_needed()
    old_y = last.bounding_box()['y']
    last.tap()
    tap('[data-result-back]')
    assert abs(last.bounding_box()['y']-old_y) < 2, (old_y,last.bounding_box())
    tab('ref')
    assert not float(state()['a3']) and not any(state()['lk'].values())
    tap('[data-kin-slot=g1][data-kin-name=ガリ]')
    value = loc('#kinSum strong').inner_text()
    tap('[data-kin-apply]')
    expect(result).to_have_text(value)
    tap('#affResultUndo button')
    tab('plan')
    expect(result).to_have_text(f'{best + rules.three:g}')
    tab('rev')
    assert state()['lk'] == locks and state()['p1'] == 'ハム'
    tab('ref')
    expect(loc('#kinSum strong')).to_have_text(value)
    assert not errors, errors
    p.close()
    print(f'PASS {engine} {width} list, sort, pick, reverse, return, independent tabs, reload, apply and undo')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path)
    parser.add_argument('--url')
    parser.add_argument('--width', type=int, choices=WIDTHS)
    parser.add_argument('--engine', choices=['chromium','webkit'])
    args = parser.parse_args()
    server, url = (None,args.url) if args.url else serve(ROOT)
    with sync_playwright() as pw:
        for name in ([args.engine] if args.engine else ['chromium','webkit']):
            b = getattr(pw,name).launch(executable_path=shutil.which('chromium') if name=='chromium' else None)
            for w in ([args.width] if args.width else WIDTHS):
                exercise(b,url,w,args.out)
            b.close()
    if server:
        server.shutdown()
