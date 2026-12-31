"""前の版に戻した本体を、main の検査が読む書き方（16 → 16.0 など）に直して読ませる。値の指紋は main の物のまま。"""
import sys
p=sys.argv[1]+'/compatibility.py';s=open(p).read()
old="        data = re.search(r'const ' + name + r'=(.*?);', html, re.S)[1]\n"
assert s.count(old)==1
s=s.replace(old,"        data = OLDFORM(html, name)\n").replace("def source_data(html):","""def OLDFORM(html, name):
    line = lambda n: json.loads(re.search(r'^const ' + n + r'=(.*);$', html, re.M)[1])
    d = line('D')
    v = {'D': {'m': d['m'], 't': [[float(x) if i < 33 and j < 33 else x for j, x in enumerate(r)] for i, r in enumerate(d['t'])]}, 'ZR': line('AISHO')['zanRange'], 'NB': line('NB')}[name]
    return json.dumps(v, ensure_ascii=False, separators=(',', ':'))


def source_data(html):""",1)
open(p,'w').write(s)
p=sys.argv[1]+'/zan_labels.py';s=open(p).read()
old="json.loads(re.search(r'const ZR=(.*?);', html, re.S)[1])"
assert s.count(old)==1
open(p,'w').write(s.replace(old,"json.loads(re.search(r'^const AISHO=(.*);$', html, re.M)[1])['zanRange']"))
