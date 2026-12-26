from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
root=Path('viewer').resolve()
page=(root/'Explore.html' if len(sys.argv)<2 else Path(sys.argv[1]).resolve())
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True,args=['--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
 pg=b.new_page(viewport={'width':1332,'height':834})
 errors=[]
 def log(m):
  print(str(m)[:700],flush=True);errors.append(str(m)[:90])
 pg.on('pageerror',log)
 pg.on('console',lambda m:log(m.text) if m.type=='error' else None)
 pg.goto(page.as_uri(),timeout=45000)
 try:pg.locator('#wait').wait_for(state='hidden',timeout=35000)
 except Exception as e:print(pg.locator('#wait').inner_text());raise
 def save(n):
  pg.wait_for_timeout(350);pg.screenshot(path=str(root/(n+'.png')),timeout=30000)
 save('loaded')
 print('start',pg.locator('#kmh').text_content(),flush=True)
 pg.locator('#speed').fill('2300');save('cool')
 assert pg.locator('#kmh').text_content()=='2,300'
 pg.locator('#mode').click()
 pg.locator('#sweep').click()
 pg.wait_for_timeout(360)
 lo=pg.locator('#kmh').inner_text()
 pg.wait_for_timeout(3910)
 hi=pg.locator('#kmh').inner_text()
 print('Sweep',lo,hi,flush=True)
 assert lo!=hi
 pg.locator('#sweep').click()
 pg.locator('nav button').nth(0).click();save('whole')
 pg.locator('#time').fill('208');pg.locator('nav button').nth(4).click();save('gun')
 pg.locator('#play').click();pg.wait_for_timeout(600);pg.locator('#play').click()
 print('after play',pg.locator('#frame').text_content(),flush=True)
 pg.set_viewport_size({'width':390,'height':824});pg.locator('nav button').last.click();save('phone')
 print('width',pg.evaluate('document.body.scrollWidth'),flush=True)
 assert not errors
 print('PASS',flush=True)
 b.close()
