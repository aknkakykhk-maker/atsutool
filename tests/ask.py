"""迷った札を1回で直す画面と、直した内容を覚える仕組み。画像は全部この場で描いた作り物。

python tests/ask.py --width 390 [--engine webkit] [--screens 出力先]
"""
import argparse
import json
import shutil
from pathlib import Path

from playwright.sync_api import expect, sync_playwright
from recognition import HARNESS, ROOT, site

# 詳細の「伝授」に似せた、3体と9枚の札。題字と★の並びだけを差し替えられる。
SHEET = r'''async (o)=>{
 const cv=document.createElement('canvas');cv.width=710;cv.height=1290;const g=cv.getContext('2d');
 const R=(x,y,w,h,c)=>{g.fillStyle=c;g.fillRect(x,y,w,h)};
 const T=(t,x,y,s,c='#fff',a='left')=>{g.font='bold '+s+'px "Noto Sans CJK JP",sans-serif';g.fillStyle=c;g.textAlign=a;g.textBaseline='middle';g.fillText(t,x,y)};
 const paper={能力:['#cde4ff','#38a7ea'],技:['#fa9fa6','#fe6154'],適性:['#baee87','#3aba35'],ノラモン:['#ffeaa0','#ffa309'],大会:['#dedede','#aaaaaa'],モン種:['#cf99ff','#a551ee']};
 const card=(i,y,[k,n,p])=>{
  const x=[35,242,448][i];R(x,y,198,74,paper[k][0]);
  g.fillStyle=paper[k][1];g.beginPath();g.moveTo(x+1,y+1);g.lineTo(x+59,y+1);g.lineTo(x+1,y+36);g.closePath();g.fill();
  g.save();g.translate(x+10,y+23);g.rotate(-.5);T('秘伝',0,0,10);g.restore();
  T(n,x+99+(o.dx||0),y+35,18,'#57320f','center');
  [...p].forEach((c,j)=>{const cx=x+99+25*(j-1),cy=y+69;g.fillStyle={p:'#f759a7',g:'#ffc627',s:'#cfcfcf'}[c];g.beginPath();
   for(let q=0;q<10;q++){const r=q%2?6:12,a=q*Math.PI/5;g.lineTo(cx+r*Math.sin(a),cy-r*Math.cos(a))}g.closePath();g.fill()})
 };
 R(0,0,710,1290,'#fefbda');R(0,15,710,58,'#695b44');T('モンスター詳細',355,42,26,'#fff','center');
 R(30,96,220,39,'#593110');T(o.name||'ライガー',50,113,22);R(93,403,159,49,'#211f1a');T(o.power||'47,892',170,423,27,'#fff','center');
 ['技','能力','伝授','育成情報'].forEach((t,i)=>{R(29+170*i,471,148,49,i===2?'#f99b22':'#fff0c8');T(t,103+170*i,493,19,'#57320f','center')});
 R(30,545,274,3,'#593110');R(375,545,277,3,'#593110');T('秘伝',343,544,21,'#593110','center');
 o.cards.slice(0,3).forEach((c,i)=>card(i,575,c));
 [['カエデ','29164',705],['ミズキ','31552',880]].forEach(([n,p,y],r)=>{R(80,y,570,30,'#593110');T((r+1)+'体目',92,y+13,17);T(n,166,y+13,19);R(29,y+31,51,14,'#201d18');T(p,54,y+37,10,'#fff','center');
  o.cards.slice(3+3*r,6+3*r).forEach((c,i)=>card(i,y+57,c))});
 const out=document.createElement('canvas'),z=o.zoom||1;out.width=Math.round(710*z);out.height=Math.round(1290*z);const q=out.getContext('2d');q.imageSmoothingQuality='high';q.drawImage(cv,0,0,out.width,out.height);
 return out.toDataURL(o.jpeg?'image/jpeg':'image/png',o.jpeg||1).split(',')[1]
}'''
SURE = [['能力', '命中', 'ggs'], ['適性', '砂漠適性', 'ggg'], ['技', '近距離技（赤）', 'gss'],
        ['能力', '回避', 'ggs'], ['適性', '火山適性', 'ggs'], ['能力', 'ちから', 'ggg'],
        ['能力', 'ライフ', 'gss'], ['適性', '遠距離適性', 'ggs'], ['能力', '丈夫さ', 'ggs']]
