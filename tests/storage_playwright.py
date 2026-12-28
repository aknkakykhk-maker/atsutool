"""Playwright regression tests for local inventory. Runs offline in isolated profiles."""
import argparse
import json
from itertools import count
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright, expect

HK = 'lmf_hiden_v1'
GROUPS = 'lmf_hiden_groups_v1'
DRAFT = 'lmf_hiden_draft'
BEFORE = 'lmf_transfer_slot'
URL = 'http://localhost/index.html'
ROOT = Path(__file__).resolve().parents[1]
VISIT = count()


def row(uid='a', name='ミント', group=''):
    item = dict(id=uid, n=name, pw='32165', sp=['ハム', 'ドラゴン', 'ピクシー'], ic=[''] * 3,
                m=[dict(n=n, nb=i+2, t=['ウィナーズ杯'], bm=[], ld=[])
                   for i, n in enumerate([name, 'シロ', 'アオ'])])
    if group:
        item['grp'] = group
    return item


def pack(*rows, groups=None):
    data = dict(app='lmf-aisho', v=1, units=rows)
    if groups is not None:
        data['groups'] = groups
    return json.dumps(data, ensure_ascii=False)


def write(page, key, value):
    if not isinstance(value, str):
        value = json.dumps(value, ensure_ascii=False)
    page.evaluate("([k,s])=>localStorage.setItem(k,s)", [key, value])


def raw(page, key):
    return page.evaluate('k=>localStorage.getItem(k)', key)


def read(page, key=HK):
    return json.loads(raw(page, key) or 'null')


def open_page(page, dest='list'):
    page.goto(f'{URL}?visit={next(VISIT)}#{dest}')
    expect(page.locator('#vhold')).to_be_visible()


def preview(page, code):
    page.fill('#htext', code)
    page.click('[data-himp]')
    expect(page.locator('#restorePreview')).to_be_visible()


def commit(page):
    page.click('[data-happly]')
    expect(page.locator('#hmsg')).to_contain_text('復元しました')


def select_edit(page, uid='a'):
    page.click(f'#hl [data-hopen="{uid}"]')
    page.click('#setf [data-hedit]')


def register(page, name):
    page.click('#hreg [data-hadd]')
    page.fill('#he_m0', name)


def set_quota(page, key):
    # A failed write throws before mutating localStorage, as on a full device.
    page.evaluate("""key=>{
      const original=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){
        if(k===key)throw new DOMException('full','QuotaExceededError');
        return original.call(this,k,v)
      };
      window.restoreStorage=()=>{Storage.prototype.setItem=original}
    }""", key)


def legacy(page):
    old = row()
    del old['ic'], old['sp'], old['pw']
    for member in old['m']:
        del member['bm'], member['ld']
    write(page, HK, [old])
    original = raw(page, HK)
    for dest in ['home', 'list', 'boss', 'reg']:
        page.goto(f'{URL}?visit={next(VISIT)}#{dest}')
        expect(page.locator('#saveError')).to_be_hidden()
        if dest == 'list':
            expect(page.locator('#hl [data-hopen="a"]')).to_be_visible()
        assert raw(page, HK) == original
    register(page, 'スズ')
    page.fill('#he_pw', '４２５３６')
    page.click('[data-hsave]')
    expect(page.locator('#hed')).to_be_hidden()
    assert read(page)[0]['pw'] == '42536' and read(page)[1] == old
    page.reload()
    select_edit(page)
    expect(page.locator('#he_pw')).to_have_value('')


def transfer(page):
    a = row(group='育成')
    a['sub'] = ['ライガー', 'レア等', 'ハム']
    a['m'][0].update(bm=[dict(n='キジン', s=5)], ld=[dict(n='皓白の先導者', s=2)],
                     fx=[dict(n='森林適性', s=4)], dc=[dict(k='大会', n='ウィナーズ杯', s=6)])
    a['m'][1]['mpw'] = '75201'
    write(page, HK, [a])
    write(page, GROUPS, ['育成', '空欄'])
    open_page(page, 'transfer')
    page.click('[data-hexp]')
    code = page.input_value('#hcode')
    assert json.loads(code)['units'] == [a] and set(json.loads(code)['groups']) == {'育成', '空欄'}
    with page.expect_download() as download:
        page.click('[data-hdl]')
    assert download.value.path().read_text() == code
    page.click('[data-tmode="import"]')
    page.set_input_files('#hfile', dict(name='old.json', mimeType='application/json', buffer=code.encode()))
    expect(page.locator('#restorePreview')).to_be_visible()
    expect(page.locator('[data-happly]')).to_be_disabled()
    page.click('[data-hcancelrestore]')
    preview(page, pack(row(name='改名'), row('b', 'ひまわり'), groups=['観賞']))
    expect(page.locator('#addInfo')).to_contain_text('同じ番号')
    commit(page)
    assert read(page) == [a, row('b', 'ひまわり')]
    assert set(read(page, GROUPS)) == {'育成', '空欄', '観賞'}
    preview(page, json.dumps([row('c', 'モモ')]))
    page.check('input[value="replace"]')
    expect(page.locator('#replaceInfo')).to_contain_text('一覧から消えるセット 2件')
    commit(page)
    assert read(page) == [row('c', 'モモ')]
    page.reload()
    page.click('[data-tmode="import"]')
    page.click('[data-hundo]')
    commit(page)
    assert read(page) == [a, row('b', 'ひまわり')]
    assert set(read(page, GROUPS)) == {'育成', '空欄', '観賞'}


