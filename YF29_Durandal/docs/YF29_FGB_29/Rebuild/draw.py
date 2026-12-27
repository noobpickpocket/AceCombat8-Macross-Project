"""Manually constructed paths in the native 4096 UV coordinate system.
The second SVG stores (height+128, roughness, metal). Paint has zero relief."""
patches=[]
paint=(0,74,20);dark=(0,92,14);rim=(8,80,136);cut=(-29,105,64);floor=(-60,133,85)
class Patch:
 def __init__(self,name,part,rect):
  self.name=name;self.part=part;self.rect=rect;self.defs=[];self.items=[]
  patches.append(self)
 def grad(self,xy,colors):
  name='g'+str(len(self.defs))
  x,y,u,v=xy
  self.defs.append(f'<linearGradient id="{name}" gradientUnits="userSpaceOnUse" x1="{x}" y1="{y}" x2="{u}" y2="{v}">'+''.join(f'<stop offset="{i/(len(colors)-1):.4f}" stop-color="#{c}"/>' for i,c in enumerate(colors))+'</linearGradient>')
  return 'url(#'+name+')'
 def path(self,d,c,m=paint,w=0):self.items.append(('path d="'+d+'"',c,m,w))
 def box(self,x,y,w,h,r,c,m=paint,rot=0):
  self.items.append((f'rect x="{x-w/2}" y="{y-h/2}" width="{w}" height="{h}" rx="{r}" transform="rotate({rot} {x} {y})"',c,m,0))
 def oval(self,x,y,w,h,c,m=paint):
  self.items.append((f'ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}"',c,m,0))
 def svg(self,mode='paint',ss=1):
  x,y,w,h=self.rect
  s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{w*ss}" height="{h*ss}" viewBox="{x} {y} {w} {h}">\n'
  if mode=='paint':s+='<defs>'+''.join(self.defs)+'</defs>\n'
  for tag,c,m,l in self.items:
   if mode=='surface':c=('%02x%02x%02x'%(128+m[0],m[1],m[2]))
   color=c if c.startswith('url') else '#'+c
   attr=f'fill="none" stroke="{color}" stroke-width="{l}" stroke-linejoin="round" stroke-linecap="round"' if l else f'fill="{color}"'
   s+=f'<{tag} {attr}/>\n'
  return s+'</svg>'
def pin(p,x,y,r,ang=0):
 p.oval(x,y,r,r,'32363e',cut);p.oval(x,y,r*.72,r*.72,'8c9199',(0,80,140))
 p.box(x,y,r*1.02,max(.52,r*.26),.16,'191d25',(-33,86,90),ang)
def slot(p,x,y,w,h,angle=0):
 p.box(x,y,w+2.0,h+1.9,(h+1.4)*.43,'686d74',(-11,91,117),angle)
 p.box(x,y,w+1,h+1,(h+.7)*.42,'3b3e44',(-24,91,101),angle)
 p.box(x,y,w,h,h*.4,'11151b',floor,angle)
 p.box(x,y,w-1.15,h*.42,h*.16,'292d33',(-53,91,121),angle)
def seam(p,d,light='c2c6c9',low='505660',width=1.67):
 p.path(d,light,(9,75,60),width*2.6)
 p.path(d,low,(-36,99,72),width*1.3)
 p.path(d,'353c44',(-43,104,45),width*.44)
# 4x linear resolution. The original emissive masks remain on UV0.
def full(p,c,m=paint):
 x,y,w,h=p.rect;p.box(x+w/2,y+h/2,w,h,0,c,m)
def metal(d):return (d,82,149)
def groove(p,d,w=1.35):seam(p,d,'646e78','242e37',w)
def screw(p,x,y,r=2.05,a=-38):
 p.oval(x,y,r+1,r+1,'424850',(-27,90,86));p.oval(x,y,r+.4,r+.4,'b2b6b9',metal(4));pin(p,x,y,r,a)
def rings(p,x,y,ratio,rs):
 for r,c,h in rs:p.oval(x,y,r,r*ratio,c,metal(h))
