from pathlib import Path
from contact import render
import shutil
dest=Path('../../outputs/YF29_FGB_29/Preview')
for f,k in [(16,'F'),(128,'G'),(242,'B'),(337,'Dorsal'),(507,'GBay'),(530,'Aim'),(677,'BBay'),(699,'HeadTurn')]:
 shutil.copyfile(Path('still')/f'{f:04}.png',dest/(k+'.png'))
for n in ['home','move1','move2','move3','move4','move5','move6','move7','move8','inspect_head','inspect_gray','inspect_finL','inspect_finR','inspect_shoulder','inspect_boot','phone']:
 shutil.copyfile(Path(n+'.png'),dest/(n+'.png'))
def summary(name,title,items,cols=3,width=1560):
 page=dest/(name+'.html')
 css="""*{box-sizing:border-box}body{margin:0;background:#09131f;color:#edf6fc;font:19px 'Microsoft YaHei',sans-serif}header,footer{display:flex;align-items:center;gap:16px}header{height:84px;padding:0 28px;font-size:25px}header b{font:bold italic 28px Arial}header small{margin-left:auto;letter-spacing:2px;color:#93aabf;font:17px Consolas}article{display:grid;gap:3px}a{display:block;text-decoration:none;color:inherit;background:#0d1e2d}img{width:100%;display:block}footer{height:56px;padding:0 20px}i{color:#83efdc;font:600 17px Consolas}"""
 head=f'<!doctype html><meta charset=utf-8><title>YF-29 / {title}</title><style>{css}</style><header><b>YF-29</b>{title}<small>DURANDAL　 /　 29</small></header><article style="grid-template-columns:repeat({cols},1fr)">'
 page.write_text(head+''.join(f'<a href="{n}.png"><img src="{n}.png"><footer><i>{k}</i>{t}</footer></a>' for n,k,t in items)+'</article>',encoding='utf8')
 render(page,str(dest/(name+'.png')),width,170)
summary('Showcase','变形与可动机构',[('F','F','战机'),('G','G','半人形'),('B','B','人形'),('Dorsal','01','机背双炮'),('GBay','02','G 腿部弹舱'),('BBay','03','B 腿部弹舱')])
summary('Controls','交互检查',[('home','01','三形态变形'),('move4','02','转身追瞄'),('move3','03','弹舱开合'),('inspect_head','04','局部放大')],2,1460)