def reject_invalid(page):
    write(page, HK, [row()])
    open_page(page, 'restore')
    original = raw(page, HK)
    cases = ['{', '{}', '[]', pack(row(), row()), pack(row(), groups=['a', 'a']),
             pack(dict(row(), sp=['不明種'])), pack(dict(row(), sub=['不明種'])),
             pack(dict(row(), ic=['invalid'])), pack(dict(row(), m=[])),
             pack(dict(row(), pw='12345678')), pack(dict(row(), id=''))]
    for invalid in [dict(nb=15), dict(t=['未対応']), dict(t=['ウィナーズ杯'] * 2),
                    dict(bm=[dict(n='キジン', s=-1)]), dict(dc=[dict(k='大会', n='ない大会', s=2)]),
                    dict(ld=[dict(n='なまえ', s='1')]), dict(fx=[dict(n='不明', s=4)])]:
        data = row()
        data['m'][0].update(invalid)
        cases.append(pack(data))
    for code in cases:
        page.fill('#htext', code)
        page.click('[data-himp]')
        assert not page.is_visible('#restorePreview'), code
        assert page.inner_text('#hmsg')
        assert raw(page, HK) == original and raw(page, BEFORE) is None
    broken = '[{"id":"bad","m":[]}]'
    write(page, HK, broken)
    open_page(page, 'reg')
    page.click('[data-safe-raw]')
    expect(page.locator('#saveError textarea')).to_have_value(broken)
    page.click('[data-safe-close]')
    register(page, '上書き防止')
    page.click('[data-hsave]')
    expect(page.locator('#saveError')).to_be_visible()
    assert raw(page, HK) == broken


def restore_race(page):
    write(page, HK, [row()])
    open_page(page, 'restore')
    other = page.context.new_page()
    open_page(other, 'list')
    for key, value in [(HK, [row(name='他画面')]), (GROUPS, ['追加']), (BEFORE, '別の復元')]:
        preview(page, pack(row('b', 'シロ')))
        write(other, key, value)
        before = [raw(other, k) for k in (HK, GROUPS, BEFORE)]
        page.click('[data-happly]')
        expect(page.locator('#hmsg')).to_contain_text('ほかの画面')
        assert [raw(page, k) for k in (HK, GROUPS, BEFORE)] == before


def quota(page):
    write(page, HK, [row(group='旧')])
    write(page, GROUPS, ['旧'])
    open_page(page, 'restore')
    preview(page, pack(row('b', 'シロ', '追加'), groups=['追加']))
    commit(page)
    previous = [raw(page, k) for k in (HK, GROUPS, BEFORE)]
    preview(page, pack(row('c', 'モモ', '新'), groups=['新']))
    page.check('input[value="replace"]')
    for key in [HK, GROUPS, BEFORE]:
        set_quota(page, key)
        page.click('[data-happly]')
        expect(page.locator('#hmsg')).to_contain_text('復元できませんでした')
        expect(page.locator('[data-happly]')).to_be_enabled()
        assert [raw(page, k) for k in (HK, GROUPS, BEFORE)] == previous
        page.evaluate('restoreStorage()')
    page.click('[data-hcancelrestore]')
    page.click('[data-hundo]')
    commit(page)
    assert read(page) == [row(group='旧')]
    set_quota(page, HK)
    register(page, '失敗分')
    page.click('[data-hsave]')
    expect(page.locator('#saveError')).to_contain_text('容量')
    assert read(page) == [row(group='旧')]
    expect(page.locator('#he_m0')).to_have_value('失敗分')
    page.evaluate("Object.defineProperty(navigator,'clipboard',{value:undefined})")
    page.click('[data-safe-copy]')
    expect(page.locator('#saveError textarea')).to_be_visible()
    assert json.loads(page.input_value('#saveError textarea'))['units'] == [row(group='旧')]
    page.click('[data-safe-close]')
    page.evaluate('restoreStorage()')
    page.click('[data-hsave]')
    expect(page.locator('#hed')).to_be_hidden()
    assert [unit['n'] for unit in read(page)] == ['失敗分', 'ミント']


