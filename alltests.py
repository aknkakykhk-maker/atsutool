import subprocess,sys,time,os,pathlib
from concurrent.futures import ThreadPoolExecutor
w,i,k=sys.argv[1].split(':');i,k=int(i),int(k);R=pathlib.Path(w)
only=os.environ.get('ONLY') or (pathlib.Path('only.txt').read_text().split() if pathlib.Path('only.txt').exists() else None)
L=[l.split('#')[0].split() for l in open('tests.txt') if l.split('#')[0].strip()]
if only: L=[a for a in L if any(o in a[0] for o in only)]
L=L[i::k]
if any('webkit' in a for a in L):
    from lib import *  # warm
    with sync_playwright() as pw:
        q=open_page(pw,'webkit',390,APP if w=='app' else BASE);q.goto(q.app+'#plan');q.locator('#lc [data-c=ドラゴン]').tap(timeout=30000);q.context.browser.close()
def run(a):
    t=time.time()
    try:
        r=subprocess.run([sys.executable,'tests/'+a[0],*a[1:]],cwd=R,capture_output=True,text=True,timeout=280);c=r.returncode;o=(r.stdout+r.stderr)
    except subprocess.TimeoutExpired as e: c='時間切れ';o=(e.stdout or b'').decode()+(e.stderr or b'').decode()
    return a,c,time.time()-t,o
with ThreadPoolExecutor(2 if any('webkit' in a for a in L) else 4) as ex:
    n=0
    for a,c,t,o in ex.map(run,L):
        n+=c==0;print(('OK ' if c==0 else 'NG ')+' '.join(a),f'{t:.0f}s',flush=True)
        if c!=0:
            q=o.strip().splitlines();k=[i for i,x in enumerate(q) if '/tests/' in x and 'File' in x]
            print('   '+'\n   '.join([y for i in k for y in q[i:i+2]][-8:]+[x for x in q if 'Error' in x][-2:]+[x for x in q if 'waiting for locator' in x][-1:]))
print(f'{w} {i+1}/{k}: 合格 {n}/{len(L)}')