# 辞書に無い1字違いの題字。読む側が決めてはいけない札で、本人が候補から選ぶ場面を作る。
HARD = {2: ['ノラモン', 'スナイブ', 'ggs'], 4: ['適性', '火山属性', 'ggg'], 8: ['ノラモン', 'サンドコーレム', 'gss']}
STATE = '''()=>{const s=recHarness.review()?.items[0];return s&&{left:s.pendingDetail.map(p=>[p.role,p.k,p.s,p.learned||'']),
 cards:s.m.flatMap((m,i)=>recHarness.rgCards(m,{II:[],III:[]}).map(c=>[i,c.k,c.n,c.s])),learned:s.learned||[]}}'''


def cards(change=()):
    out = [list(c) for c in SURE]
    for i, c in dict(change).items():
        out[i] = c
    return out


def upload(page, **o):
    import base64
    data = base64.b64decode(page.evaluate(SHEET, o))
    page.evaluate('()=>{recHarness.reset();location.hash="reg"}')
    page.locator('#hshot').set_input_files(dict(name='photo.' + ('jpg' if o.get('jpeg') else 'png'), mimeType='image/jpeg' if o.get('jpeg') else 'image/png', buffer=data))
    page.wait_for_function('recHarness.review()?.busy===false', timeout=60000)
    page.wait_for_timeout(120)
    return page.evaluate(STATE)


def fits(page, width):
    """候補が指で押せる大きさで、切り抜きと一緒に最初の画面に入る。字の切れとはみ出しが無い。"""
    got = page.evaluate('''()=>{const r=e=>e.getBoundingClientRect(),box=document.querySelector('[data-ask]'),foot=r(document.querySelector('#hrev .rvf')).top;
      const B=[...box.querySelectorAll('button')],cut=r(box.querySelector('.askCut')),P=[...box.querySelectorAll('.askPick')];
      return {wide:document.documentElement.scrollWidth-innerWidth,small:B.filter(b=>r(b).height<42||r(b).width<42).length,
       clip:B.filter(b=>b.scrollWidth>b.clientWidth+1).map(b=>b.textContent),
       over:P.filter(b=>{const n=b.querySelector('.rgCardName'),q=document.createRange();q.selectNodeContents(n);const t=q.getBoundingClientRect(),s=r(b.querySelector('.rgStars')||b);return t.left<r(b).left||t.right>r(b).right||(b.querySelector('.rgStars')&&t.bottom>s.top+5)}).map(b=>b.textContent),
       cut:cut.width,top:cut.top,last:P.length?r(P.at(-1)).bottom:0,foot,picks:P.map(b=>b.dataset.askname),same:new Set(P.map(b=>Math.round(r(b).width))).size}}''')
    assert got['wide'] <= 0 and not got['small'] and not got['clip'] and not got['over'], (width, got)
    assert 2 <= len(got['picks']) <= 4 and got['same'] == 1 and got['cut'] >= 170, (width, got)
    if page.viewport_size['height'] > 700:
        assert got['top'] > 0 and got['last'] <= got['foot'], (width, got)
    return got['picks']