def multitab(page):
    write(page, HK, [row()])
    open_page(page)
    other = page.context.new_page()
    open_page(other)
    select_edit(page)
    select_edit(other)
    page.fill('#he_pw', '10001')
    other.fill('#he_pw', '20002')
    other.click('[data-hsave]')
    expect(other.locator('#hed')).to_be_hidden()
    page.click('[data-hsave]')
    expect(page.locator('#saveError')).to_contain_text('別の画面')
    assert read(page)[0]['pw'] == '20002'
    expect(page.locator('#he_pw')).to_have_value('10001')
    page.click('[data-safe-close]')
    page.click('[data-hcancel]')
    open_page(page, 'reg')
    open_page(other, 'reg')
    register(page, 'すみれ')
    register(other, 'ミドリ')
    other.click('[data-hsave]')
    expect(other.locator('#hed')).to_be_hidden()
    page.click('[data-hsave]')
    expect(page.locator('#hed')).to_be_hidden()
    assert {u['n'] for u in read(page)} == {'すみれ', 'ミドリ', 'ミント'}
    open_page(page, 'reg')
    register(page, 'すみれ')
    page.click('[data-hsave]')
    expect(page.locator('[data-hsave]')).to_contain_text('別個体')
    assert len(read(page)) == 3
    page.click('[data-hsave]')
    expect(page.locator('#hed')).to_be_hidden()
    assert len({u['id'] for u in read(page)}) == 4


def draft(page):
    write(page, HK, [row()])
    write(page, DRAFT, dict(items=[], slots=[dict(pw='100', c=['a'])], bad=[]))
    open_page(page, 'reg')
    page.fill('[data-slotpw]', '12345')
    page.reload()
    expect(page.locator('[data-slotpw]')).to_have_value('12345')
    other = page.context.new_page()
    open_page(other, 'reg')
    other.fill('[data-slotpw]', '54321')
    other.wait_for_function("JSON.parse(localStorage.lmf_hiden_draft).slots[0].pw==='54321'")
    page.click('[data-rvslot][data-id="a"]')
    expect(page.locator('#saveError')).to_contain_text('別の画面で下書き')
    assert read(page)[0]['pw'] == '32165'
    assert read(page, DRAFT)['slots'][0]['pw'] == '54321'
    page.reload()
    page.click('[data-rvslot][data-id="a"]')
    page.wait_for_function("!localStorage.lmf_hiden_draft")
    assert read(page)[0]['pw'] == '54321'


def screenshot_restore(page):
    write(page, HK, [row()])
    open_page(page, 'restore')
    # Use a separate connection to check the actual image store, not the page cache.
    def image(action):
        return page.evaluate("""action=>new Promise((resolve,reject)=>{
          const r=indexedDB.open('lmf_shots',1);
          r.onsuccess=()=>{
            const db=r.result, tx=db.transaction('im','readwrite'), s=tx.objectStore('im');
            const req=action==='set'?s.put(['original'],'a:0'):action==='del'?s.delete('a:0'):s.get('a:0');
            tx.oncomplete=()=>{db.close();resolve(req.result||null)};
            tx.onabort=()=>reject(tx.error)
          };
          r.onerror=()=>reject(r.error)
        })""", action)

    image('set')
    preview(page, pack(row('b', 'モモ')))
    page.check('input[value="replace"]')
    commit(page)
    image('del')
    original = [raw(page, k) for k in (HK, GROUPS, BEFORE)]
    page.click('[data-hundo]')
    expect(page.locator('[data-happly]')).to_be_visible()
    page.evaluate("""()=>{
      const proto=IDBObjectStore.prototype, put=proto.put;
      proto.put=function(...args){
        if(this.name==='im')throw new DOMException('full','QuotaExceededError');
        return put.apply(this,args)
      };
      window.restoreImagesApi=()=>{proto.put=put}
    }""")
    page.click('[data-happly]')
    expect(page.locator('#hmsg')).to_contain_text('復元できませんでした')
    assert [raw(page, k) for k in (HK, GROUPS, BEFORE)] == original
    assert image('get') is None
    page.evaluate('restoreImagesApi()')
    commit(page)
    assert read(page) == [row()]
    assert image('get') == ['original']