p=Patch('01_Mandible','atamaShape',(3290,2520,270,300))
full(p,p.grad((3366,2522,3462,2805),['838a90','a6aaaf','a5a9af','8a9095','646c76']))
p.path('M3287 2520H3560V2552L3458 2533L3304 2609L3391 2617L3396 2636L3336 2664L3385 2669L3331 2698L3316 2821H3289Z','181d24',dark)
p.path('M3383 2747L3418 2714L3410 2686L3402 2680L3405 2673H3427L3444 2714Z','4d535b',(-17,83,97))
p.path('M3383 2747L3420 2715L3412 2685L3405 2679L3407 2676H3425L3441 2713Z','111820',(-40,94,54))
p.path('M3412 2680H3421L3434 2710L3426 2714Z','333b44',(-29,82,125))
slot(p,3441,2608,20,4.1,-37)
seam(p,'M3508 2538L3481 2608L3451 2631H3415L3393 2650 M3551 2571L3488 2705L3473 2711L3440 2771L3411 2808','bec4c9','616773',1.05)
screw(p,3457,2636,2.15,44)
p=Patch('02_Collar','kubi_baseShape',(1240,2052,370,246))
full(p,p.grad((1348,2064,1426,2292),['0f1319','21262d','373b42','1e242a','131820']),(0,96,86))
p.path('M1262 2050H1498L1481 2101L1436 2137L1406 2161L1314 2131L1274 2112Z','10151c',(-10,102,73))
p.path('M1360 2051H1495L1471 2101L1411 2144L1320 2125L1309 2106Z','080c11',(-23,123,44))
p.path('M1518 2050L1492 2099L1499 2128L1583 2074V2050Z','161b20',(-20,101,74))
p.path('M1599 2063L1572 2107L1516 2164L1486 2168L1456 2262L1449 2297H1611V2063Z','151a20',dark)
groove(p,'M1251 2133L1362 2174L1410 2183L1449 2168L1492 2135L1526 2116L1599 2059',1.28)
groove(p,'M1301 2291L1302 2246L1321 2217L1402 2229L1434 2220L1451 2195L1463 2190L1482 2163L1544 2139',1.12)
p.path('M1341 2228L1403 2236L1420 2231L1414 2263L1361 2277L1334 2263Z','242c33',(6,85,106))
for j in range(4):slot(p,1350+j*15,2247+j*.5,14,3.6,-58)
for x,y in [(1323,2226),(1441,2199),(1460,2146),(1297,2177),(1521,2128),(1416,2168),(1445,2242)]:screw(p,x,y)
p=Patch('03_Sternum','mune3Shape',(1590,1220,290,342))
w=p.grad((1665,1395,1871,1403),['868d93','aaaeb2','b7bbbf','c5c9cc','bfc3c6'])
p.path('M1663 1230L1786 1296L1879 1378V1555L1667 1530Z',w)
p.path('M1663 1230L1747 1267L1791 1300L1850 1357L1837 1360L1737 1292L1663 1266Z','292f36',dark)
p.path('M1761 1294L1826 1343L1815 1440L1838 1504H1880V1512H1830L1800 1430L1779 1401Z','191f27',dark)
p.path('M1799 1320L1826 1342L1814 1443L1806 1410Z','83161a')
seam(p,'M1703 1292L1751 1300V1508H1680 M1751 1300L1874 1399 M1751 1508H1830','b3b9bd','464e58',1.25)
p.path('M1832 1508H1876','191e27',(-21,92,66),1.35)
seam(p,'M1689 1328L1702 1315H1739L1743 1319V1451L1734 1460H1681','a4abb0','545e67',1.12)
for x,y in [(1737,1321),(1737,1448),(1760,1314),(1760,1499),(1857,1396)]:screw(p,x,y,1.58,38)
for j in range(4):slot(p,1714+j*35,1531+j*3,15,2.4,4.8)
p=Patch('04_ShoulderLocks','mune_l_neck_coverShape',(1020,2570,320,275))
full(p,p.grad((1083,2620,1242,2768),['b4b8bb','a7aaae','8f969c','686f76','797e84']))
p.path('M1019 2570H1034L1047 2593L1086 2654L1179 2821L1184 2845H1019Z',p.grad((1027,2616,1155,2795),['4b1011','71171a','791b20','4f0d11']))
p.path('M1145 2567H1174L1163 2635L1148 2628Z M1206 2570L1210 2657L1229 2638L1230 2570Z','272b30',dark)
seam(p,'M1046 2628V2764L1138 2798','8d2628','471216',1.5)
seam(p,'M1210 2687L1230 2646H1327 M1188 2818L1198 2743L1210 2733V2687','a0a7ac','484e58',1.32)
rings(p,1101.5,2674,.797,[(28.4,'5b616b',-16),(27,'171e25',-38),(25.6,'aeb3b9',10),(24,'515963',10),(21.6,'1b2029',-24),(19,'808c94',0),(18,'313944',1)])
p.box(1101.5,2674,30,6.4,1.4,'77818a',metal(3),-24)
p.box(1101.5,2674,28.6,4.6,.9,'12171d',floor,-24)
for x,y in [(1053,2759),(1176,2793),(1203,2750)]:screw(p,x,y,2.1,22)
p=Patch('05_Dorsal','seShape1',(0,0,278,676))
p.path('M0 418H84L84 648L0 635Z',p.grad((8,418,8,627),['bec2c7','c7cace','caced0','c2c5c8','b3b7ba','90979c']))
p.path('M0 513L7 530L22 576L41 601L7 582H0Z','771518')
p.path('M79 429L91 444L113 476L128 592L94 651L76 668L80 540Z','131820',dark)
p.path('M79 451L97 479L103 575L82 629Z','323c46',(0,85,135))
seam(p,'M83 397L79 451L78 501L64 518V583L53 596','c8ccd0','656d77',1.04)
seam(p,'M0 612L47 616L67 630','a0a5a9','636a72',.96)
for x,y in [(70,496),(58,521),(59,581),(47,607)]:screw(p,x,y,1.52,-45)
p.path('M107 418L154 435L167 457L193 484L194 520L175 573L126 623L112 607L110 553Z',p.grad((110,478,180,490),['757e88','9099a1','a8b0b6','abb2b7','b2b7ba']))
seam(p,'M118 396L155 424L167 467L194 488L219 489 M141 599L128 580V535L145 513L161 512','c1c8cf','59616b',1.1)
for y in [424,435,446,457]:
 p.box(121,y,21,7,2,'aeb6be',(-12,81,62))
 p.box(121,y,18,4.5,1.6,'656f79',(-26,96,89))
 p.box(121,y,16,2,1,'384551',(-45,135,78))
