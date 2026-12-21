import base64,json,os
from pathlib import Path
from playwright.sync_api import sync_playwright
root=Path(__file__).resolve().parent
with sync_playwright() as p:
 chrome=Path(os.environ.get('ProgramFiles',''))/'Google/Chrome/Application/chrome.exe'
 args={'executable_path':str(chrome)} if chrome.is_file() else {'channel':'chrome'}
 browser=p.chromium.launch(headless=True,**args)
 page=browser.new_page()
 page.on('pageerror',lambda e:print(e))
 page.evaluate("src=>{window.imgs=[src]}",base64.b64encode((root/'MFD.png').read_bytes()).decode('ascii'))
 if (root/'atlas.js').is_file() and (root/'materials.json').is_file():
  page.add_script_tag(path=str(root/'atlas.js'))
  maps=page.evaluate('props=>renderMaps(props)',json.loads((root/'materials.json').read_text()))
  for part,data in zip(['BaseColor','Emission','ORM'],maps):
   (root.parent/'Textures'/('T_CP09_'+part+'.png')).write_bytes(base64.b64decode(data))
 browser.close()
