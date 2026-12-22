"""Hand-drawn livery details and vector tracing for the local YF-29 input sheets."""
from plates import *
import vtracer,re,cv2
from fairing import paint_shell,enamel
def trace(f,detail=9,colors=6,mode='polygon',speckle=2):
    c=vtracer.Config(mode=mode,color_precision=colors,filter_speckle=speckle,corner_threshold=45,length_threshold=2.5,layer_difference=detail,path_precision=2,splice_threshold=42)
    s=c.convert_bytes(f.read_bytes())
    return s[s.index('>',s.index('<svg'))+1:s.index('</svg>')]
def fade(name,levels,rad=False):
    start='radialGradient' if rad else 'linearGradient'
    props='cx=".5" cy=".38" r=".62"' if rad else 'x1="0" x2="0" y1="0" y2="1"'
    return f'<{start} id="{name}" {props}>'+''.join(f'<stop offset="{x}" stop-color="#{c}"/>' for x,c in levels)+f'</{start}>'
def rect(w,h,fill,x=0,y=0):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}"/>'
def bands(a):
    h,w,_=a.shape
    if np.all(a==a[0,:,:]):
        stops=[0,*list(np.where(np.any(a[0,1:]!=a[0,:-1],axis=1))[0]+1),w]
        return ''.join(rect(r-l,h,'#'+bytes(a[0,l,:3]).hex(),l)for l,r in zip(stops,stops[1:]))
    assert np.all(a==a[:,0:1,:])
    return fade('ramp',[(round(y/(h-1),4),bytes(a[y,0,:3]).hex()) for y in [*list(range(0,h-1,8)),h-1]])+rect(w,h,'url(#ramp)')
def linework(name,d,w=.42):
    return f'<g id="{name}" fill="none" stroke-linejoin="round" stroke-linecap="round"><path d="{d}" transform="translate(0 {w*.65})" stroke="#f0f5ff" stroke-opacity=".28" stroke-width="{w*.58}"/><path d="{d}" stroke="#070810" stroke-width="{w}" stroke-opacity=".81"/></g>'
def bolts(points,r):
    return '<g id="fasteners">'+''.join(f'<g transform="translate({x} {y})"><circle r="{r}" fill="#05070c" fill-opacity=".9"/><circle r="{r*.7}" fill="#888e96" fill-opacity=".68"/><path d="M{-r*.6} 0h{r*1.2}" stroke="#191b23" stroke-width="{r*.45}"/></g>' for x,y in points)+'</g>'
def hull(f):
    base=re.sub(r'#[a-fA-F0-9]{6}',enamel,trace(f,8,6,'polygon',1))
    cover='<g id="paint" fill="#9f2027" fill-opacity=".36"><path d="M6 495l67-64h73l22 49 7 8-35 11z M15 428l62-67h60l-26 19-10 22 9 11-37 8z M175 452l67-75 25 11-23 46-31 21z M264 445l53-73 16 3 12 43-15 13-20 14z"/></g>'
    panel='M13 493h93l6 5 M24 482h50l13-13h13l11 21 M38 469h30l15-15 M52 455h23l10-10h-5 M65 443h13l10-10h51l15 35 M113 434l-17 18 14 12h38 M118 438l-14 14 11 8h26 M27 424h16v-16h18l8-12h19 M43 403h31l9-10h19 M52 394h21l10-11h22 M62 383h13l7-8h27 M73 372h42l9-9 M207 422l13 9 15-2 13-27-6-10 M287 428l19 7 15-14 8-28 M231 459l9 9 52 5 8-7 M249 488l53 7 7-9h22 M36 302l14-4h33l6-5 M38 306l12 4h33l6 5 M50 333l34-3 5 4 M50 349l34 2 5-5 M196 298l-2 56 M226 299l4 55 M259 215v32 M402 230v48 M300 168l21 1 22 13-31 2 M153 42l3 26 8 6 9-4 3-26 M140 102h50 M149 113h35'
    needles='M202 442l40-60 M280 434l37-56 M347 98l13-21'
    screws=[(23,489),(49,465),(67,448),(84,436),(132,435),(145,459),(40,416),(70,385),(83,365),(94,365),(105,365),(246,396),(236,426),(219,441),(324,389),(312,416),(301,435),(36,304),(87,299),(87,309),(56,332),(84,349),(182,358),(214,359),(240,360),(142,97),(184,99),(161,83),(166,83)]
    stencils='<g id="stencils" fill="#e6c7a3" opacity=".75">'+''.join(f'<path d="M{x} {y}h3v.42h-3z m0 .9h4.6v.32h-4.6z m0 .74h2.25v.38h-2.25z"/>' for x,y in [(118,465),(214,432),(303,425),(68,389),(65,479),(105,309),(153,93)])+'</g>'
    return '<g id="traced_base">'+base+'</g>'+cover+paint_shell()+linework('service_panels',panel,.29)+f'<path id="pinstripes" d="{needles}" fill="none" stroke="#e8d9c4" stroke-width=".66" opacity=".82"/>'+bolts(screws,.39)+stencils
