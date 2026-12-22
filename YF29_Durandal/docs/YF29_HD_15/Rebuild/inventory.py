from pathlib import Path
import csv,sys,hashlib,json,xml.etree.ElementTree as ET
from PIL import Image
out=Path('../../outputs/YF29_HD_15')
rows=[]
for p in sorted((out/'SVG').rglob('*.svg')):
 k=p.relative_to(out/'SVG')
 png=out/'Textures'/k.with_suffix('.png')
 im=Image.open(png);w,h=im.size;im.verify()
 m=p.read_text('utf8');assert '<image' not in m and 'base64' not in m and f'width="{w}" height="{h}"' in m
 assert m.strip().endswith('</svg>')
 rows.append([k.parent.name,p.stem,w,h,p.stat().st_size,hashlib.sha256(png.read_bytes()).hexdigest()])
with (out/'Checks/maps.csv').open('w',encoding='utf-8-sig',newline='') as f:
 c=csv.writer(f);c.writerow(['set','sheet','width','height','SVG_bytes','PNG_SHA256']);c.writerows(rows)
uv=[]
for item in sorted((out/'Checks').glob('*_uv.json')):
 k=item.stem[:-3]
 for name,n,m,v,size in json.loads(item.read_text('utf8')):
  p=out/'UV'/k/(name+'.svg')
  assert ET.parse(p).getroot().tag.endswith('svg')
  uv.append([k,name,n,m,v,*size])
with (out/'Checks/uv.csv').open('w',encoding='utf-8-sig',newline='') as f:
 c=csv.writer(f);c.writerow(['scene','name','triangles','segments','sampling_outside_01','width','height']);c.writerows(uv)
assert len(uv)==len(list((out/'UV').rglob('*.svg')))==100 and len(rows)==61
print(len(rows),len(uv))
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>YF-29 贴图与 UV 索引</title>
<style>body{margin:0;background:#0d141e;color:#f4f6fc;font:14px/1.65 'Microsoft YaHei',sans-serif}main{width:min(1250px,92%);margin:38px auto}a{color:#a7dbf4;text-decoration:none}a:hover{text-decoration:underline}h1{margin:6px 0}p{color:#b2bac5}h2{color:#fc776f;font:21px Consolas;margin-top:36px}.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(245px,1fr));gap:18px}article{background:#182433;padding:12px;border-radius:4px}img{display:block;object-fit:contain;width:100%;height:140px;background:#333f4b}b{display:block;overflow-wrap:anywhere;margin:9px 0;font:14px Consolas}summary{cursor:pointer;color:#f4f6fc}details{padding:8px 0}details a{display:inline-block;margin-right:20px}small{color:#a5b7c7}h3{margin-top:32px}</style>
<main><a href="index.html">← 模型对比</a><h1>YF-29　贴图与 UV</h1><p>61 张贴图　/　100 份 UV 线稿。部分 8K 数据图的 SVG 超过 100 MB，查看细节请先打开 PNG。</p><h3>UV 线稿</h3>"""
for group in sorted(set(r[0]for r in uv)):
 html+=f'<details><summary>{group}　·　{sum(r[0]==group for r in uv)} 份</summary>'+''.join(f'<a href="UV/{k}/{n}.svg">{n}</a>' for k,n,*_ in uv if k==group)+'</details>'
for group in ['Forms','StageA','Stage3','FG03','Cockpit14']:
 html+=f'<h2>{group}</h2><div class="grid">'
 for k,n,w,h,weight,_ in rows:
  if k!=group:continue
  png=f'Textures/{k}/{n}.png';svg=f'SVG/{k}/{n}.svg'
  html+=f'<article><a href="{png}"><img alt="{n}" loading="lazy" src="{png}"></a><b>{n}</b><a href="{png}">PNG　{w} × {h}</a>　　 <a href="{svg}">SVG</a> <small>{weight/1e6:.2f} MB</small></article>'
 html+='</div>'
(out/'Atlas.html').write_text(html+'</main></html>',encoding='utf8')