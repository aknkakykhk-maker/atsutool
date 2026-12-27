"""顔つきの作り物の「伝授」画面。ask.py の描き方に、図鑑の見本の顔を足す"""
import base64
src=open('app/tests/ask.py').read();ns={}
exec(compile(src[src.index("SHEET = r'''"):src.index("STATE = '''")],'s','exec'),ns)
a="R(0,0,710,1290,'#fefbda');"
assert ns['SHEET'].count(a)==1
SHEET=ns['SHEET'].replace(a,a+""" const sheet=new Image();sheet.src='portraits/2f59495b086a.webp';await sheet.decode();
 const F=(n,x,y,s)=>{g.save();g.beginPath();g.arc(x+s/2,y+s/2,s/2,0,7);g.clip();g.drawImage(sheet,n%6*64,Math.floor(n/6)*64,64,64,x,y,s,s);g.restore()};
 const face=()=>{F(o.face?.[0]??35,80,207,182);F(o.face?.[1]??4,30,690,48);F(o.face?.[2]??27,30,865,48)};""").replace(" const out=document.createElement('canvas'),z="," face();const out=document.createElement('canvas'),z=")
def cards():
    out=[list(c) for c in ns['SURE']]
    for i,c in ns['HARD'].items(): out[i]=c
    return out
def make(p,**o): return base64.b64decode(p.evaluate(SHEET,dict(name='レオ',cards=cards(),**o)))
