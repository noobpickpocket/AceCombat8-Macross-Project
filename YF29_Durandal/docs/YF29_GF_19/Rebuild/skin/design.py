"""YF-29 airframe skin. Authored in orthographic plan coordinates (aft, outboard).
One side only. A neutral silver value of 128 represents the skin plane."""
from pathlib import Path
import math
S=160
W,H=36*S,14*S
def line(d,w=.031,col=28):
    return f'<path fill="none" stroke="#{col:02x}{col:02x}{col:02x}" stroke-width="{w}" d="{d}"/>'
def bolt(x,y,r=.028):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="#393939"/><circle cx="{x}" cy="{y}" r="{r*.54}" fill="#c2c2c2"/>'
def row(x,y,dx,dy,n,r=.025):return ''.join(bolt(x+k*dx,y+k*dy,r)for k in range(n))
def frame(x,y,a,body):
    return f'<g transform="translate({x} {y}) rotate({a})">{body}</g>'
def hatch(x,y,L,B,a=0,lip=.028,ink=141,locks=True):
    # Clipped corners, a pressed flange, recessed seal and a flush lock.
    l=L/2;b=B/2;c=min(.087,B*.23,L*.2)
    d=f'M{-l+c} {-b}H{l-c}L{l} {-b+c}V{b-c}L{l-c} {b}H{-l+c}L{-l} {b-c}V{-b+c}Z'
    ans=f'<path d="{d}" fill="#{ink:02x}{ink:02x}{ink:02x}" stroke="#363636" stroke-width="{lip}"/>'
    if locks and L>.39 and B>.21:
        ans+=bolt(-l+.083,0,.031)+bolt(l-.083,0,.031)
    if locks and L>.74:
        ans+=line(f'M{-.13} {-b+.064}h.26',.032,76)
    return frame(x,y,a,ans)
def slot(x,y,l,b,a=0):
    return frame(x,y,a,f'<rect x="{-l/2}" y="{-b/2}" width="{l}" height="{b}" rx="{min(b*.36,l*.36)}" fill="#252525" stroke="#a4a4a4" stroke-width=".017"/><path d="M{-l*.32} {b*.27}h{l*.64}" stroke="#636363" stroke-width=".022"/>')
def bank(x,y,n,dx,dy,l,b,ang):
    return ''.join(slot(x+i*dx,y+i*dy,l,b,ang)for i in range(n))
def group(name,body):return f'<g id="{name}">{body}</g>'


def body(top):
    if top:
        a=line('M-15.65 0L-15.56 .24L-15.43 .391 M-14.76 0L-14.619 .313L-14.07 .364L-13.84 .513V.79 M-13.21 .05L-13.158 .172',.023,42)
        a+=hatch(-14.144,.151,.427,.197,6)+row(-15.33,.221,.194,.022,3,.022)
        a+=line('M-2.7 1.18L-2.23 1.496L-1.63 1.56L-1.315 1.888L-.843 2.012',.027)
        a+=hatch(-.806,1.342,.395,.177,12)
        a+=line('M.103 1.165L.621 1.26L1.493 1.336L1.964 1.587 M.42 .88L.553 .45L.977 .241H2.587L2.903 .083 M2.5 .25L2.817 .627 M3.607 .096L3.891 .453L4.344 .613L5.42 .558L5.819 .325')
        a+=hatch(1.508,.467,.77,.276)+row(2.052,.389,.19,0,3)
        a+=bank(2.385,1.193,4,.197,-.026,.29,.077,71)
        a+=hatch(4.079,1.535,.6,.254,-8)+hatch(5.492,.886,.742,.273,-15)
        a+=line('M-.74 2.75L-.386 2.489L.723 2.497L1.023 2.812 M1.527 2.846L1.758 2.545L1.902 1.969 M2.379 2.243L3.882 2.102L4.478 1.822 M4.916 2.664L5.326 2.767L6.329 2.753L6.531 2.538')
        a+=hatch(.375,2.743,.441,.194)
        a+=row(3.317,2.272,.183,-.041,3)+row(5.425,2.909,.193,0,4)
        a+=hatch(7.385,2.239,.528,.34,3)
        a+=line('M8.211 1.715L8.518 1.977V2.551L8.888 2.837 M9.449 2.113L9.886 2.543L10.158 2.524')
        a+=row(9.312,2.545,.19,.029,3)+hatch(12.626,.813,.614,.251,-14)
    else:
        a=line('M-15.656 0L-15.533 .306 M-14.508 0L-14.281 .305L-13.836 .38L-13.392 .731 M-5.131 .18L-4.982 .491L-4.386 .761 M-2.67 .69L-2.114 .339L-1.867 .081')
        a+=hatch(-14.09,.165,.364,.164,8)+hatch(-6.61,.485,.56,.24,-8)
        a+=line('M6.063 2.41L6.417 2.53',.027)

        a+=row(3.122,2.264,.151,0,3)
        a+=line('M10.396 1.745L10.599 2.185L10.462 2.88')
    a+=line('M-6.281 1.648L-6.103 2.122L-6.471 2.698',.024)+hatch(-5.707,1.934,.409,.171,-44,.025)
    return group('service-bays',a)

