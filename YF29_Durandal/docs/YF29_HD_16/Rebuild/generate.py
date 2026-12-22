from finish import *
from flank import side,panels
from xml.etree import ElementTree as ET
def booster():
    return paint_shell()+seam("M36 302l14-4h33l6-5 M38 306l12 4h33l6 5 M50 333l34-3 5 4 M50 349l34 2 5-5",.29,'#070810','#f0f5ff')+fasteners([(36,304),(87,299),(87,309),(56,332),(84,349)],.39)
def svg(w,h,body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w*8}" height="{h*8}">'+body+'</svg>'
def save(key,w,h,paint):
    body=svg(w,h,paint);ET.fromstring(body)
    f=out/'SVG'/'Forms'/('mb290_'+key+'.svg')
    f.write_text(body,encoding='utf8')
    g=out/'Textures'/'Forms'/(f.stem+'.png')
    g.write_bytes(resvg_py.svg_to_bytes(svg_string=body,skip_system_fonts=True))
    im=Image.open(g);print(key,im.size,im.getextrema(),flush=True)
    assert im.size==(w*8,h*8)
if __name__=='__main__':
    for kind in ['SVG','Textures']:
        for f in (old/kind/'Forms').glob('*'):
            dst=out/kind/'Forms'/f.name
            if not dst.exists():shutil.copyfile(f,dst)
    for k in ['03','04','05','06','07']:
        w,h=Image.open(src/f'mb290_{k}.png').size
        save(k,w,h,badge(k) if k in ('03','04') else stencil(k))
    correction=defs()+side()+panels()+wing()+tail()+nose()
    (out/'Wing_and_trim.svg').write_text(svg(512,512,correction),'utf8')
    save('00',512,512,soft_skin()+booster()+correction)