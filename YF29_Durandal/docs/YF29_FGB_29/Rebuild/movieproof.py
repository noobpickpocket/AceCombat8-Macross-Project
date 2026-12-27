from pathlib import Path
from playwright.sync_api import sync_playwright
import json
dest=Path('../../outputs/YF29_FGB_29')
frames=json.loads((dest/'Checks/film.json').read_text())['review_frames']
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
 p=b.new_page(viewport={'width':1280,'height':1320})
 p.goto((dest/'Demo/YF29_29.mp4').resolve().as_uri())
 p.evaluate("""async frames=>{
 const v=document.querySelector('video');v.pause();v.muted=true;v.style.display="none"
 document.body.style='background:#08182b;display:grid;grid-template-columns:repeat(4,320px);margin:0'
 for(let n of frames){
  await new Promise(r=>{v.onseeked=r;v.currentTime=(n-.45)/24})
  const c=document.createElement('canvas');c.width=320;c.height=217
  c.getContext('2d').drawImage(v,0,0,320,217);document.body.appendChild(c)
 }
 }""",[i for first,_,last in frames for i in (first,last)])
 p.screenshot(path='movieproof.png',full_page=True);b.close()