def flow(page, width, shot):
    full = upload(page, cards=cards())
    assert not full['left'] and len(full['cards']) == 9, full
    assert not page.locator('[data-ask]').count()
    # 1) 迷った3枚。切り抜きと候補が並び、1回押すと入る。
    first = upload(page, cards=cards(HARD))
    assert [x[:3] for x in first['left']] == [[0, 'ノラモン', 2], [1, '間合い', 3], [2, 'ノラモン', 1]] or \
           [x[:3] for x in first['left']] == [[0, 'ノラモン', 2], [1, '地形', 3], [2, 'ノラモン', 1]], first
    assert not any(n in ('スナイプ', 'サンドゴーレム') for _, _, n, _ in first['cards']), first
    expect(page.locator('.qiTitle h2')).to_have_text('未確認の秘伝が3件あります')
    page.evaluate('scrollTo(0,0)')
    shot('ask-1')
    picks = fits(page, width)
    assert 'スナイプ' in picks, picks
    page.locator('[data-askname="スナイプ"]').tap()
    row = page.evaluate(STATE)
    assert [0, 'ノラモン', 'スナイプ', 2] in row['cards'] and len(row['left']) == 2, row
    # 2) 元に戻す。札も、覚えた内容も戻る。
    page.locator('#toast [data-toast]').tap()
    back = page.evaluate(STATE)
    assert len(back['left']) == 3 and back['cards'] == first['cards'], back
    assert page.evaluate("localStorage.getItem('lmf_reads_v1')") is None
    page.locator('[data-askname="スナイプ"]').tap()
    assert '火山適性' in fits(page, width)
    shot('ask-2')
    # 3) 使わない。これも戻せる。
    page.locator('[data-askskip]').tap()
    assert len(page.evaluate(STATE)['left']) == 1
    page.locator('#toast [data-toast]').tap()
    assert len(page.evaluate(STATE)['left']) == 2
    page.locator('[data-askname="火山適性"]').tap()
    # 4) 候補に無い時は、名前の一部で探す。辞書に無い名前もそのまま入れられる。
    page.locator('[data-askfind]').tap()
    page.locator('[data-askq]').fill('さんど')
    page.locator('[data-askq]').fill('サンド')
    expect(page.locator('.askFound [data-askname="サンドゴーレム"]')).to_be_visible()
    shot('ask-find')
    page.locator('[data-askq]').fill('サンドコーレム')
    page.locator('.askFound .askNew').tap()
    done = page.evaluate(STATE)
    assert not done['left'] and len(done['cards']) == 9, done
    for want in ([0, 'ノラモン', 'スナイプ', 2], [1, '地形', '火山適性', 3], [2, 'ノラモン', 'サンドコーレム', 1]):
        assert want in done['cards'], done
    assert not page.locator('[data-ask]').count()
    # 5) 登録した手持ちに、覚えるための値は混ざらない。
    page.locator('[data-quick-save]').first.tap()
    page.wait_for_function('recHarness.library().length===1')
    expect(page.locator('[data-read-undo]')).to_be_visible()
    assert not page.evaluate('recHarness.review()||localStorage.getItem("lmf_hiden_draft")'), '登録の完了後も下書きが残っています'
    saved = page.evaluate("localStorage.getItem('lmf_hiden_v1')")
    reads = json.loads(page.evaluate("localStorage.getItem('lmf_reads_v1')"))
    assert 'スナイプ' in saved and '"pk"' not in saved and '"print"' not in saved and '"p":' not in saved
    assert sorted(e['n'] for e in reads) == ['サンドコーレム', 'スナイプ', '火山適性'] and all(set(e) == {'k', 'n', 'p'} for e in reads), reads
    # 6) 同じ見た目の札を、別の画像で読む。もう聞かない。圧縮や大きさが違う画像では、もう一度聞くのは良いが、違う名前には決めない。
    want = [[0, 'ノラモン', 'スナイプ', 2], [1, '地形', '火山適性', 3], [2, 'ノラモン', 'サンドコーレム', 1]]
    again = upload(page, name='モッチー', power='51,230', cards=cards(HARD))
    assert not again['left'] and sorted(again['learned']) == ['サンドコーレム', 'スナイプ', '火山適性'], again
    assert all(w in again['cards'] for w in want), again
    expect(page.locator('.qiLearned')).to_contain_text('スナイプ')
    shot('ask-learned')
    for o in (dict(jpeg=.92), dict(jpeg=.8), dict(zoom=1.2, jpeg=.95)):
        soft = upload(page, name='モッチー', power='51,230', cards=cards(HARD), **o)
        assert not any(c[2] in ('スナイブ', 'サンドゴーレム') for c in soft['cards']), (o, soft)
        assert all(w in soft['cards'] or [w[0], w[1], w[3]] in [x[:3] for x in soft['left']] for w in want), (o, soft)
    # 7) 似ているだけの別の札は、覚えた名前に決めない。
    for i, near in ((2, 'スナイフ'), (4, '火山属住'), (8, 'サントコーレム')):
        other = {**HARD, i: [HARD[i][0], near, HARD[i][2]]}
        row = upload(page, name='モッチー', power='51,230', cards=cards(other))
        assert len(row['left']) == 1 and row['left'][0][0] == i // 3, (near, row)
        shot('ask-near-' + str(i))
    # 8) 札を押して名前を直した時も覚える。
    row = upload(page, name='ピクシー', power='61,230', cards=cards())
    assert [2, '能力', 'ライフ', 1] in row['cards'], row
    page.locator('[data-qcards="2"]').tap()
    page.locator('[data-rgkey="能力|ライフ"]').tap()
    page.locator('#readCard select[name=pick]').select_option('命中')
    page.locator('#readCard button[type=submit]').tap()
    page.wait_for_timeout(80)
    row = upload(page, name='ピクシー', power='61,230', cards=cards(), jpeg=.85)
    assert [2, '能力', '命中', 1] in row['cards'] and [2, '能力', 'ライフ', 1] not in row['cards'], row
    # 9) 呼び名の読み違いも覚える。好きな名前への付け替えは覚えない。
    def rename(sheet, name):
        upload(page, name=sheet, power='71,230', cards=cards())
        page.locator('[data-qi-name="0"]').first.tap()
        page.locator('[data-qinput="0"]').fill(name)
        page.locator('[data-qdone="0"]').tap()
        other = page.locator('.qiNew summary')
        if other.count():
            other.tap()
        page.locator('[data-quick-save]').first.tap()
        page.wait_for_function('n=>recHarness.library().some(u=>u.m[0].n===n)', arg=name)
        expect(page.locator('[data-read-undo]')).to_be_visible()
        assert not page.evaluate('recHarness.review()||localStorage.getItem("lmf_hiden_draft")'), '登録の完了後も下書きが残っています'
        upload(page, name=sheet, power='72,230', cards=cards(), jpeg=.9)
        return page.evaluate('()=>recHarness.review().items[0].m[0].n')
    assert rename('ドラゴン', 'ドラコン') == 'ドラコン'
    assert rename('ゴーレム', '守りのゴーレム') == 'ゴーレム'
    saved = page.evaluate("localStorage.getItem('lmf_hiden_v1')")
    # 10) 覚えた読み方は、見て消せる。手持ちには触らない。
    page.evaluate('()=>{recHarness.reset();location.hash="list"}')
    page.reload()
    page.wait_for_function('window.recHarness')
    page.locator('[data-facebulk]').tap()
    box = page.locator('#readsBox')
    box.locator('summary').tap()
    assert box.locator('[data-readsdel]').count() == 5
    shot('reads')
    box.locator('[data-readsdel]').first.tap()
    assert box.locator('[data-readsdel]').count() == 4
    page.locator('#toast [data-toast]').tap()
    assert box.locator('[data-readsdel]').count() == 5
    box.locator('[data-readsclear]').tap()
    assert page.evaluate("localStorage.getItem('lmf_reads_v1')") is None
    assert page.evaluate("localStorage.getItem('lmf_hiden_v1')") == saved


