from art import *
def alpha_shape(a,ink,t=121,simp=.62):
    cs,_=cv2.findContours((a>t).astype('uint8'),cv2.RETR_LIST,cv2.CHAIN_APPROX_SIMPLE)
    paths=[]
    for c in cs:
        if cv2.contourArea(c)<1:continue
        v=cv2.approxPolyDP(c,simp,True).reshape(-1,2)
        if len(v)>2:paths.append('M'+' '.join(str(i)+','+str(j) for i,j in v)+'Z')
    return '<path fill-rule="evenodd" transform="translate(.5 .5)" stroke-width=".8" stroke-linejoin="round" stroke="'+ink+'" fill="'+ink+'" d="'+''.join(paths)+'"/>'
def paint(f,group):
    a=np.array(Image.open(f).convert('RGBA'));h,w,_=a.shape
    name=f.stem
    size=4 if w>=256 else 8
    if name=='mb290_00':body=hull(f);size=8
    elif name=='we_290':body=weapon()
    elif name in ['mb290_05','mb290_06','mb290_07']:
        body=alpha_shape(a[:,:,3],'#fafafa' if name.endswith('06') else '#020202',92,.74)
        size=8
    elif name in ['mb290_03','mb290_04','Image_0']:
        body=alpha_shape(a[:,:,3],'#151823' if name!='Image_0' else '#f4d40b',88)
        body+=alpha_shape(((a[:,:,0]>155)&(a[:,:,3]>109) if name!='Image_0' else (a[:,:,0]<100)&(a[:,:,3]>127)).astype('uint8')*255,'#ffcf0c' if name!='Image_0' else '#040408',121,.7)
        size=8
    elif name=='mb290_02':
        body=fade('tint',[(0,'2b4294'),(.24,'293c7b'),(.48,'23324f'),(.63,'233044'),(1,'233044')])+'<g opacity=".855">'+rect(w,h,'url(#tint)')+'</g>'
    elif name=='mb290_09':
        body=fade('blue',[(0,'213473'),(.4,'223265'),(1,'191f2f')])+rect(w,h,'url(#blue)')+'<defs><radialGradient id="reflection" cx=".49" cy=".34" r=".54"><stop stop-color="#324ca4"/><stop offset="1" stop-color="#2a4070" stop-opacity="0"/></radialGradient></defs><path fill="url(#reflection)" d="M25 4Q60 -4 102 10L65 127H50Z"/>'
    elif name=='mb290_08':
        body=fade('lights',[(0,'dbffdb'),(.47,'96faa5'),(.8,'57d977'),(1,'319f4b')],True)+'<g fill="url(#lights)" stroke="#3d9f51" stroke-width=".7"><path d="M2 14L15 10L50 8L56 14L50 20L15 18Z"/><path d="M54 7L59 2H81L86 7L81 12H59Z"/><path d="M54 20L59 15H81L86 20L81 25H59Z"/><path d="M83 14L89 8H119L125 14L119 20H89Z"/></g>'
    elif name=='mb291_missile':
        body=fade('warhead',[(0,'4e0000'),(.2,'812223'),(.46,'550000'),(.6,'4c0000'),(.61,'e7e7e7'),(.72,'eeeeee'),(.73,'373938'),(.84,'3a3939'),(.85,'000000'),(1,'000000')])+rect(w,h,'url(#warhead)')
    elif 'Decal' in name:body=trace(f,20,4,'spline' if 'NUNS' in name else 'polygon',5)
    else:body=bands(a);size=min(size,4)
    emit(group,name,w,h,body,size,'paint')
if __name__=='__main__':
 root=Path(sys.argv[1])
 for group,src in [('Forms',Path('input/forms')),('StageA',root/'stageA_new_model/textures'),('Stage3',root/'stage3_alto/textures'),('FG03',Path('input/fg')),('Cockpit14',root/'YF29_Cockpit_14/Textures')]:
    for f in sorted(src.glob('*.png')):
        if max(Image.open(f).size)<1500:paint(f,group)