"""Select power-up effects alone, by role and by shared tournament class on mobile."""
import argparse
import json
import re
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from mobile import ROOT, WIDTHS, sample, serve


def check(width,browser,url,out):
    page=browser.new_page(viewport={'width':width,'height':WIDTHS[width]},is_mobile=True,
                          locale='ja-JP',has_touch=True,device_scale_factor=2)
    page.set_default_timeout(4500)
    errors=[]
    page.on('pageerror',lambda e: errors.append(str(e)))
    page.goto(url)
    l=page.locator
    data=sample(4)
    tour='グレイテスト4'
    for i,entries in enumerate([[[tour],[tour],[]],[[],[],[tour]],
                              [['四大大会完全制覇']]*3,[['ガブリエル記念'],[],[]]]):
        for j,t in enumerate(entries):
            data[i]['m'][j]['t']=t
    data[0]['m'][0]['dc']=[dict(k='大会',n=tour,s=3)]
    raw=json.dumps(data,ensure_ascii=False)
    page.evaluate("s=>localStorage.lmf_hiden_v1=s",raw)
    page.goto(url+'?test=effects#list')
    def tap(key):
        el=l(key).first
        el.evaluate('el=>el.scrollIntoView({block:"center",behavior:"instant"})')
        el.tap()
    def capture(name):
        assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
        if width==390 and out:
            out.mkdir(parents=True,exist_ok=True)
            page.wait_for_timeout(300)
            page.screenshot(path=out/f'{name}.png',animations='disabled')
    tap('#hfb')
    picker=l('#hfs [data-uxselect=effect]')
    picker.select_option('命中')
    expect(l('#hfg')).to_have_text('3セットを見る')
    assert l('#hfs .effectPick select').evaluate('e=>e.scrollWidth<=e.clientWidth+1')
    l('#hfs .effectPick').evaluate('e=>e.scrollIntoView({block:"center",behavior:"instant"})')
    capture('effect-filter')
    tap('#hfs [data-uxfilter=shared][data-v=II]')
    expect(l('#hfg')).to_have_text('1セットを見る')
    tap('#hfs [data-hfs=gm]')
    expect(l('#hfg')).to_have_text('0セットを見る')
    tap('#hfs [data-hfs=any]')
    tap('#hfg')
    expect(l('#hl [data-hopen]')).to_have_count(1)
    expect(l('#hl')).to_contain_text(tour+' ★3（命中＋8）')
    expect(l('#hl')).to_contain_text('★1〜3で＋3 / ＋5 / ＋8')
    capture('effect-result')
    tap('#hl [data-hopen]')
    tap('#hsd [data-hlight="t:グレイテスト4"]')
    expect(l('#hsd .tourEffect')).to_contain_text('命中')
    expect(l('#hsd .tourEffect a')).to_have_attribute('rel','noopener noreferrer')
    capture('effect-detail')
    tap('#sh_set .shx')
    tap('#hcnt [data-hfc]')
    tap('#hfb')
    expect(picker).to_have_value('')
    picker.select_option('全ステータス')
    expect(l('#hfg')).to_have_text('1セットを見る')
    picker.select_option('ひらめき')
    expect(l('#hfg')).to_have_text('1セットを見る')
    tap('#hfg')
    expect(l('#hl')).to_contain_text('ガブリエル記念（ひらめきLv上昇）')
    tap('#hcnt [data-hfc]')
    expect(l('#hl [data-hopen]')).to_have_count(4)
    assert raw==page.evaluate('localStorage.lmf_hiden_v1')
    assert not errors, errors
    page.close()
    print('PASS tournament effects, star levels, role, shared class, untouched records',width,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--engine',choices=['chromium','webkit'],default='chromium')
    args=parser.parse_args()
    html=(ROOT/'index.html').read_text()
    effects=json.loads(re.search(r'const tournamentEffects=(.*?);', html)[1])
    assert len(effects)==69 and sum(map(bool,effects.values()))==33
    server,url=serve(ROOT)
    with sync_playwright() as pw:
        browser=pw.webkit.launch() if args.engine=='webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        for w in WIDTHS:
            check(w,browser,url,args.out)
        browser.close()
    server.shutdown()
