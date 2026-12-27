"""Disagreements in two overlapping screen reads, tested in a fresh mobile profile."""
import argparse
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from mobile import ROOT, serve, WIDTHS


def candidate(detail, more):
    def member(n):
        return dict(n=n, raw=n, t=[], nb=0, ic='', fx=[], bm=[], ld=[], dc=[], unk=0)

    a = dict(n='そら', pw='12345', src='demo.png', op=True, ed=-1, use=True,
             detailAlerts=[], pendingDetail=[], m=[member(n) for n in ('そら', 'あさ', 'ゆき')],
             sp=['ドラゴン', 'ピクシー', 'ハム'], sub=['レア等'] * 3)
    if detail:
        a['sourceKind'] = 'detail'
    elif more:
        a.update(n='', pw='', op=False, partial=True, joinPending=True, use=False)
        a['m'][0] = dict(member(''), missing=True)
    n = 3 if more else 1
    g = a['m'][1] = member('よる' if more else 'あさ')
    g.update(t=['ウィナーズ杯'], nb=n,
             bm=[dict(n='キジン', s=n)], ld=[dict(n='皓白の先導者', s=n)],
             fx=[dict(n='森林適性', s=n)],
             dc=[dict(k='大会', n='ウィナーズ杯', s=n),
                 dict(k='ノーブル', n='高貴なる魔族' if more else '高貴なる幻霊', s=n)])
    if more:
        g['fx'].append(dict(n='砂漠適性', s=2))
    return a


def begin(p, url, detail, edited=False):
    a, b = [candidate(detail, more) for more in (False, True)]
    if edited:
        a['m'][1]['fx'][0]['sT'] = True
        a['m'][1]['edited'] = True
    p.goto(url)
    p.evaluate("""items => {
      // Two fictitious name bands to test the expanded source views, never used by OCR.
      for (const row of items) {
        const c = document.createElement('canvas'); c.width=360; c.height=48;
        const g = c.getContext('2d');
        g.fillStyle='#583012'; g.fillRect(0,0,360,48);g.fillStyle='white';
        g.font='bold 28px sans-serif';g.fillText(row.m[1].n,16,35);
        row.m[1].hi=c.toDataURL('image/jpeg',0.9);
      }
      localStorage.lmf_hiden_draft=JSON.stringify({items,t: Date.now(),slots:[],bad:[]})
    }""", [a, b])
    p.goto(url+'?fixture#reg')
    expect(p.locator('[data-rvsave]')).to_be_visible()


def ask(p, detail):
    if detail:
        target = '[data-djoinpick="1"]'
        if not p.locator(target).count():
            p.locator('[data-rvop="1"]').tap()
        if not p.locator(target).is_visible():
            p.locator('details:has('+target+') > summary').tap()
        p.locator(target).select_option('0')
        p.locator('[data-djoin="1"]').tap()
    else:
        p.locator('[data-join-target="1"]').select_option('0')
        p.locator('[data-join="1"][data-how=add]').tap()
    expect(p.locator('#joinReview')).to_be_visible()


def check_member(m):
    assert m['n'] == 'よる' and m['nb'] == 1, m
    assert [(e['n'], e['s']) for e in m['fx']] == [('森林適性', 1), ('砂漠適性', 2)], m
    assert m['bm'][0]['s'] == 3 and m['ld'][0]['s'] == 1, m
    assert sorted((e['n'],e['s']) for e in m['dc']) == [('ウィナーズ杯', 3), ('高貴なる幻霊', 1)], m


def test(p, url, width, detail, edited, out):
    begin(p, url, detail, edited)
    ask(p, detail)
    d = p.locator('#joinReview')
    save = d.locator('[type=submit]')
    expect(save).to_be_disabled()
    expect(d.locator('fieldset')).to_have_count(6)
    contents = 'JSON.parse(localStorage.lmf_hiden_draft).items.map(x=>[x.n,x.pw,x.m,x.sp,x.pendingDetail])'
    draft = p.evaluate(contents)
    d.locator('label').first.tap()
    for source in d.locator('details[data-join-image]').all():
        source.locator('summary').tap()
        expect(source.locator('img')).to_be_visible()
        assert source.locator('img').evaluate('async e=>{await e.decode(); return e.naturalWidth===360}')
        source.locator('summary').tap()
    d.locator('footer [data-join-close]').tap()
    expect(d).not_to_be_visible()
    assert p.evaluate(contents) == draft
    ask(p, detail)
    assert d.evaluate("f=>[f,...f.querySelectorAll('.cardBody,fieldset,span')].every(x=>x.scrollWidth<=x.clientWidth+1)")
    chosen = {'名前':1, 'ノーブル':0, '森林適性':0, 'ウィナーズ杯':1, 'キジン':1, '皓白の先導者':0}
    for field in d.locator('fieldset').all():
        label = field.locator('legend').inner_text()
        if label == '森林適性' and edited:
            expect(field.locator('input').first).to_be_checked()
            expect(field.locator('input').last).to_be_disabled()
        else:
            field.locator('label').nth(chosen[label]).tap()
        assert d.evaluate("""f=>{
            const rect=e=>e.getBoundingClientRect(),bounds=rect(f.closest('dialog'));
            return rect(f.querySelector('header')).top>=bounds.top &&
                   rect(f.querySelector('footer')).bottom<=bounds.bottom
        }"""), 'Only the choices should scroll'
    expect(save).to_be_enabled()
    if out and detail:
        out.mkdir(parents=True, exist_ok=True)
        d.locator('.cardBody').evaluate('e=>e.scrollTop=0')
        p.wait_for_timeout(400)  # Wait for touch feedback to fade on the guide still.
        p.screenshot(path=out / f'join-{width}.png')
    save.tap()
    p.wait_for_function('JSON.parse(localStorage.lmf_hiden_draft).items.length===1')
    p.reload()
    check_member(p.evaluate('JSON.parse(localStorage.lmf_hiden_draft).items[0].m[1]'))
    p.locator('[data-rvsave]').tap()
    p.wait_for_function('!!localStorage.lmf_hiden_v1')
    stored = p.evaluate('JSON.parse(localStorage.lmf_hiden_v1)')
    assert len(stored) == 1
    check_member(stored[0]['m'][1])
    print(width, 'detail' if detail else 'list', 'edited' if edited else 'raw', 'cancel, choose, reload, save passed')


