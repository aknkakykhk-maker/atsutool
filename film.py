# 前と後の短い動画。架空の数字だけを使う
import subprocess,glob,os,shutil
from lib import *
DOT="""()=>{const d=document.createElement('div');d.id='fingerDot';d.style.cssText='position:fixed;z-index:2147483647;width:34px;height:34px;margin:-17px 0 0 -17px;border-radius:50%;background:#ff8a00aa;border:2px solid #fff;box-shadow:0 1px 5px #0007;pointer-events:none;opacity:0;transition:opacity .25s';
 const home=()=>{const o=document.querySelector('dialog[open]')||document.body;if(d.parentNode!==o)o.append(d)};home();
 window.__dot=(x,y)=>{home();d.style.left=x+'px';d.style.top=y+'px';d.style.opacity=1;clearTimeout(window.__t);window.__t=setTimeout(()=>d.style.opacity=0,420)}}"""
def t(p,css,n=0,wait=750):
    q=p.locator(css).nth(n);b=q.bounding_box();x,y=b['x']+b['width']/2,b['y']+b['height']/2
    p.evaluate('([x,y])=>window.__dot&&window.__dot(x,y)',[x,y]);p.wait_for_timeout(170);p.touchscreen.tap(x,y);p.wait_for_timeout(wait)
def slide(p,css,to,ms=900):
    p.evaluate("([c,to,ms])=>new Promise(r=>{const e=c?document.querySelector(c):document.scrollingElement,a=e.scrollTop,s=performance.now();(function f(n){const k=Math.min(1,(n-s)/ms),q=k<.5?2*k*k:1-Math.pow(-2*k+2,2)/2;e.scrollTop=a+(to-a)*q;k<1?requestAnimationFrame(f):r()})(s)})",[css,to,ms]);p.wait_for_timeout(300)
def rec(pw,name,url,run):
    d='vid_'+name;p=open_page(pw,'chromium',390,url,motion=True,video=d)
    run(p);c=p.context;c.close();c.browser.close();f=glob.glob(d+'/*.webm')[0];shutil.move(f,f'out/{name}.webm')
def begin(p,frag,**s):
    go(p,frag,**s);p.evaluate(DOT)
def after(p):
    begin(p,'plan');t(p,'#lc [data-c=ドラゴン]',wait=400);t(p,'[data-opt]',wait=1500)
    t(p,'#res [data-part=iii]',wait=900);t(p,'#beBody [data-be-set="3"]');t(p,'#beBody [data-be-step="1"][data-id=b3]');t(p,'#beBody [data-be-step="1"][data-id=b3]');t(p,'[data-be-ok]',wait=1300)
    t(p,'#res [data-part=nb]',wait=800);t(p,'#beBody [data-be-set="5"]');t(p,'#beBody .beWho[data-be-at=bn0]',wait=450);t(p,'#beBody [data-be-set="6"]');t(p,'[data-be-ok]',wait=1800)
def before(p):
    begin(p,'rev');t(p,'#hd [data-step="2"]');t(p,'#ph .bonusDoor',wait=1100)
    for _ in range(2):
        y=p.evaluate("()=>{const b=document.querySelector('#sh_ex .shb');return b.scrollTop+document.querySelector('#a3').getBoundingClientRect().top-b.getBoundingClientRect().top-200}")
        slide(p,'#sh_ex .shb',y,1200);t(p,'#sh_ex [data-st=a3][data-d="1"]',wait=350);t(p,'#sh_ex [data-st=a3][data-d="1"]',wait=600);slide(p,'#sh_ex .shb',0,1200);p.wait_for_timeout(700)
def after_rev(p):
    begin(p,'rev');t(p,'#hd [data-step="2"]');t(p,'#ph .bonusDoor',wait=1100)
    t(p,'#exAffinityLive [data-part=iii]',wait=800);t(p,'#beBody [data-be-step="1"][data-id=a3]',wait=600);t(p,'#beBody [data-be-step="1"][data-id=a3]',wait=600);t(p,'#beBody [data-be-set="5"]',wait=800);t(p,'[data-be-ok]',wait=1500)
if __name__=='__main__':
    with sync_playwright() as pw:
        rec(pw,'1_前_下まで動かして変える',BASE,before);rec(pw,'1_後_その場で変える',APP,after_rev);rec(pw,'2_後_結果の画面',APP,after)
    print(os.listdir('out'))