def wings(top):
    if top:
        a=line('M4.06 3.713L4.608 3.72L5.137 4.087H6.333L6.583 3.977 M5.477 4.084L5.99 4.731 M7.975 5.571L8.178 5.348H8.427')
        a+=hatch(5.514,3.762,.533,.236,-9)+row(5.672,4.216,.194,0,4)
        a+=row(6.941,4.339,.177,0,3)
    else:
        a=line('M5.224 4.026L5.599 4.429L5.935 5.185L5.927 5.494 M8.235 4.917L8.355 5.334L8.37 5.755L8.632 5.975H9.116')
        a+=hatch(6.052,4.398,.481,.276)+bank(6.73,5.739,4,.227,0,.324,.083,68)
    a+=line('M6.528 6.532L6.822 6.994L7.269 7.379L7.569 7.37L8.357 6.664 M6.813 6.988L6.254 7.471L6.203 8.106 M8.396 8.36L9.331 7.417L9.859 7.45',.025)
    a+=hatch(6.939,7.814,.58,.287,-4)+hatch(7.77,6.847,.365,.227,-40)
    a+=row(8.745,7.535,.157,-.153,4)+row(6.434,7.533,.128,-.099,3)
    a+=line('M2.403 12.486L3.166 12.283L3.84 11.474L4.721 11.361 M3.224 12.251L3.255 11.946 M3.79 11.531L3.609 11.23')
    a+=hatch(3.232,11.634,.546,.267,-46)+row(3.918,11.266,.189,-.023,4)
    return group('wing-access',a)

def pods(top):
    a=line('M.012 10.088L1.373 9.991L2.045 9.927L2.607 9.622L3.194 9.315 M2.621 9.627L2.947 9.988L2.817 10.761 M3.11 10.023L4.558 10.002L5.83 10.018L6.258 9.966')
    a+=hatch(2.463,10.129,.416,.235,-7)+hatch(3.247,10.418,.316,.453,1)
    a+=row(3.403,9.92,.312,0,4)+row(4.755,10.125,.312,0,4)
    a+=bank(5.604,10.554,3,.139,0,.361,.077,76)
    if top:a+=bank(5.621,9.434,3,.138,0,.391,.075,-75)
    else:a+=hatch(4.656,9.543,.711,.311)
    a+=row(6.121,10.155,.18,0,2)
    return group('outboard-engine-access',a)

def art(top):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-18 0 36 14" width="{W}" height="{H}"><rect x="-18" width="36" height="14" fill="#808080"/><g stroke-linecap="round" stroke-linejoin="round">'+body(top)+wings(top)+pods(top)+'</g></svg>'
