from pathlib import Path
from playwright.sync_api import sync_playwright
root=(Path(__file__).resolve().parent/'../../outputs/YF29_GF_19/Preview').resolve()
def sheet(name,headline,info,items,foot):
 html=root/(name+'.html')
 page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>YF-29 Durandal</title>
 <style>
 *{box-sizing:border-box}body{margin:auto;width:min(100%,1440px);padding:1.9% 2.2%;background:#0b131d;color:#ebf0f5;font:20px "Microsoft YaHei",sans-serif}
 header,section,footer{display:flex;align-items:center;justify-content:space-between}
 header{margin:0 0 20px;padding-bottom:18px;border-bottom:1px solid #31404d}b{font:bold italic 34px Arial;letter-spacing:-2px}em{color:#ff6961;font:32px "Microsoft YaHei";margin:0 14px}strong{font:25px "Microsoft YaHei"}span,small{color:#9eafc1;font:16px Consolas,monospace;letter-spacing:1px}
 main{display:grid;grid-template-columns:1fr 1fr;gap:12px}a{text-decoration:none;position:relative;color:white;overflow:hidden}img{display:block;width:100%}section{padding:16px 18px 12px;position:absolute;bottom:0;left:0;right:0;background:linear-gradient(transparent,rgba(7,14,24,.94));font-size:18px}section span{color:#d2e2ed}footer{padding-top:17px;font-size:16px;color:#99afc2}i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:10px} @media(max-width:850px){main{display:block}a{display:block;margin:8px 0}small{display:none}}
 </style><header><div><b>YF-29</b><em>/</em><strong>"""+headline+'</strong></div><small>'+info+'</small></header><main>'
 for key,caption,num,color in items:
  page+=f'<a href="{key}.png"><img src="{key}.png" alt="{caption}"><section><div><i style="background:{color}"></i>{caption}</div><span>{num}</span></section></a>'
 page+='</main><footer>'+foot+'<small>BLENDER　 /　 CYCLES</small></footer></html>'
 html.write_text(page,encoding='utf8')
 pg.goto(html.as_uri());pg.evaluate('Promise.all(Array.from(document.images,x=>x.decode()))')
 pg.screenshot(path=str(root/(name+'.png')),full_page=True)
with sync_playwright() as p:
 b=p.chromium.launch(executable_path='C:/Program Files/Google/Chrome/Application/chrome.exe',headless=True)
 pg=b.new_page(viewport={'width':1440,'height':450})
 sheet('Afterburner','四喷口变速尾焰','DURANDAL　 /　 19　 +　 EXHAUST',[
 ('Speed_1050','巡航蓝','1,050 KM/H','#64a5ff'),('Speed_2300','青蓝','2,300 KM/H','#40e4ff'),
 ('Speed_3900','蓝紫','3,900 KM/H','#8875ff'),('Speed_6500','紫红外焰与亮白焰芯','6,500 KM/H','#ef6dfd')],
 '同一视角与姿态　·　模拟速度驱动颜色、亮度与长度')
 sheet('Geometry','轮廓与机身细节','V3.28　 /　 GF-290　 +　 19',[(k+'_'+ver,label,ver.upper() if ver=='19' else 'V3.28','#ff6459' if ver=='19' else '#8597a4')for k,label in [('Nozzle','副引擎喷瓣'),('Dorsal','机背与翼根'),('Wheel','前轮轮胎与轮毂')]for ver in ['v328','19']], '左栏为原网格和原机身材质，右栏为优化版　·　相同摄影机与布光')
 b.close()
