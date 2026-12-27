import json,glob,collections,sys
R=[]
for f in glob.glob(sys.argv[1]):
    for l in open(f):
        if l.startswith('P '): R.append(json.loads(l[2:]))
        elif l.startswith('N ') : print(l.strip())
print('枚数',len(R))
for k in ('ノラモン','能力','gray'):
    A=[r for r in R if r[2]==k]
    kn=[r for r in A if r[4]];un=[r for r in A if not r[4]]
    print(k,'辞書の名前',len(kn),'読めた',sum(1 for r in kn if r[5] and not r[6]),'別名にした',sum(1 for r in kn if r[6]),'| 1字違い',len(un),'辞書の名前と決めた',sum(1 for r in un if r[6]))
    c=collections.Counter((e[0],e[1]) for r in A for e in r[6]);print('  ',c.most_common(25))