def broken(page):
    """覚える場所が壊れている、いっぱい、書けない時も、読み取りと登録は続けられる。"""
    for bad in ('{', '[1,null,{"k":"技"}]', '{"a":1}', json.dumps([dict(k='ノラモン', n='スナイプ', p='1:300:@@@')])):
        page.evaluate("v=>localStorage.setItem('lmf_reads_v1',v)", bad)
        row = upload(page, cards=cards(HARD))
        assert len(row['left']) == 3, (bad, row)
    page.evaluate("()=>{localStorage.removeItem('lmf_reads_v1');const f=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k==='lmf_reads_v1')throw new DOMException('full','QuotaExceededError');return f.call(this,k,v)}}")
    upload(page, cards=cards(HARD))
    page.locator('[data-askname="スナイプ"]').tap()
    row = page.evaluate(STATE)
    assert [0, 'ノラモン', 'スナイプ', 2] in row['cards'] and page.evaluate("localStorage.getItem('lmf_reads_v1')") is None


def late_review(page, width, _shot):
    """画像保存・ロック待ちを意図的に止め、古い確認画面の完了が新しい下書きに及ばないことを確認。"""
    # 実際のスクショ登録ボタンから、IndexedDBの画像移動を保留する。
    row = upload(page, cards=cards())
    assert not row['left'] and len(row['cards']) == 9
    page.evaluate('recHarness.holdReviewImages()')
    page.locator('[data-quick-save]').first.tap()
    page.wait_for_function('!!window.resumeReviewWrite && recHarness.library().length===1')
    # 手持ちの配列だけではまだ完了していない。取消操作も受付けない。
    assert page.evaluate('recHarness.review()!==null && recHarness.reviewWriting()')
    expect(page.locator('[data-read-undo]')).to_be_hidden()
    page.locator('[data-rvcancel]').first.tap()
    assert page.evaluate('recHarness.review()!==null')
    saved = page.evaluate("localStorage.getItem('lmf_hiden_v1')")
    # 旧画面の破棄と次の画面を疑似的に発生させる。実ユーザーのデータは使わない。
    fresh = page.evaluate('recHarness.replaceReview(true)')
    page.evaluate('resumeReviewWrite()')
    page.wait_for_function('!recHarness.reviewWriting()')
    assert page.evaluate("localStorage.getItem('lmf_hiden_v1')") == saved
    assert page.evaluate("localStorage.getItem('lmf_hiden_draft')") == fresh
    assert page.evaluate("recHarness.review().slots.map(s=>s.pw)") == ['87654']
    assert page.evaluate('recHarness.reviewImagesSaved()')
    # 新しい総合力を登録したいとき、ロック待ちの間に確認が変わったら旧操作は適用しない。
    page.evaluate("recHarness.holdReviewLock(false)")
    uid = page.evaluate("recHarness.library()[0].id")
    page.locator('[data-rvslotsel]').select_option(uid)
    page.wait_for_function('!!window.resumeReviewWrite')
    fresh = page.evaluate('recHarness.replaceReview(true, "98765")')
    page.evaluate('resumeReviewWrite()')
    page.wait_for_function('!recHarness.reviewWriting()')
    assert page.evaluate("localStorage.getItem('lmf_hiden_v1')") == saved
    assert page.evaluate("localStorage.getItem('lmf_hiden_draft')") == fresh
    # 今度はすでに総合力を保存したあとで古いレビューが消える。最新の確認欄は消さない。
    page.evaluate("recHarness.holdReviewLock(true)")
    page.locator('[data-rvslotsel]').select_option(uid)
    page.wait_for_function('!!window.resumeReviewWrite')
    fresh = page.evaluate('recHarness.replaceReview(true, "12345")')
    page.evaluate('resumeReviewWrite()')
    page.wait_for_function('!recHarness.reviewWriting()')
    assert page.evaluate("recHarness.library()[0].pw") == '98765'
    assert page.evaluate("localStorage.getItem('lmf_hiden_draft')") == fresh
    assert page.evaluate("recHarness.review().slots.map(s=>s.pw)") == ['12345']