def check_owner(p, url, width):
    """A continued screenshot stops before the next band, after two repeated and two new cards."""
    p.goto(url)
    tile = p.evaluate("""()=>{
        const c = document.createElement('canvas')
        c.width=150; c.height=61
        const ctx=c.getContext('2d')
        ctx.fillStyle='#dcd5bc';ctx.fillRect(0,0,150,61)
        ctx.fillStyle='#593b16';ctx.font='20px sans-serif';ctx.fillText('試験用',38,35)
        return c.toDataURL()
    }""")
    row = candidate(True, False)
    row.update(joined=1, carry=dict(role=1, total=5))
    rows = [('地形','森林適性',1), ('大会','ウィナーズ杯',1), ('大会','',1),
            ('ノラモン','モッチー',2), ('EXトレ','育成論',1)]
    row['pendingDetail'] = [dict(beforeBand=True, role=None, k=k, readTitle=n, s=v, guess=n, cut=tile)
                            for k,n,v in rows]
    for case in ['edited', 'wrong_star', 'untouched']:
        p.evaluate("""([s,test])=>{
            if(test==='edited')s.pendingDetail[0].edit={n:'火山適性',role:1,s:2,k:'地形'}
            if(test==='wrong_star')s.pendingDetail[0].s=3
            localStorage.lmf_hiden_draft=JSON.stringify({items:[s],t:Date.now(),slots:[],bad:[]})
        }""", [row, case])
        p.goto(url+'?'+case+'#reg')
        expect(p.locator('[data-detailcheck]')).to_have_count(5)
        panel = p.locator('[data-carry-box]')
        if case != 'untouched':
            expect(panel).to_have_count(0)
            continue
        panel.locator('summary').tap()
        expect(panel.locator('figure')).to_have_count(5)
        assert p.evaluate('document.documentElement.scrollWidth <= innerWidth')
        panel.locator('button').tap()
        p.wait_for_function("JSON.parse(localStorage.lmf_hiden_draft).items[0].pendingDetail.length===1")
        p.reload()
        expect(p.locator('[data-detailcheck]')).to_have_count(1)
        pending = p.evaluate('JSON.parse(localStorage.lmf_hiden_draft).items[0]')
        assert not pending.get('carry') and pending['pendingDetail'][0]['role'] == 1
        m = pending['m'][1]
        assert len(m['bm']) == 1 and len(m['fx']) == 1
        assert {(x['n'],x['s']) for x in m['dc']} == {
            ('ウィナーズ杯',1), ('高貴なる幻霊',1), ('モッチー',2), ('育成論',1)}
        print(width, 'owner, edited, conflicting stars, unconfirmed title passed')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--out', type=Path)
    ap.add_argument('--engine', default='chromium', choices=['chromium', 'webkit'])
    args = ap.parse_args()
    with sync_playwright() as pw:
        b = (pw.webkit.launch() if args.engine == 'webkit' else
             pw.chromium.launch(executable_path=shutil.which('chromium')))
        server, url = serve(ROOT)
        try:
            for w,h in WIDTHS.items():
                for detail in (True, False):
                    p = b.new_page(viewport={'width':w,'height':h}, locale='ja-JP', is_mobile=True, has_touch=True, device_scale_factor=2)
                    errors = []
                    p.on('pageerror', lambda e:errors.append(str(e)))
                    p.route('https://**', lambda route:route.abort())
                    try:
                        test(p, url, w, detail, w == 320, args.out)
                        if detail:
                            p.evaluate("localStorage.clear();sessionStorage.clear()")
                            check_owner(p, url, w)
                        assert not errors, errors
                    finally:
                        if errors:
                            print(errors)
                        p.close()
        finally:
            b.close()
            server.shutdown()
