import traceback
from concurrent.futures import ProcessPoolExecutor
from lib import *
V=dict(a3=3,a2=2,an0=3,an1=2,an2=4,b3=2,b2=1,bn0=5,bn1=1,bn2=0)
def job(a):
    engine,w,which=a;log=[]
    with sync_playwright() as pw:
        try:
            p=open_page(pw,engine,w,APP if which=='app' else BASE);n=f'{which}_{engine[:2]}{w}'
            go(p,'plan');tap(p,'#lc [data-c=ザン]');tap(p,'[data-opt]');p.evaluate('scrollTo(0,0)');shot(p,n+'_res0')
            go(p,'plan',**V);tap(p,'#lc [data-c=ザン]');tap(p,'[data-opt]');p.evaluate('scrollTo(0,0)');shot(p,n+'_res1')
            if which=='base':
                p.evaluate("scrollTo(0,document.querySelector('#res .t2').getBoundingClientRect().top+scrollY-260)");shot(p,n+'_res1b')
            if which=='app':
                for k in ('iii','nb'):
                    tap(p,f'#res [data-part={k}]');shot(p,n+f'_dlg_{k}');tap(p,'[data-be-cancel]')
            go(p,'rev',**V)
            tap(p,'#hd [data-step="2"]');p.evaluate('scrollTo(0,0)');shot(p,n+'_rank');tap(p,'#ph .bonusDoor');shot(p,n+'_ex')
            if which=='base':
                tap(p,'#sh_ex [data-st=a3][data-d="1"]');shot(p,n+'_exb')
            if which=='app':
                tap(p,'#exAffinityLive [data-part=iii]');shot(p,n+'_exdlg');tap(p,'[data-be-cancel]')
            tap(p,'#sh_ex .shx');tap(p,'#pick [data-aff-mode]');tap(p,'#rvkw [data-rvc]');tap(p,'[data-ac-next]');tap(p,'#rvkw [data-rvc]',1);shot(p,n+'_cmp')
            if which=='app':
                tap(p,'#affCompareBody [data-part=nb]');shot(p,n+'_cmpdlg');tap(p,'[data-be-cancel]')
            log.append(f'ok {a} {p.errors}')
        except Exception:
            log.append(f'NG {a} {p.errors}\n'+traceback.format_exc()[-900:]);p.screenshot(path=f'out/NG_{which}_{engine}{w}.png')
    return '\n'.join(log)
if __name__=='__main__':
    J=[('webkit',390,'app'),('webkit',390,'base'),('webkit',320,'app'),('webkit',430,'app'),('chromium',375,'app')]
    with ProcessPoolExecutor(4) as ex:
        for r in ex.map(job,J):print(r,flush=True)