for x,y in [(146,522),(135,579),(160,462)]:screw(p,x,y,1.6)
p=Patch('06_TempleRails','r_tunoShape',(3480,2285,395,486))
for cx in [3600,3702]:
 p.box(cx,2561,98,426,4,p.grad((cx-48,2500,cx+48,2500),['737c83','afb5ba','c0c6ca','afb4b7','798188']))
 p.box(cx,2542,9,396,1.8,'11171f',(-33,100,66))
 p.box(cx,2546,4,390,1.4,'3d4852',(-24,81,136))
 for y in [2421,2639]:
  for w,h,c,z in [(23,61,'868c92',6),(21,59,'161f26',-22),(17,54,'48515a',-25),(15,52,'18212a',-38)]:p.box(cx,y,w,h,w*.25,c,metal(z))
  for sign in [-1,1]:p.box(cx,y+sign*21,12,1.5,.4,'515e68',metal(-17))
 for y in [2471,2590,2704]:
  for side in [-1,1]:p.path(f'M{cx+side*6} {y}l{side*17} 0l{side*10} -10h{side*15}','747d83',(-15,79,110),.93)
for x,y in [(3798,2545),(3797,2697)]:
 p.box(x,y,84,145,5,p.grad((3754,y,3841,y),['798087','a3a9af','afb5b8','80898e']))
 p.box(x,y,33,59,8,'747f88',(-9,82,70))
 p.box(x,y,26,50,7,'161c24',(-30,97,52))
 p.box(x,y,22,46,6,'353d47',(-25,93,106))
 for a in [-1,1]:screw(p,x,y+a*10,3.2,30*a)
