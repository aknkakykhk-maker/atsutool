import json
from lib import *
def vis(p,css,top='#top',nav='#nav'):
    return p.evaluate("""([css])=>{const e=document.querySelector(css);if(!e||!e.getClientRects().length)return null;const r=e.getBoundingClientRect();
      const s=e.closest('.sheet');let a=document.getElementById('top').getBoundingClientRect().bottom,b=document.getElementById('nav').getBoundingClientRect().top;
      const act=document.getElementById('actb');if(!s&&act&&!act.hidden)b=Math.min(b,act.getBoundingClientRect().top);
      if(s){const q=s.querySelector('.shb').getBoundingClientRect();a=q.top;b=q.bottom}
      return {top:Math.round(r.top-a),bottom:Math.round(r.bottom-a),view:Math.round(b-a),all:r.top>=a-1&&r.bottom<=b+1}}""",[css])
V=dict(a3=3,a2=2,an0=3,an1=2,an2=4,b3=2,b2=1,bn0=5,bn1=1,bn2=0)
with sync_playwright() as pw:
  for w in (320,390,430):
    for name,url in (('前',BASE),('後',APP)):
        p=open_page(pw,'webkit',w,url);out={}
        go(p,'plan',**V);tap(p,'#lc [data-c=ザン]');tap(p,'[data-opt]');p.evaluate('scrollTo(0,0)');p.wait_for_timeout(100)
        for k,c in dict(家系図='#res .t2',ゲージ='#res .affGraph .meter',加点3つ='#res .agParts',共通3の欄='#res [data-affnum=a3]').items(): out['結果 '+k]=vis(p,c)
        out['結果 全体の高さ']=p.evaluate('document.documentElement.scrollHeight')
        go(p,'rev',**V);tap(p,'#hd [data-step="2"]');p.evaluate('scrollTo(0,0)');out['順位 1位の行']=vis(p,'#rvkw .r');out['順位 5位の行']=vis(p,'#rvkw .r:nth-of-type(5)')
        out['順位 見える行']=p.evaluate("()=>{const n=document.getElementById('nav').getBoundingClientRect().top;return [...document.querySelectorAll('#rvkw .r')].filter(e=>e.getBoundingClientRect().bottom<=n+1).length}")
        tap(p,'#ph .bonusDoor');out['窓 中身の高さ']=p.evaluate("()=>{const b=document.querySelector('#sh_ex .shb');return [b.scrollHeight,b.clientHeight]}")
        for k,c in dict(共通3='#a3',祖母の星='#bn2').items():
            p.evaluate("document.querySelector('#sh_ex .shb').scrollTop=0")
            d=p.evaluate("c=>{const b=document.querySelector('#sh_ex .shb'),e=document.querySelector(c);const need=Math.max(0,Math.round(e.getBoundingClientRect().bottom-b.getBoundingClientRect().bottom+6));b.scrollTop=need;const g=document.querySelector('#exAffinityLive .agTrack').getBoundingClientRect(),q=b.getBoundingClientRect();return [need,g.bottom>q.top+4]}",c)
            out['窓 '+k+'までの移動']=d
        print(w,name,json.dumps(out,ensure_ascii=False),flush=True);p.context.browser.close()
