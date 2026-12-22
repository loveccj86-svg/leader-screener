import sys,re
from playwright.sync_api import sync_playwright
f,out=sys.argv[1],sys.argv[2];w=int(sys.argv[3]) if len(sys.argv)>3 else 1500
with sync_playwright() as p:
    b=p.chromium.launch(executable_path='/usr/bin/google-chrome',args=['--no-sandbox']);g=b.new_page(viewport=dict(width=w,height=1300));er=[];g.on('pageerror',lambda e:er.append(str(e)));g.route(re.compile('^https?://'),lambda r:r.abort())
    g.goto('file:///home/user/band/art/'+f);g.wait_for_timeout(3500);g.screenshot(path=out)
    print('카드',g.locator('.card').count(),'차트',g.locator('.cv canvas').count(),'오류',er,'가로넘침',g.evaluate('document.documentElement.scrollWidth>innerWidth'))
    b.close()
