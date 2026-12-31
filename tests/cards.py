"""Check card order, correction, owner moves and persisted values. No user data."""
from pathlib import Path
import argparse
import shutil
from playwright.sync_api import sync_playwright,expect
from recognition import ROOT,site,start
from score_rules import Rules


EXAMPLE="""()=>{
 const r=recHarness,ic=r.IC;
 const rows=[
   ['能力','命中',2],['地形','森林適性',3],['技','中距離技（青）',2],
   ['大会','ウィナーズ杯',2],['大会','M-1グランプリ',3],['大会','ワールドモンスターズ杯',1],
   ['大会','四大大会完全制覇',3],['ノラモン','ハム',2],['EXトレ','育成論',3],
   ['ノーブル','高貴なる幻霊',4]
 ].map(([k,n,s])=>({role:0,k,n,s})).concat([
   {role:1,k:'大会',n:'ウィナーズ杯',s:1},{role:2,k:'大会',n:'ウィナーズ杯',s:2},
   {role:1,k:'大会',n:'M-1グランプリ',s:1},{role:1,k:'能力',n:'命中',s:2}
 ]);
 const item=r.detailDraft({root:{n:'ひなた',pw:'47310',ic:ic.ハム},
    heads:[{role:1,n:'まろん',ic:ic.モッチー,pw:'28310'},{role:2,n:'あお',ic:ic.ライガー,pw:'34290'}]},rows,'sample.png');
 item.op=true;
 item.sp=['ハム','モッチー','ライガー'];
 r.setReview(item);
}"""


def run(page, width, out):
    rules=Rules.of(ROOT)
    page.set_viewport_size(dict(width=width,height={320:568,390:844,430:932}[width]))
    page.evaluate(EXAMPLE)
    panel=page.locator('.rvGallery').first
    cards=panel.locator('[data-rgcard]')
    dialog=page.locator('#readCard')
    def take(name,loc):
        if width==390 and out:
            out.mkdir(exist_ok=True,parents=True)
            if name in ('cards','card-grid'):
                page.set_viewport_size(dict(width=390,height=1680))
                loc.evaluate('el=>el.scrollIntoView({block:"center"})')
            loc.screenshot(path=out/(name+'.png'),animations='disabled')
            if name in ('cards','card-grid'):page.set_viewport_size(dict(width=390,height=844))
    def click(loc):
        loc.evaluate('el=>el.scrollIntoView({block:"center"})')
        loc.click()
    def choose(stars):
        dialog.locator('label').filter(has=page.locator(f'[name=star][value="{stars}"]')).click()
    def apply():
        dialog.locator('button[type=submit]').click()
    expect(cards).to_have_count(10)
    expect(page.locator('.hpShared strong')).to_have_text(['1種','1種','★4'])
    expect(page.locator('.hpCommonNote b')).to_have_text(f'片親の相性 ＋{rules.gain(1,1,4):g}')
    take('cards',panel)
    take('card-grid',panel.locator('.rgCardGrid').first)
    keys=cards.evaluate_all('a=>a.map(c=>c.dataset.rgkey)')
    click(cards.first)
    expect(dialog).to_be_visible()
    assert dialog.evaluate('d=>d.scrollWidth<=d.clientWidth&&d.getBoundingClientRect().bottom<=innerHeight')
    take('card-edit',dialog)
    dialog.locator('[name=pick]').select_option('回避')
    page.go_back()
    expect(dialog).not_to_be_visible()
    expect(cards.first).to_be_visible()
    expect(cards.first).to_have_attribute('data-rgkey','能力|命中')
    click(cards.first)
    dialog.locator('[name=pick]').select_option('回避')
    choose(5)
    apply()
    expect(dialog).not_to_be_visible()
    expect(cards.first).to_have_attribute('data-rgkey','能力|回避')
    expect(cards.first.locator('.rgS.pink')).to_have_count(2)
    assert cards.evaluate_all('a=>a.map(c=>c.dataset.rgkey)')[1:]==keys[1:]
    click(cards.nth(4))
    dialog.locator('[name=pick]').select_option('ウィナーズ杯')
    apply()
    expect(dialog.locator('[role=alert]')).to_have_text('この持ち主には同じ秘伝があります。元の画像を確認してください。')
    dialog.locator('[data-card-cancel]').click()
    click(cards.nth(4))
    dialog.locator('[name=who]').select_option('2')
    choose(2)
    apply()
    expect(cards.first).to_have_attribute('data-rgcard','0|2')
    assert '大会|M-1グランプリ' in cards.evaluate_all('a=>a.map(c=>c.dataset.rgkey)')
    click(panel.locator('[data-detailjump="0|0"]'))
    expect(cards).to_have_count(9)
    click(cards.last)
    choose(6)
    apply()
    expect(cards.last.locator('.rgS.pink')).to_have_count(3)
    page.wait_for_function("JSON.parse(localStorage.getItem('lmf_hiden_draft')||'null')?.items[0].m[0].nb===6")
    expect(page.locator('.hpCommonNote b')).to_have_text(f'片親の相性 ＋{rules.gain(1,1,6):g}')
    page.reload()
    start(page)
    expect(cards.first).to_have_attribute('data-rgkey','能力|回避')
    expect(cards).to_have_count(9)
    expect(cards.last.locator('.rgS.pink')).to_have_count(3)
    page.locator('[data-rvsave]').click()
    page.wait_for_function('recHarness.library().length===1')
    actual=page.evaluate("""()=>{const r=recHarness,u=r.library()[0],C=r.ucnt(u);
      return [C.III.length,C.II.length,C.nb,...u.m.map(x=>r.rgCards(x,C).map(t=>[t.k,t.n,t.s]))]}""")
    assert actual[:3]==[1,1,6] and ['能力','回避',5] in actual[3]
    assert ['ノーブル','高貴なる幻霊',6] in actual[3]
    assert ['大会','M-1グランプリ',2] in actual[5]
    assert not any(k[1]=='M-1グランプリ' for k in actual[3])
    print('order, names, duplicate, owner, ★, save, reload OK',width,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    with sync_playwright() as pw:
        b=pw.chromium.launch(executable_path=shutil.which('chromium'))
        for width in [390,320,430]:
            with site(b,ROOT) as page:
                run(page,width,args.out)
        b.close()
