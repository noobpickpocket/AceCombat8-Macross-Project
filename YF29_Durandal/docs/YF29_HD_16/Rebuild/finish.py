"""Redraw the livery. Preserve the low-frequency original colour as a soft field.
All marks and structural lines in the refinished zones are independent vector objects."""
from pathlib import Path
import sys,shutil,collections,os
import numpy as np
from PIL import Image
sys.path.extend(['../hd15/vendor','../hd15'])
from markings import straight_mark,stencil,badge
from fairing import paint_shell
import resvg_py
src=Path('../hd15/input/forms')
out=Path('../../outputs/YF29_HD_16')
old=Path('../../outputs/YF29_HD_15')
def soft_skin():
    cache=Path('body-base.txt')
    if cache.exists():return cache.read_text('utf8')
    rgb=np.asarray(Image.open(src/'mb290_00.png').convert('RGB'),int)
    # Original shading only. Remove block artifacts with a sub-texel SVG Gaussian.
    q=(rgb+3)//6
    key=q@np.array([65536,256,1])
    runs=collections.defaultdict(list)
    for j,row in enumerate(key):
        changes=[0,*list(np.nonzero(np.diff(row))[0]+1),512]
        for x,end in zip(changes,changes[1:]):
            runs[int(row[x])].append(f'M{x} {j}H{end}v1H{x}Z')
    lines=['<defs><filter id="pigment" color-interpolation-filters="sRGB" filterUnits="userSpaceOnUse" x="-2" y="-2" width="516" height="516"><feGaussianBlur stdDeviation=".55"/></filter></defs><rect width="512" height="512" fill="#07090c"/><g id="base-tone" filter="url(#pigment)" shape-rendering="crispEdges">']
    for k,paths in runs.items():
        if k==0:continue
        col=''.join('%02x'%min(255,6*((k>>s)&255)) for s in [16,8,0])
        lines.append(f'<path fill="#{col}" d="{"".join(paths)}"/>')
    lines.append('</g>');base=''.join(lines)
    cache.write_text(base,encoding='utf8');return base
def grad(name,colors,axis='x1="0" x2="0" y1="0" y2="1"'):
    return '<linearGradient id="'+name+'" '+axis+'>'+''.join(f'<stop offset="{f}" stop-color="#{c}"/>' for f,c in colors)+'</linearGradient>'
def seam(d,width=.32,ink='#370d14',bright='#e7978d'):
    return f'<g fill="none" stroke-linecap="butt" stroke-linejoin="miter"><path d="{d}" transform="translate(0 .29)" stroke="{bright}" stroke-width="{width*.8}" opacity=".46"/><path d="{d}" stroke="{ink}" stroke-width="{width}"/></g>'
def fasteners(points,r=.34):
    return '<g>'+''.join(f'<circle cx="{x}" cy="{y}" r="{r}" fill="#181822"/><circle cx="{x}" cy="{y}" r="{r*.56}" fill="#a5a29c"/>' for x,y in points)+'</g>'
def defs():
    return '<defs>'+grad('wing',[(0,'58101a'),(.077,'81171e'),(.33,'901c22'),(.77,'87151b'),(.94,'751016'),(1,'5c1018')])+grad('inner',[(0,'54101b'),(.44,'7e141c'),(1,'981a28')],'x1="0" y1="1" x2="1" y2="0"')+grad('edge',[(0,'b3b4b0'),(.5,'cbc8c5'),(1,'acacac')])+grad('graphite',[(0,'292b2f'),(.45,'171b20'),(1,'0e1217')])+grad('titanium',[(0,'646363'),(.5,'35383b'),(1,'1b1d22')])+'</defs>'
def wing():
    skin="""<g id="wing-skin">
    <path fill="url(#wing)" d="M5 494L12.6 485.5L31.9 475.3L64.7 440.8L75.5 428.6L146.2 429.6L167.8 474.3L164.9 479.8L156.7 493L154.7 498.8L125 498.55L28.8 495.1Z"/>
    <path fill="url(#inner)" d="M5 494L13 486L32.7 476.25L49 476L113 491.5L122 496.5L28.8 495.1Z"/>
    <path fill="#440812" opacity=".64" d="M6 494L31 492.8L49 486.4L102 485.2L111 495.4L30 494.2Z"/>
    <path fill="url(#edge)" d="M149.4 430.6L168.9 430.6L165 437.6L162 439L171 461.2L178.9 472L163.4 486.9L159.2 488.8L169.8 474.3Z"/>
    <path fill="url(#graphite)" d="M144.95 429.6L149.4 430.6L170.1 474.6L166.9 478.5L149.15 441.5Z"/>
    <path fill="#420e16" opacity=".45" d="M76 430L144.96 430L148.3 436.1L71 436.1Z"/>
    <path fill="url(#wing)" d="M13.5 428.8L14.4 421.3L33.6 407L55.6 376.8L68.4 360.5L133 360.5L143.25 379.5L161.4 415.2L127.3 417.2L67 419Z"/>
    <path fill="url(#edge)" d="M133.2 361L149.5 361L171 399.4L172 413.2L151.2 409.1L136.5 414.1L112.4 414.1L101.4 402.4L107.5 394.4L102.5 385.5Z"/>
    <path fill="#151822" d="M146.6 362L149 362L170.1 403.8L167.7 403.8Z"/>
    </g>"""
    # Keep the central panel clear. The airframe markings sit on their own layer.
    skin+=seam('M31.4 476.2L67.3 476.2L73.5 481.7L99 481.7L110.5 496.7 M37.5 470.7H67.4L83.4 440.2L78 435.4H72.35 M45.7 462.1H71.8 M53.3 454.2H76.1 M60.6 446.5H80.1 M68.6 438H80.7 M98.8 472L98.8 482 M104.4 462.7H116.4L130 497.5 M113.1 436.1H141.1L145.6 442.3 M35 408.7H69.7L87.9 370.8L82.7 364 M41 401.1H73.4 M47 393.3H77.1 M52.5 385.5H81 M58.7 377.6H84.6 M64.5 369.3H86.7 M88 370.8H119.5',.37)
    skin+=fasteners([(78,444.4),(73.7,451.8),(69.7,460),(65.6,468.5),(61.6,474.2),(77.8,479.9),(113,466),(126,493.4),(40.3,406.5),(55,390),(70,366),(83,379.3),(77.9,390.5),(71.3,404.1)],.31)
    skin+='<path fill="#9f1758" d="M78 466.2h7l-1.4 1.3H77Z M92 390h7l-1.4 1.3h-6Z"/>'
    return skin+straight_mark()
