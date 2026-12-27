from pathlib import Path
from contact import render
folder=Path('../../outputs/YF29_FGB_29/Preview')
def compare(file,title,items,cols=2,width=1420):
 s="""<!DOCTYPE html><html lang=zh-CN><meta charset=UTF-8>
 <style>*{box-sizing:border-box}body{margin:0;background:#0a1520;color:#f5faff;font:500 21px 'Microsoft YaHei',sans-serif}header,footer{display:flex;align-items:center;padding:0 28px;gap:18px}header{height:86px;font-size:26px;font-weight:600}i,b,em,small{font:700 23px Consolas;letter-spacing:1.4px;color:#7feae0}small{font:18px Consolas;color:#b7c7d3;margin-left:auto}main{display:grid;gap:3px}footer{height:66px}em{color:#a0afbf}img{display:block;width:100%}a{display:block;color:inherit;text-decoration:none;background:#101f2f}</style>"""
 s+=f'<title>{title} · YF-29</title><header><b>YF-29</b>{title}<small>DURANDAL &nbsp; / &nbsp; 29</small></header><main style="grid-template-columns:repeat({cols},minmax(0,1fr))">'
 for n,v,t in items:
  name=f'{n}_{v}.png';tag='em' if v==28 else 'i'
  assert (folder/name).is_file()
  s+=f'<a href="{name}"><img src="{name}"><footer><{tag}>V{v}</{tag}>{t}</footer></a>'
 s+='</main></html>'
 page=folder/(file+'.html');page.write_text(s,encoding='utf8')
 render(page,str(folder/(file+'.png')),width,210)
def pair(name,title,rows,width=1420):compare(name,title,[(k,v,t)for k,t in rows for v in (28,29)],width=width)
pair('HeadReview','头部与颈座',[('Head','F　机背与头周'),('Collar','B　下颌与颈座')],1420)
pair('PanelReview','侧条与胸甲',[('Rail','导轨下盖板与四联开孔'),('Deck','前胸折线与肩部锁扣')])
pair('TrimReview','机体细部',[('Bow','检修口'),('Shoulder','肩甲分色'),('Boot','踝关节')],1260)
compare('ReliefCheck','机身灰模与刻线检查',[('Relief',29,'F　侧向打光'),('ReliefB',29,'B　侧向打光')])
compare('Exterior','外观复核',[('Mask',29,'侧脸'),('Face',29,'面甲'),('Rail',29,'头侧'),('Tail',29,'机背'),('Rear',29,'后段'),('Pod',29,'副引擎')],3,1770)