def weapon():
    bg=fade('coat',[(0,'42382d'),(.28,'393327'),(.5,'40362b'),(.88,'362f27'),(1,'42382e')])+fade('rail',[(0,'30313a'),(.5,'20222b'),(1,'171920')])+fade('power',[(0,'8eff99'),(.65,'1bd846'),(1,'087731')],True)
    s=bg+rect(1024,512,'url(#coat)')
    s+='<g id="rails" fill="url(#rail)"><path d="M0 0H1024V37H782L640 32H0Z M313 212l5-4h246l27 16h43v12l66 6 106-9v18l-77 7v19H608v-20h-13v-4H444l-12-18h-72v9h-47z M844 248l24-1 7 10h149v147H825l-1-76z M8 501l-1-18 7-14 927 12 58 18 1 10H93z M623 173l42-29h25l12 25-39 39h-24z"/></g>'
    s+='<g id="thermal_fins" fill="#101117">'+''.join(rect(6,28 if i<700 else 32,'#101117',i,1) for i in range(7,1020,15))+'</g>'
    s+='<path id="oxide_panels" d="M0 29H354l82 15-12 16-28 7-70-10H0z M0 148h145l51 9h140v30H0z M295 156v-9l9-8h40l88-18 16 16-98 19z M785 41h42v92h-42z M927 37h97v113l-97-37z M618 315h167v40l-152-22z M4 249h45v156H4z M7 416l43-10 11 17v15l25 6 3 12 44 3 797 10 66-4 4 14-870-8L7 459Z M966 175l19-24 11-6 23 9-12 24-26 7z M922 212l30-26 10 12-9 12-13 6z" fill="#492e2d" stroke="#211d21" stroke-width="1.15"/>'
    s+=linework('gunpod_skin','M69 97v-9l17-18h92l15-7h34l18 6h145l80 20-48 20h-81l-16 2-19 11h-74l-65-14H97z M470 89H742l28 28v17 M81 98l14-20h92l15-8h22 M648 318l125 1v29 M843 292l11-27h73l13 14h80 M837 345h163l16 16 M850 396v-40h95l26 32h47 M351 219h168l18 14h48 M615 261h61l11-8 M94 471l20 20h356l9 8h355 M202 151h71 M836 42v80l37 34h42',1.12)
    s+='<g id="ports"><ellipse cx="508" cy="177" rx="28" ry="20" fill="#302923" stroke="#1e1919"/><ellipse cx="508" cy="177" rx="20" ry="13" fill="url(#rail)" stroke="#17151a" stroke-width="2"/><ellipse cx="322" cy="128" rx="9" ry="6" fill="#16171d"/><rect x="368" y="182" width="81" height="17" rx="8.5" fill="#15161b"/>'+''.join(f'<path d="M13 {y}l27 6v12l-27 6z" fill="#151519"/>'for y in range(256,405,30))+''.join(f'<path d="M{977-i*4} {201+i*4.8}l41 13" stroke="#14151b" stroke-width="3.5"/>' for i in range(6))+'</g>'
    s+='<g id="emitter" fill="url(#power)"><ellipse cx="26" cy="200" rx="14" ry="7"/><path d="M67 305l3-29 22-7 20 50z"/></g>'
    return s+bolts([(x,y) for x,y in [(636,174),(668,154),(683,154),(689,169),(647,198),(660,198),(492,161),(527,192),(84,92),(181,80),(304,109),(425,97),(801,53),(813,124),(874,275),(1003,275),(842,392),(952,379),(329,226),(557,223),(626,268),(717,266),(159,488),(344,489),(516,490),(747,491)]],1.8)