def broken_settings(page):
    write(page, HK, [row()])
    for broken in ['{"foo":', 'null', '[]', '{"hd":{"a":{"ウィナーズ杯":42}}}']:
        write(page, 'lmf_aisho_v1', broken)
        open_page(page)
        expect(page.locator('#saveError')).to_contain_text('組み合わせと表示設定')
        page.click('[data-safe-raw]')
        expect(page.locator('#saveError textarea')).to_have_value(broken)
        assert raw(page, 'lmf_aisho_v1') == broken
        assert read(page) == [row()]


def full_storage(page):
    write(page, HK, [row()])
    open_page(page, 'reg')
    register(page, 'メモリ')
    # Fill only this ephemeral browser profile. No synthetic exception for this case.
    page.evaluate("""()=>{
      for(const n of [1048576,65536,4096,256,16]){
        let i=0;
        try{for(;i<32;i++)localStorage.setItem('pad-'+n+'-'+i,'x'.repeat(n))}
        catch(e){if(e.name!=='QuotaExceededError')throw e}
      }
    }""")
    page.click('[data-hsave]')
    expect(page.locator('#saveError')).to_contain_text('容量不足')
    expect(page.locator('#he_m0')).to_have_value('メモリ')
    assert read(page) == [row()]
    page.evaluate("Object.keys(localStorage).filter(k=>k.startsWith('pad-')).forEach(k=>localStorage.removeItem(k))")
    page.click('[data-safe-close]')
    page.click('[data-hsave]')
    expect(page.locator('#hed')).to_be_hidden()
    assert [r['n'] for r in read(page)] == ['メモリ', 'ミント']


def compact_draft(page):
    data = row()
    data.update(use=True, useT=True, op=True, mode='over', dup='a', choice='a')
    data['m'][0]['cuts'] = ['data:image/gif;base64,R0lGODlhAQABAAAAACw=']
    write(page, HK, [row()])
    write(page, DRAFT, dict(items=[data], slots=[dict(pw='100', c=['a'])], bad=[]))
    open_page(page, 'reg')
    page.evaluate("""()=>{
      const original=Storage.prototype.setItem;
      Storage.prototype.setItem=function(k,v){
        if(k==='lmf_hiden_draft'&&v.includes('data:image'))throw new DOMException('full','QuotaExceededError');
        return original.call(this,k,v)
      }
    }""")
    page.fill('[data-slotpw]', '54321')
    expect(page.locator('#saveError')).to_contain_text('確認画像')
    sample = read(page, DRAFT)
    assert sample['compact'] and sample['items'][0]['m'][0]['unk'] == 1
    assert sample['slots'][0]['pw'] == '54321'
    write(page, HK, [dict(row(), pw='95241')])
    page.reload()
    expect(page.locator('#hrev')).to_contain_text('容量不足')
    expect(page.locator('#hrev')).to_contain_text('別の画面で更新されました')
    expect(page.locator('[data-rvsave]')).to_be_disabled()
    assert read(page)[0]['pw'] == '95241'


def run(case, browser, root):
    ctx = browser.new_context(viewport={'width': 375, 'height': 812}, is_mobile=True, has_touch=True,
                              locale='ja-JP', permissions=[])
    errors = []
    ctx.on('page', lambda p: p.on('pageerror', lambda e: errors.append(str(e))))

    def serve(route):
        url = urlsplit(route.request.url)
        path = (root / url.path.lstrip('/')).resolve()
        if url.hostname != 'localhost' or not path.is_relative_to(root) or not path.is_file():
            return route.abort()
        route.fulfill(path=path)

    ctx.route('**/*', serve)
    ctx.set_default_timeout(6000)
    try:
        page = ctx.new_page()
        page.goto(URL)
        case(page)
        assert not errors, errors
        print('OK', case.__name__, flush=True)
    except Exception:
        print('FAIL', case.__name__, errors, flush=True)
        raise
    finally:
        ctx.close()


if __name__ == '__main__':
    cases = [legacy, transfer, reject_invalid, restore_race, quota, multitab, draft,
             screenshot_restore, broken_settings, full_storage, compact_draft]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--case', choices=[case.__name__ for case in cases])
    parser.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    args = parser.parse_args()
    with sync_playwright() as pw:
        browser = (pw.chromium.launch(executable_path=shutil.which('chromium'))
                   if args.engine == 'chromium' else pw.webkit.launch())
        for case in cases:
            if not args.case or args.case == case.__name__:
                run(case, browser, args.root.resolve())
        browser.close()
