"""狭い画面で、字と数字が重ならない・縦に割れないかを見る。

共通秘伝とノーブルの行、候補一覧の長い名前、早引き表の小さい家系図、手持ちの見出しと並べ替え。
python tests/narrow_labels.py [--out 空のフォルダー]
"""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from mobile import ROOT, sample, serve

SIZES = {320: 568, 360: 740, 375: 667, 390: 844, 430: 932}
# 片側ずつの共通Ⅲ・共通Ⅱと、6体の★。小数や3けたの数も出す。
COUNTS = [
    dict(a3=3, a2=2, b3=2, b2=1, an0=3, an1=2, an2=4, bn0=5, bn1=1),
    dict(a3=9, a2=6, b3=8, b2=7, an0=6, an1=6, an2=6, bn0=6, bn1=6, bn2=5),
    dict(a3=1, a2=0, b3=0, b2=0, an0=4),
]
# 字の並ぶ所どうしが重ならず、どれも1行で、枠の中に入っている。
ROW = """row => {
 const parts=[...row.querySelectorAll('strong,.bdDetail span,.bdTotal')].filter(e=>e.getClientRects().length&&e.textContent);
 const edge=row.getBoundingClientRect(),bad=[];
 const box=e=>{const r=document.createRange();r.selectNodeContents(e);return r.getBoundingClientRect()};
 parts.forEach((e,i)=>{
  const a=box(e);
  if(a.left<edge.left||a.right>edge.right||a.top<edge.top||a.bottom>edge.bottom)bad.push('はみ出す '+e.textContent);
  for(const f of parts.slice(i+1)){
   const b=box(f);
   if(e.contains(f)||f.contains(e))continue;
   if(a.left<b.right-1&&b.left<a.right-1&&a.top<b.bottom-3&&b.top<a.bottom-3)bad.push(e.textContent+' と '+f.textContent)
  }
 });
 return bad
}"""


def check(browser, url, width, out):
    p = browser.new_page(viewport=dict(width=width, height=SIZES[width]), is_mobile=True, has_touch=True,
                         reduced_motion='reduce', locale='ja-JP', device_scale_factor=2)
    p.set_default_timeout(6000)
    errors, tag = [], f'{browser.browser_type.name}-{width}'
    p.on('pageerror', lambda e: errors.append(str(e)))
    loc = p.locator

    def shot(name):
        if out:
            out.mkdir(parents=True, exist_ok=True)
            p.screenshot(path=out/f'{tag}-{name}.png')

    bad = []
    for i, counts in enumerate(COUNTS):
        for tab in ('rev', 'plan'):
            p.goto(url + f'?clear={i}-{tab}#home')
            p.evaluate("""([c,first])=>{localStorage.clear();localStorage.lmf_aisho_v1=JSON.stringify(
                {...c,...first,countMode:{a:'input',b:'input'}})}""",
                       [counts, {'c': 'ドラゴン', 'step': 2} if tab == 'plan' else {'p1': 'モッチー', 'lk': {'p1': True}}])
            # 印だけを変えると画面が読み直されず、前の画面を測ってしまう。
            p.goto(url + f'?run={i}-{tab}#{tab}')
            loc('#hd [data-step="2"]').first.tap()
            row = loc('#ph .bonusDoor').first
            row.wait_for()
            assert ('親から逆引き' in loc('#hd').inner_text()) == (tab == 'rev'), (tag, tab)
            assert row.locator('.bdDetail span').count(), (tag, tab, i, row.inner_text())
            shot(f'bonus-{tab}-{i}')
            bad += [(tag, tab, i, x) for x in row.evaluate(ROW)]

    # 候補一覧。いちばん長い6文字の名前も1行で出る。
    p.goto(url + '?combo=1#plan')
    p.evaluate('localStorage.clear()')
    p.goto(url + '?combo=2#plan')
    loc('#lc [data-c=ザン]').tap()
    loc('#actb [data-opt]').tap()
    loc('#comboCount').select_option('30')
    names = loc('#comboRows .comboMember b')
    long = names.evaluate_all("es=>es.filter(e=>e.textContent.length>=6).map(e=>[e.textContent,e.getClientRects().length])")
    assert long, tag
    shot('combo')
    bad += [(tag, '候補一覧', n) for n, lines in long if lines != 1]
    loc('[data-combo-close]').tap()

    # 早引き表の上にある小さい家系図。
    p.goto(url + '?kin=1#ref')
    faces = loc('#kinMini .kinMiniFace')
    expect(faces).to_have_count(6)
    shot('kin')
    bad += [(tag, '家系図', x) for x in faces.evaluate_all("""es=>es.filter(e=>{
        const r=document.createRange();r.selectNode(e.firstChild);
        const box=e.getBoundingClientRect(),icon=e.querySelector('.ic').getBoundingClientRect();
        return r.getClientRects().length!==1||icon.width<16||icon.left<box.left-1||icon.right>box.right+1
    }).map(e=>e.title)""")]

    # 手持ちの見出し。件数とリセットの間を空ける。
    p.evaluate('v=>localStorage.lmf_hiden_v1=JSON.stringify(v)', sample(29))
    p.goto(url + '?hold=1#list')
    loc('#hl [data-hopen]').first.wait_for()
    shot('hold')
    gap = p.evaluate("""()=>{
        const h=document.querySelector('.holdHeading'),n=h.querySelector('h1 small'),r=h.querySelector('.resetOpen svg');
        return n.getClientRects().length?r.getBoundingClientRect().left-n.getBoundingClientRect().right:99
    }""")
    if gap < 4:
        bad.append((tag, '手持ちの見出し', gap))
    # 並べ替えの向き。矢印と前後の字の間が詰まらない。
    loc('#hsob').tap()
    loc('#hsdb').wait_for()
    shot('sort')
    gaps = loc('#hsdb').evaluate('''e=>{
        const box=n=>{const r=document.createRange();r.selectNode(n);return r.getBoundingClientRect()};
        const [a,b,c]=[...e.childNodes].map(box),edge=e.getBoundingClientRect();
        return [b.left-a.right,c.left-b.right,a.left-edge.left,edge.right-c.right]
    }''')
    if min(gaps) < 0:
        bad.append((tag, '並べ替えの向き', gaps))
    assert p.evaluate('document.documentElement.scrollWidth<=innerWidth+1'), tag
    assert not errors, errors
    p.close()
    print(tag, 'OK' if not bad else bad, flush=True)
    return bad


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--engine', choices=['chromium', 'webkit'])
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    server, url = serve(args.root)
    try:
        with sync_playwright() as pw:
            found = []
            for name in [args.engine] if args.engine else ['chromium', 'webkit']:
                browser = pw[name].launch(executable_path=shutil.which(name) if name == 'chromium' else None)
                for width in SIZES:
                    found += check(browser, url, width, args.out)
                browser.close()
        assert not found, found
    finally:
        server.shutdown()
        server.server_close()
