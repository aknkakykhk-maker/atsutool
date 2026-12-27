import sys
from PIL import Image
# view.py 出力 縮小率 名前...
o,k,*n=sys.argv[1:];I=[Image.open(f'/root/ck_out/last/{x}.webp') for x in n];k=float(k)
I=[i.resize((int(i.width*k),int(i.height*k)),Image.LANCZOS) for i in I]
c=Image.new('RGB',(sum(i.width for i in I)+14*(len(I)-1),max(i.height for i in I)),'white');x=0
for i in I:c.paste(i,(x,0));x+=i.width+14
c.save(o);print(c.size)
