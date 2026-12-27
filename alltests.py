import subprocess,sys,time,os,pathlib
from concurrent.futures import ThreadPoolExecutor
w,i,k=sys.argv[1].split(':');i,k=int(i),int(k);R=pathlib.Path(w)
only=os.environ.get('ONLY') or (pathlib.Path('only.txt').read_text().split() if pathlib.Path('only.txt').exists() else None)
L=[l.split('#')[0].split() for l in open('tests.txt') if l.split('#')[0].strip()]
if only: L=[a for a in L if any(o in a[0] for o in only)]
L=L[i::k]
def run(a):
    t=time.time()
    try:
        r=subprocess.run([sys.executable,'tests/'+a[0],*a[1:]],cwd=R,capture_output=True,text=True,timeout=280);c=r.returncode;o=(r.stdout+r.stderr)
    except subprocess.TimeoutExpired as e: c='時間切れ';o=(e.stdout or b'').decode()+(e.stderr or b'').decode()
    return a,c,time.time()-t,o
with ThreadPoolExecutor(4) as ex:
    n=0
    for a,c,t,o in ex.map(run,L):
        n+=c==0;print(('OK ' if c==0 else 'NG ')+' '.join(a),f'{t:.0f}s',flush=True)
        if c!=0: print('   '+'\n   '.join(o.strip().splitlines()[-9:]))
print(f'{w} {i+1}/{k}: 合格 {n}/{len(L)}')
