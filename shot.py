from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    for n in ('webkit','chromium'):
        b=getattr(p,n).launch();c=b.new_context(viewport={'width':390,'height':844},device_scale_factor=2,is_mobile=True,has_touch=True,locale='ja-JP',timezone_id='Asia/Tokyo')
        g=c.new_page();g.goto('http://127.0.0.1:8000/');g.wait_for_timeout(1500);g.screenshot(path=f'out/home_{n}.png');print(n,b.version);b.close()
