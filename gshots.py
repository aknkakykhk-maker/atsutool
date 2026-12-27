# ガイドに載せる写真（言葉が変わった物だけ）。架空の手持ちだけ
from lib import *
CUPS=['グレイテスト4','ウィナーズ杯','M-1グランプリ']
B=dict(a3=3,a2=3,an0=3)
def ld(p,frag,rows=(),**st):
    p.goto(p.app+'?t=0#'+frag);p.evaluate('([r,s])=>{localStorage.clear();if(r.length)localStorage.lmf_hiden_v1=JSON.stringify(r);localStorage.lmf_aisho_v1=JSON.stringify(s)}',[list(rows),st]);p.goto(p.app+'?t=1#'+frag);p.wait_for_timeout(400)
def unit(n,pw,m,sp):return dict(id=n,n=n,pw=pw,sp=sp,grp='',m=[dict(n=a,nb=b,t=t) for a,b,t in m])
with sync_playwright() as pw:
    p=open_page(pw,'chromium',390,insets=False);p.set_default_timeout(9000);el=lambda c:p.locator(c).first
    def t(c,i=0):q=p.locator(c).nth(i);q.scroll_into_view_if_needed();q.tap();p.wait_for_timeout(250)
    def part(name,f):
        try:f()
        except Exception as e:print('NG',name,str(e)[:400].replace('\n',' '),flush=True);shot(p,'g_NG_'+name)
    def hand():
        ld(p,'list',[unit('さくら','12345',[('さくら',1,['ウィナーズ杯','M-1グランプリ']),('こはく',0,['ウィナーズ杯','M-1グランプリ']),('すず',0,['ウィナーズ杯'])],['ピクシー','ライガー','モッチー'])])
        t('#hl [data-hopen]');el('#hsd .dsum').screenshot(path='out/g_detail-hand.png')
    def effect():
        ld(p,'list',[unit('ハム','12000',[('ハム',3,['グレイテスト4']),('ライガー',0,['グレイテスト4']),('モッチー',0,[])],['ハム','ライガー','モッチー'])])
        t('#hl [data-hopen]');t('[data-hlight^="t:"]');p.wait_for_timeout(300);shot(p,'g_effect-detail')
    def rev():ld(p,'rev',**B);t('[data-step="2"]');p.evaluate('scrollTo(0,0)');shot(p,'g_reverse-rank')
    def comp():
        ld(p,'plan',**B);t('#lc [data-c=ドラゴン]');t('#pick [data-aff-mode]');shot(p,'g_cmp0')
        for n in ('ユグドラシル','デュラハン'):
            p.locator('#pick button:visible, #ph button:visible, #vplan .r:visible').filter(has_text=n).first.tap();p.wait_for_timeout(300);shot(p,'g_cmp_'+('1' if n=='ユグドラシル' else '2'))
            if n=='ユグドラシル' and p.locator('[data-ac-next]').is_visible():t('[data-ac-next]')
        p.wait_for_timeout(300);el('#affCompareBody').screenshot(path='out/g_plan-compare.png');shot(p,'g_cmp3')
        t('#affCompareBody [data-part=iii], #affCompareBody [data-ac-adjust]');p.wait_for_timeout(500);shot(p,'g_compare-adjust')
    # 赤い枠はガイドの印。画面には無い
    def mark(sel,name,bottom=None):
        q=el(sel);q.evaluate("e=>{e.style.outline='4px solid #d0271d';e.style.outlineOffset='-1px'}");p.wait_for_timeout(150)
        h=844
        if bottom:
            b=p.locator(bottom[0]).nth(bottom[1]).bounding_box();h=min(844,round(b['y']+b['height'])+1)
        p.screenshot(path=f'out/g_{name}.png',clip=dict(x=0,y=0,width=390,height=h));q.evaluate("e=>{e.style.outline='';e.style.outlineOffset=''}")
    BB=dict(a3=3,a2=3,an0=3)
    def cand():
        ld(p,'plan');t('#lc [data-c=ドラゴン]');p.evaluate('scrollTo(0,0)');mark('#pick .r >> nth=0','plan-candidate',('#pick .r',2))
        i=el('#pick [data-aff-find], #ph [data-aff-find]');i.fill('ゆぐどらしる');i.blur();p.wait_for_timeout(250);p.evaluate('scrollTo(0,0)');mark('#pick [data-aff-find], #ph [data-aff-find]','plan-search',('#pick .r',0))
    def bon():
        ld(p,'plan',**BB);t('#lc [data-c=ドラゴン]');p.evaluate('scrollTo(0,0)');mark('#ph .bonusDoor','plan-bonus',('#pick .r',2))
    def rpick():ld(p,'rev',**BB);p.evaluate('scrollTo(0,0)');mark('#ph .bonusDoor','reverse-pick',('#pick .r',2))
    def rbon():ld(p,'rev',a3=1,an0=1);t('#ph .bonusDoor');p.wait_for_timeout(400);shot(p,'g_compare-reverse')
    def rankab():
        ld(p,'ref');t('[data-ref-tab="pair"], #ref [data-rt=pair], button:has-text("1対1")');shot(p,'g_pair0')
        t('button:has-text("2候補を比較")');shot(p,'g_pair1')
        for n in range(2):
            q=p.locator('#ref .r:visible, #ref button.rk:visible, #ref [data-rank-pick]:visible');print('候補',q.count(),flush=True)
            if q.count()>n:q.nth(n).tap();p.wait_for_timeout(300);shot(p,'g_pair%d'%(n+2))
    def eres():
        ld(p,'list',[unit('ハム','12000',[('ハム',3,['グレイテスト4']),('ライガー',0,['グレイテスト4']),('モッチー',0,[])],['ハム','ライガー','モッチー'])]);el('#hq').fill('グレイテスト4');el('#hq').blur();p.wait_for_timeout(300);shot(p,'g_effect-result')
    for f in (hand,effect,rev,comp,cand,bon,rpick,rbon,rankab,eres):part(f.__name__,f)
    print('ok',p.errors)