p=Patch('07_Neck','kubiShape',(3840,693,250,197))
full(p,p.grad((3850,710,4069,807),['1c2228','333b43','0a1015','1a2026','303943']),(0,91,102))
groove(p,'M3851 747L3898 764L3931 750L3999 749L4028 796L4074 803 M3910 870L3916 812L3946 796L4004 811L4021 881',1.15)
for j in range(5):slot(p,3923+j*17,773,16,4,-55)
for x,y in [(3895,772),(4009,784),(4010,856),(3935,844)]:screw(p,x,y,2.4)
p=Patch('08_Optics','atamaShape',(3805,165,150,230))
full(p,'0a1222',dark)
p.path('M3813 245L3883 175L3933 166L3951 197L3916 304L3865 378L3812 391Z',p.grad((3903,172,3845,383),['3479ed','2061dc','093db3','092765']),(0,43,40))
p.path('M3818 247L3886 179L3933 170L3945 193','629bf5',(5,51,43),1.6)
p.path('M3820 377L3863 366L3904 306','164395',(-9,56,81),1.4)
p=Patch('09_Cheek','atamaShape',(3914,269,178,186))
full(p,p.grad((3925,319,4083,361),['12191c','2f3841','11181e','1c2329']),(0,88,95))
p.path('M3922 328L3988 344L4051 322L4086 296L4046 347L4030 349L4035 391L3984 439L3951 445L3998 401L4014 366Z',p.grad((3937,333,4059,399),['515e66','a3abb2','8e939a','626e76']))
groove(p,'M3988 440L4029 391L4025 346L4049 337',1.1)
p=Patch('10_Nape','kubiShape',(3922,556,105,132))
full(p,p.grad((3927,591,4015,605),['181f24','0c1217','1e252a','323840']),(0,98,80))
p.path('M3922 593L3973 642L4026 653L4025 672L3945 671Z','414b55',metal(0))
groove(p,'M3924 600L3972 647L4025 659',1.06)
p=Patch('11_Strut','kubiShape',(3620,1355,78,102))
full(p,p.grad((3631,1364,3685,1383),['141b21','394149','171e24','11181d']),metal(0))
p.path('M3639 1356L3641 1397L3671 1435','666f78',metal(7),3.4)
p.path('M3643 1356L3645 1397L3675 1435','080f16',(-22,105,65),1.65)
p=Patch('12_Access','henkei2Shape.001',(3508,3102,178,100))
rings(p,3626,3160,1,[(23,'c1c6ca',0),(21.6,'424951',-21),(20.6,'10161b',-38),(19.3,'939ba2',11),(18.2,'59606a',8),(16.4,'272f39',-8),(14.8,'151920',-28),(9.2,'78838e',-13),(8.5,'2c353c',-17),(6.1,'212830',-30)])
for x,y in [(3613,3147),(3639,3173),(3613,3173),(3639,3147)]:pin(p,x,y,1.33,45)
slot(p,3626,3160,8.9,1.8,-40)
offset=[(1,2),(276,2),(650,2),(281,256),(1,306),(285,536),(688,350),(688,553),(688,807),(852,554),(874,809),(843,696)]
tiles=[]
for p,(x,y) in zip(patches,offset):
 a,b,w,h=p.rect
 assert x+w<1024 and y+h<1024
 for _,_,W,H,X,Y in tiles:assert x+w<X or y+h<Y or X+W<x or Y+H<y
 tiles.append((a,b,w,h,x,y))


