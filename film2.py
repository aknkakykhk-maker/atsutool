# 手持ちの顔の大きさを変える所の短い動画。架空の手持ちだけ
from film import *
from tour import load,inv
def faces(p):
    load(p,'list');p.evaluate(DOT);p.wait_for_timeout(900)
    t(p,'[data-hgv=g]',wait=900)
    for n in (6,4,3,5):t(p,f'#faceSize [data-tiles="{n}"]',wait=1100)
    t(p,'[data-hgv=g]',wait=1200)
if __name__=='__main__':
    with sync_playwright() as pw:rec(pw,'3_後_顔の大きさ',APP,faces)