def tail():
    return """<g id="tailplanes">
    <path d="M173 453L194 440L239.8 376.4L250 379.6L267 390.2L266 406L250 437L223 451.5L227.4 457Z" fill="url(#wing)"/>
    <path d="M250 444L274.9 429.8L314.7 371.1L329.5 373.8L346 400L333.8 426L305.2 444L312 450.5Z" fill="url(#wing)"/>
    <path fill="url(#graphite)" d="M186.8 445L235 376L240.5 376.6L194.7 445Z M264 437.5L308.5 372.2L315.7 370.9L272.2 433Z"/>
    <path stroke="#c6c9c9" stroke-width=".97" d="M200.1 442.3L241 381.3M279 434.3L317.4 376.8"/>
    <path fill="#7e161d" d="M234.2 449L246 441.6L270 450.4L311 453.3L341 452.6L327.4 473L240 473.2Z M240 490.6L254.4 479L334 483.3L342 488L329.6 506.9L238.8 506.8Z"/>
    </g>"""+seam('M241 386.1L249.2 390.8L236 424.4L251.6 431.3 M320.5 380.8L328.2 385.9L315 417.6L332.4 424.6 M328.4 454.1L320.2 470.5L250 468.6 M332 486.1L323 501.1L253 500.2',.45)+fasteners([(250.4,397),(240.1,423),(329.3,392),(318.8,416)],.79)
def nose():
    return """<g id="nose">
    <path fill="url(#edge)" d="M344.5 400.6L379.1 395.8L399 397L420.5 396L464.8 385.1L470.5 397.6L459 411.6H408.3L381.2 417.1L346 418.1Z"/>
    <path fill="url(#graphite)" d="M364.1 413.4L401 406.8L436.4 401.2L451.4 410L422.2 410.5L403.4 412.3L382 417.6H363Z"/>
    <path fill="url(#edge)" d="M425.6 402.5L429.4 401.9L439.4 409L435.4 409.2Z M433.5 401.2L437.3 400.6L447.2 408.1L443.2 408.2Z"/>
    <path fill="url(#edge)" d="M344.4 418.8L407.2 416.6L409 425.5L397 439.5L346 442.4Z"/>
    <path fill="url(#titanium)" d="M351 430.6L386 425.2L397.5 427L352.4 433Z"/>
    <path fill="url(#edge)" d="M414 451.4L424 452L435 442L458 442L465.2 450.2L466.5 503.4L452.4 509L433.7 504.7L430.3 463L423.5 465L425.6 507L417.4 505.3Z"/>
    <path fill="#434449" d="M424.1 451.9L433.9 456.7L431.5 460.6L422.3 458.1Z M432.9 462L455.2 480L463.2 479.6L456.3 482.9Z"/>
    <path fill="url(#edge)" d="M466 506.9L470 485.3L485 464.8L495.1 451.7L502 457L511 476.7V509Z"/>
    <path fill="#1b2027" d="M468.1 484.4L476.7 487.8L471.3 480Z"/>
    <circle cx="495.5" cy="492.6" r="2" fill="#22242a"/>
    </g>"""+seam('M346 410L392 405L406 401.2L437.2 397L462.4 390.8 M381.1 398L381.3 405.7 M406 397V401.4 M446.1 396L452.6 402.8L468 402.4 M349.3 424.3L402.4 421.7 M430.3 453L460.7 476 M445.3 445L463.1 461.7 M450.5 447.9L463.1 457.5 M495.5 453L495.5 507 M495.5 478L491 481L495.5 482.9',.33,'#393c44','#f1f1ee')+fasteners([(364,406.2),(403,399.3),(461.3,395.2),(354,428.1),(398,420.1),(434.7,451.6),(494.05,467.8),(494.05,498.1)],.43)