def null_review(page, width, _shot):
    """登録済み・画像保存中にRVがnullになっても、登録は維持しJSエラーを出さない。"""
    upload(page, cards=cards())
    page.evaluate('recHarness.holdReviewImages()')
    page.locator('[data-quick-save]').first.tap()
    page.wait_for_function('!!window.resumeReviewWrite && recHarness.library().length===1')
    saved = page.evaluate("localStorage.getItem('lmf_hiden_v1')")
    draft = page.evaluate('recHarness.replaceReview(false)')
    page.evaluate('resumeReviewWrite()')
    page.wait_for_function('!recHarness.reviewWriting()')
    assert page.evaluate('recHarness.review()===null')
    assert page.evaluate("localStorage.getItem('lmf_hiden_v1')") == saved
    assert page.evaluate("localStorage.getItem('lmf_hiden_draft')") == draft
    assert page.evaluate('recHarness.reviewImagesSaved()')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--site', type=Path, default=ROOT)
    p.add_argument('--width', type=int, default=390)
    p.add_argument('--engine', choices=['chromium', 'webkit'], default='chromium')
    p.add_argument('--screens', type=Path)
    a = p.parse_args()
    high = {320: 568, 390: 844, 430: 932}.get(a.width, 844)
    import recognition
    recognition.HARNESS += r'''
Object.assign(recHarness,{
  reviewWriting:()=>hWriting,
  holdReviewImages:()=>{
    const original=saveImages;
    saveImages=async (...a)=>{
      saveImages=original;
      await new Promise(ok=>{window.resumeReviewWrite=()=>{delete window.resumeReviewWrite;ok()}});
      return original(...a)
    }
  },
  holdReviewLock:after=>{
    const original=hLock;
    hLock=async (...a)=>{
      hLock=original;
      const pause=()=>new Promise(ok=>{window.resumeReviewWrite=()=>{delete window.resumeReviewWrite;ok()}});
      if(!after)await pause();
      const result=await original(...a);
      if(after)await pause();
      return result
    }
  },
  replaceReview:(open,pw='87654')=>{
    clearTimeout(dT);dT=0;
    RV=open?{busy:false,items:[],slots:[{pw,ic:'',pwi:'',c:[]}],bad:[]}:null;
    if(open)writeDraft();render();
    return localStorage.getItem(RVK)
  },
  reviewImagesSaved:async()=>{
    const row=HL[0];
    const values=await Promise.all([0,1,2].map(i=>gGet(row.id+':'+i)));
    return values.every(v=>v?.length)
  }
});
'''
    with sync_playwright() as pw:
        b = pw.webkit.launch() if a.engine == 'webkit' else pw.chromium.launch(executable_path=shutil.which('chromium'))
        for part in (flow, broken, late_review, null_review):
            with site(b, a.site.resolve(), mobile=True) as page:
                page.set_viewport_size(dict(width=a.width, height=high))

                def shot(name):
                    if a.screens:
                        a.screens.mkdir(parents=True, exist_ok=True)
                        page.screenshot(path=a.screens / f'{name}_{a.engine[:2]}{a.width}.png', animations='disabled')
                part(page) if part is broken else part(page, a.width, shot)
        b.close()
    print('OK 迷った札', a.engine, a.width)


if __name__ == '__main__':
    main()
