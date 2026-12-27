import base64,io,pathlib,tarfile
from PIL import Image
o=pathlib.Path('out');b=io.BytesIO()
if o.is_dir():
    with tarfile.open(fileobj=b,mode='w:gz') as t:
        for f in sorted(o.rglob('*')):
            if not f.is_file(): continue
            if f.suffix=='.png':
                g=f.with_suffix('.webp');Image.open(f).convert('RGB').save(g,quality=80,method=4);f=g
            t.add(f,f.relative_to(o))
    s=base64.b64encode(b.getvalue()).decode();print('PACKBEGIN',len(s))
    for i in range(0,len(s),4000): print('PK:'+s[i:i+4000])
    print('PACKEND')
