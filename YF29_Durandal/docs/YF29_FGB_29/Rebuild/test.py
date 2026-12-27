from pathlib import Path
from playwright.sync_api import sync_playwright
import json
root=Path('../../outputs/YF29_FGB_29').resolve()
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True,args=['--enable-unsafe-swiftshader','--disable-dev-shm-usage'])
 pg=b.new_page(viewport={'width':1260,'height':802})
 errors=[];external=[]
 pg.on("pageerror",lambda e:errors.append(str(e)))
 pg.on('console',lambda msg: errors.append(msg.text[:140]) if msg.type=='error' else None)
 pg.on('request',lambda req:external.append(req.url[:70]) if req.url.startswith('http') else None)
 pg.goto((root/'Explore.html').as_uri(),timeout=65000)
 pg.wait_for_function("document.querySelector('#wait').style.display==='none'||document.querySelector('#wait').textContent.includes('无法')",timeout=45000)
 print('opened',errors,flush=True);assert pg.locator('#wait').is_hidden(),errors
 def shot(name):
  pg.wait_for_timeout(320)
  pg.screenshot(path=name+'.png',timeout=30000)
 shot('home')
 pg.locator('#loop').click();pg.locator('#speed').click();pg.locator('#bg').click()
 assert pg.locator('#speed').inner_text()=='0.5×'
 pg.locator('#bg').click();pg.locator('#speed').click();pg.locator('#speed').click();pg.locator('#loop').click()
 info={}
 for i in [1,2,3,4,5,6,7,8]:
  tab=1 if i in [2,4,6] else 2
  pg.locator('[data-tab="'+str(tab)+'"]').click()
  pg.locator('[data-clip="'+str(i)+'"]').click()
  t=pg.locator('#time')
  x,y=int(t.get_attribute('min')),int(t.get_attribute('max'))
  assert x<y and x>264
  t.fill(str((x+y)//2));pg.keyboard.press('ArrowRight')
  assert int(t.input_value())==(x+y)//2+1
  t.fill(str(y if tab==2 else x+20));shot('move'+str(i))
  if tab==2:
   assert pg.locator('#play').inner_text()=='收回'
   pg.locator('#play').click();pg.wait_for_timeout(620);pg.locator('#play').click()
   assert int(t.input_value())<y
  info[str(i)]=[x,y]
  print(i,x,y,flush=True)
 pg.locator('[data-tab="3"]').click()
 for name in ['head','face','neck','rail','port','top','finL','finR','tail','shoulder','boot','fists']:
  pg.locator('[data-part="'+name+'"]').click()
  shot('inspect_'+name)
  if name=='neck':
   pg.locator('#gray').click();pg.locator('#light').click();shot('inspect_gray');pg.locator('#gray').click();pg.locator('#light').click()
   pg.mouse.move(610,351);pg.mouse.wheel(0,-200);pg.mouse.down();pg.mouse.move(748,404,steps=6);pg.mouse.up();shot('orbit');pg.mouse.dblclick(630,385);pg.keyboard.press('KeyR')
  assert int(pg.locator('output').text_content())==(242 if name in ['face','neck','boot','shoulder'] else 16)
 for tag,num in [('F',16),('G',128),('B',242),('fold',185)]:
  pg.locator(f'button[data-frame="{num}"]').click();shot('page'+tag);assert int(pg.locator('output').text_content())==num
 pg.locator('#time').fill('264');pg.locator('#play').click();pg.wait_for_timeout(1100);pg.locator('#play').click()
 print('replay',pg.locator('#time').input_value(),flush=True)
 assert 1<int(pg.locator('#time').input_value())<120
 pg.locator('#back').click();pg.locator('#gray').click();pg.keyboard.press('ArrowRight');shot('pagegray')
 pg.locator('[data-frame="242"]').click()
 pg.set_viewport_size({'width':390,'height':844});shot('phone')
 print('Console',errors,'external',external,flush=True)
 assert not (errors or external)
 b.close()
 (root/'Checks/viewer.json').write_text(json.dumps(dict(clips=info,parts=['head','top','rail','port','neck','tail','finL','finR','shoulder','boot','fists','face'],jumps=[16,128,242,185],timeline=True,tested_sizes=[[1260,802],[390,844]],external_http_requests=external,browser_errors=errors),indent=2))