# Extra checks on the two nozzles and shoulder skins, UV1 at twice the stock density.
detail_patches=patches
detail_tiles=tiles
patches=[]
p=Patch('13_Forefoot','l_tsume_coverShape',(2070,1456,168,616))
full(p,p.grad((2072,1590,2230,1590),['7d858e','b8bdc0','b1b6b9','9ba3a8','666e76']))
p.path('M2102 1448L2093 1538L2120 1572V1955L2096 2000L2103 2074H2174L2166 2000L2183 1970V1560L2166 1539L2178 1448Z','171d24',dark)
p.path('M2102 1448L2093 1538L2120 1572V1955L2096 2000L2103 2074H2162L2155 1998L2172 1968V1564L2153 1539L2163 1448Z',p.grad((2150,1467,2150,2061),['491113','751518','811b1f','591012','7c161c','711419']))
seam(p,'M2184 1460L2173 1537L2191 1556V1974L2168 2003L2180 2070','818992','3e4650',1.37)
for y in (1566,1602,1736,1794,1924,1965):screw(p,2201,y,2.0)
p=Patch('14_Heel','l_kakato_coverShape',(3184,1765,170,565))
full(p,p.grad((3184,2001,3350,2001),['93969a','b6bbbe','979ca0','a1a7ac','787f85']))
p.path('M3200 1751L3241 1840V2250L3206 2328H3308L3341 2249V1838L3316 1760Z','181d25',dark)
p.path('M3200 1751L3241 1840V2250L3206 2328H3295L3329 2249V1838L3304 1760Z',p.grad((3270,1770,3270,2320),['510f11','7d1517','731417','881b20','5e1014']))
seam(p,'M3202 1764L3236 1842V2249L3199 2324','bec4ca','676e76',1.12)
for y in (1856,1878,1998,2141,2234):screw(p,3219,y,1.95)
p=Patch('15_Shoulder','l_kata_coverShape',(15,1780,480,351))
full(p,p.grad((123,1833,84,2110),['1c2028','101b20','161b21','0a0d14']),dark)
p.path('M22 1776H486V1844L446 1895H315L274 1959L204 1924L156 1948L28 1873Z','b3b7bb')
p.path('M22 1776H486V1804L410 1884H309L271 1942L205 1907L156 1931L27 1852Z',p.grad((76,1782,221,1942),['531010','721517','83191b','6d1315']))
seam(p,'M72 1791L98 1827L135 1838H229L247 1857H287L350 1790','8c2828','480d12',1.24)
for x,y in [(198,1828),(126,1850),(275,1870)]:screw(p,x,y,2.1)
p=Patch('16_Biceps','l_ninoShape',(14,1800,478,329))
full(p,'141c23',dark)
p.path('M19 1792H493V1843L445 1896H315L274 1959L204 1924L156 1948L28 1873Z','b3b7bb')
p.path('M18 1792H492V1803L410 1884H309L271 1942L205 1907L156 1931L27 1852Z','73171a')
p.path('M100 1949L118 1947L202 1986L210 2001Z M267 2057L287 2041L379 2059L384 2079Z','a7afb4')
p.path('M419 1896H442L459 1993L431 1986Z','771015')
groove(p,'M45 1925L118 1966L210 2009L254 2023L312 1996L355 1998L391 2026')
for j in range(3):slot(p,332+j*16,2090+j*3,25,5,88)
p=Patch('17_Pauldron','l_kata_coverShape',(556,1837,355,235))
full(p,p.grad((730,1837,730,2072),['521114','721418','891d21','6d1519','581014']))
seam(p,'M590 1840L640 1895H731L759 1875H849L872 1855 M575 2046L642 2016H766L796 2031H873','8b2729','490e12',1.3)
for x,y in [(649,1887),(719,1887),(788,1888),(641,2030),(758,2027),(825,2044)]:screw(p,x,y,1.86)
p=Patch('18_Clavicle','l_kataShape',(977,2226,188,325))
p.path('M973 2222H1178V2389L1152 2411L977 2389Z',p.grad((1030,2225,1030,2412),['a1a7aa','b3b8bc','9a9ea2','787e84']))
p.path('M1023 2235L1072 2232L1118 2246L1161 2369L1081 2381L1053 2374V2299L1041 2260Z','73181b')
p.path('M1122 2246L1134 2254L1158 2340Z','7f191c')
seam(p,'M1053 2309H1098L1103 2314V2354','912830','4b0f10',1.2)
screw(p,1094,2346,2.1)
for j in range(3):slot(p,1040+35*j,2462,63,12,74)
p=Patch('19_Pivot','l_asiShape',(3872,1274,224,249))
full(p,p.grad((3902,1300,4062,1473),['11191e','2f3843','11171f']),(0,96,99))
rings(p,3979,1383,1,[(78,'181f27',-12),(72,'0a1016',-29),(69,'44515b',4),(64,'323c47',4),(60,'11161c',-22),(47,'1d252e',-16),(42,'333f48',-6),(37,'18202a',-12),(19,'11171b',-19),(16,'35414c',-8)])
for dx,dy in [(0,54),(0,-54),(-54,0),(54,0)]:screw(p,3979+dx,1383+dy,3,28)
slot(p,3979,1383,20,4,23)
trim_patches=patches
offset2=[(2,2),(176,2),(352,2),(352,357),(2,697),(835,2),(365,696)]
trim_tiles=[(*p.rect,x,y) for p,(x,y) in zip(patches,offset2)]
patches=detail_patches
tiles=detail_tiles
