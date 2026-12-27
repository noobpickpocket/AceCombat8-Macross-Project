from pathlib import Path
from playwright.sync_api import sync_playwright
import sys
def render(html,out,w,h):
 with sync_playwright() as pw:
  b=pw.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
  pg=b.new_page(viewport={'width':w,'height':h})
  pg.goto(html.resolve().as_uri())
  pg.evaluate('Promise.all(Array.from(document.images,x=>x.decode()))')
  pg.screenshot(path=out,full_page=True)
  b.close()
def detail(ls):
 html=Path('contact.html')
 def part(item):
  file,x,y,w,h,s=item
  return f'<div style="position:relative;background:#b74546;width:{w*s}px;height:{h*s}px;overflow:hidden"><img style="position:absolute;left:{-x*s}px;top:{-y*s}px;transform-origin:0 0;transform:scale({s});image-rendering:pixelated" src="{file.resolve().as_uri()}"></div>'
 html.write_text('<!doctype html><style>body{margin:0;background:#1b2228;display:flex;flex-wrap:wrap;gap:4px}</style>'+''.join(part(x) for x in ls))
 render(html,'parts.png',1140,160)
if __name__=='__main__':
 if len(sys.argv)==1:
  src=Path('../hd15/maps');f=src/'mb290_00.png'
  detail([(f,1,427,232,85,4),(src/'mb290_06.png',76,197,77,45,5),(src/'mb290_05.png',48,40,174,50,4),(src/'mb290_07.png',24,32,211,61,4),(src/'mb290_04.png',114,182,48,48,5),(src/'mb290_03.png',151,28,59,59,5)])
 else:
  html=Path('contact.html')
  w,h,col=map(int,sys.argv[1:4]);root=Path('../../outputs/YF29_FGB_27/Preview')
  html.write_text(f'<!doctype html><style>body{{background:#142033;display:grid;grid-template-columns:repeat({col},{w}px);margin:0;gap:2px}}img{{width:{w}px;height:{h}px;object-fit:contain}}</style>'+''.join(f'<img src="{(root/(k+".png")).resolve().as_uri()}">' for k in sys.argv[4:]))
  render(html,'show.png',(w+2)*col,230)
