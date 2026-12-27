# 迷った札を1回で直して、次は聞かれない所の短い動画。作り物の画像だけ
from film import *
import sheet
def read(p,**o):
    data=sheet.make(p,**o);p.locator('#hshot').set_input_files(dict(name='photo.png',mimeType='image/png',buffer=data));p.wait_for_selector('[data-intake]',timeout=60000)
def flow(p):
    go(p,'reg');p.evaluate(DOT);p.wait_for_timeout(500);read(p);p.wait_for_timeout(1600)
    for n in ('スナイプ','火山適性','サンドゴーレム'):t(p,f'[data-askname="{n}"]',wait=1300)
    p.wait_for_timeout(600);p.screenshot(path='out/film3_done.png');t(p,'[data-quick-save]',wait=2600);p.screenshot(path='out/film3_saved.png')
    p.evaluate("()=>document.querySelector('[data-again],[data-reg-more]')?.click()")
    go2(p)
def go2(p):
    p.goto(p.app+'?t=2#reg');p.evaluate(DOT);p.wait_for_timeout(500);read(p,power='51,230',face=[11,5,14]);p.wait_for_timeout(2600);p.screenshot(path='out/film3_again.png')
if __name__=='__main__':
    with sync_playwright() as pw:rec(pw,'4_後_迷った札を直す',APP,flow)
