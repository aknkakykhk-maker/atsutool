import sys,io
from lib import *
from PIL import Image
with sync_playwright() as pw:
    im=Image.open('app/guide/guide-game-legacy-next.png').convert('RGB');b=io.BytesIO();im.crop((0,334,im.width,im.height-34)).save(b,'PNG')
    for which,u in (('app',APP),('base',BASE)):
        p=open_page(pw,'webkit',390,u);p.goto(u+'#reg');p.wait_for_timeout(300)
        p.locator('#hshot').set_input_files(dict(name='photo.png',mimeType='image/png',buffer=b.getvalue()));p.wait_for_timeout(5000)
        p.screenshot(path=f'out/{which}_role.png',full_page=True)
        print('ROLE',which,p.evaluate('''()=>[...document.querySelectorAll('[data-legacyrole]')].map(e=>{const r=e.getBoundingClientRect();let h=[];for(let x=e;x;x=x.parentElement){const s=getComputedStyle(x);if(s.display==='none'||s.visibility==='hidden')h.push(x.tagName+'#'+x.id+'.'+x.className)}return [e.textContent,r.width,r.height,h]})'''),p.errors,flush=True)
        p.context.browser.close()
