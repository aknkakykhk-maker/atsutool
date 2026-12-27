import sys
sys.path.insert(0,'app/tests')
from pathlib import Path
from playwright.sync_api import sync_playwright
import legacy_bounds as L
with sync_playwright() as pw:
    b=pw.chromium.launch()
    with L.site(b,Path('app').resolve(),mobile=True) as p:
        p.evaluate(L.READ,['guide-game-legacy-next',334,34]);print('ROLE',p.evaluate(L.VIEW))
        print('ROLE',p.evaluate('''()=>[...document.querySelectorAll('[data-legacyrole]')].map(e=>{const r=e.getBoundingClientRect();let h=[];for(let x=e;x;x=x.parentElement){const s=getComputedStyle(x);if(s.display==='none'||s.visibility==='hidden')h.push(x.tagName+'#'+x.id+'.'+x.className)}return [e.textContent,r.width,r.height,h]})'''))
        print('ROLE',p.evaluate('()=>[document.body.className,location.hash,document.querySelector("#hrev").hidden]'))
        p.screenshot(path='out/role.png')
    b.close()
