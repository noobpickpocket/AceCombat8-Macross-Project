"""Adaptive interpolating subdivision for the rigid GF geometry. Local coordinates only."""
import numpy as np

def dot(a,b):return np.einsum('...i,...i->...',a,b)
def norm(a):return np.sqrt(dot(a,a))
def unit(a):return a/np.maximum(norm(a)[...,None],1.e-20)
def oriented(p,t):
    a,b,c=p[t].transpose(1,0,2)
    return np.cross(b-a,c-a)
def ids(a):return np.unique(a,axis=0,return_inverse=True)[1].ravel()

# Red-green transitions allow neighbouring triangles to have different refinement
# levels. Every UV copy of a geometric edge follows the same split decision.
CASES={0:[[0,1,2]],7:[[0,3,5],[3,1,4],[5,4,2],[3,4,5]]}
for j in range(3):
    i=(j+1)%3
    k=(j+2)%3
    CASES[1<<j]=[[j,3+j,k],[3+j,i,k]]
    CASES[(1<<j)|(1<<i)]=[[j,3+j,k],[3+j,3+i,k],[3+j,i,3+i]]
def split(t,ie,selected,n):
    case=selected[ie].reshape(-1,3)@np.array([1,2,4])
    src=np.repeat(np.arange(len(t)),np.array([len(CASES[i]) for i in range(8)])[case])
    corners=np.empty((len(src),3),'i')
    for k,v in CASES.items():
        idx=(case[src]==k)
        corners[idx]=np.tile(v,(idx.sum()//len(v),1))
    tri=np.column_stack((t,n+(np.cumsum(selected)-1)[ie].reshape(-1,3)))[src[:,None],corners]
    return src,corners,tri

def refine(p,t,no,uv,name,level):
    wheel=name.endswith(('_tire','_r_shaft')) or name=='f_shaft04'
    pod=name.endswith('_hane_02')
    glass=name.startswith('canopy')
    base=oriented(p,t)
    edges=np.column_stack((t.ravel(),np.roll(t,-1,1).ravel()))
    e,ie=np.unique(np.sort(edges,1),axis=0,return_inverse=True)
    ie=ie.ravel()
    weld=ids(p)
    group=ids(np.sort(weld[e],axis=1))
    alias=group[ie]
    count=np.bincount(alias)
    def avg(v):
        return np.stack([np.bincount(alias,weights=x) for x in v.T],1)/count[:,None]
    # Curvature from the original split normals. Skip discontinuities, open
    # borders, loose details, concave creases, and flat hard-surface panels.
    a,b=p[edges].transpose(1,0,2)
    x=no.reshape(-1,3)
    y=np.roll(no,-1,1).reshape(-1,3)
    d=b-a
    f=np.repeat(unit(base),3,axis=0)
    u=dot(x,d)
    v=dot(y,d)
    swap=weld[edges[:,0]]>weld[edges[:,1]]
    start=np.where(swap[:,None],y,x)
    end=np.where(swap[:,None],x,y)
    regular=(count==2)&(norm(avg(f))>.922)&(norm(avg(start))>.9997)&(norm(avg(end))>.9997)
    valid=(dot(x,y)>.54)&(dot(f,x)>.78)&(dot(f,y)>.78)&(abs(v+u)<1.12*abs(v-u))
    smooth=regular&(np.bincount(alias,weights=valid)==count)
    delta=avg(unit(x+y)*((v-u)*.125)[:,None])[group]
    a,b=p[e].transpose(1,0,2)
    mid=(a+b)*.5
    nose=(name=='mune')&(a[:,2]>13.15)&(b[:,2]>13.15)
    gain=np.where(nose,.96,.94 if glass else (.58 if pod else .33))
    cap=np.where(nose,.043,.038 if glass else .055 if pod else .009)/4**level
    delta*=np.minimum(gain,cap/np.maximum(norm(delta),1e-12))[:,None]
    take=smooth[group]&(norm(delta)>(.00014 if glass or pod else .0005))
    if level and not (glass or pod):take&=nose
    radial=np.zeros(len(e),bool)
    if wheel or pod:
        # In the local rest pose the wheel axles follow X and the engine
        # centreline is slightly canted with respect to the local Z axis.
        r=p.copy()
        if wheel:
            r[:,0]=0
            if name=='f_tire':r[:,1:]-=np.array([.0001,-.0001])
        else:
            r[:,0]-=(1 if name.startswith('l_') else -1)*(1.066-.0078*p[:,2])
            r[:,1]-=.014-.0004*p[:,2]
            r[:,2]=0
        ra,rb=r[e].transpose(1,0,2)
        cosine=dot(unit(ra),unit(rb))
        la,lb=norm(ra),norm(rb)
        rm=(ra+rb)*.5
        radius=(la+lb)*.5
        limit=.89 if name.endswith('_tire') else (.84 if wheel else .54)
        if level:limit=np.sqrt((1.+limit)*.5)-.018
        radial=(cosine<.99998)&(cosine>limit)&(np.minimum(la,lb)>.04)
        if wheel:
            take[:]=False
            radial&=(abs(la-lb)<.95*radius)
            strength=1.
        else:
            # Keep longitudinal ridges and the flat mount intact.
            radial&=(np.minimum(la,lb)>.54)&(np.maximum(la,lb)<1.39)&(abs(la-lb)<.55*radius)
            radial&=(np.maximum(a[:,2],b[:,2])<4.27)&(abs(a[:,2]-b[:,2])<3.5)
            rear=np.maximum(a[:,2],b[:,2])<-3.14
            radial&=rear|((cosine>.645)&(np.minimum(a[:,2],b[:,2])>-3.27)&(np.minimum(la,lb)>.72))
            strength=np.where(rear,1.,.78)
        curve=unit(rm)*((radius-norm(rm))*strength)[:,None]
        delta[radial]=curve[radial]
        take|=radial
    # Verify child orientation against each parent after actual float32
    # conversion. If a narrow triangle suffers, reduce all affected aliases.
    for trial in range(24):
        src,corners,tri=split(t,ie,take,len(p))
        q=np.vstack((p,mid[take]+delta[take])).astype('f').astype('d')
        area=oriented(q,tri)
        old=base[src]
        bad=(dot(area,old)<.045*dot(old,old))|(dot(unit(area),unit(old))<.84)
        bad&=norm(old)>0
        if not bad.any():break
        lock=np.unique(alias.reshape(-1,3)[src[bad]])
        ix=np.isin(group,lock)
        if trial<5:delta[ix]*=.48
        else:take[ix]=False
    assert not bad.any()
    def interp(x,normal=False):
        mid=(x+np.roll(x,-1,axis=1))*.5
        if normal:mid=unit(mid)
        return np.concatenate((x,mid),axis=1)[src[:,None],corners]
    n=interp(no,True)
    tex=interp(uv)
    for j in range(3):
        r,c=np.where(corners==j)
        assert len(np.unique(src[r]))==len(t) and np.array_equal(tex[r,c],uv[src[r],j])
    info={'curved_edges':int(take.sum()),'radial_edges':int((take&radial).sum()),
          'max_offset':float(np.max(norm(delta[take]),initial=0.)),
          'min_parent_cos':float(np.min(dot(unit(area),unit(old)),initial=1.))}
    return q,tri,n,tex,info

def read(seq,attr,width,typ='f'):
    x=np.empty(len(seq)*width,typ)
    seq.foreach_get(attr,x)
    return x.reshape(len(seq),width)
def write(seq,attr,data,typ='f'):
    seq.foreach_set(attr,np.ascontiguousarray(data,dtype=typ).ravel())

def apply(meshes):
    import bpy
    meshes=list(meshes)
    report={'before':sum(len(o.data.polygons) for o,_ in meshes),'parts':[],'duplicates_removed':0}
    for o,name in meshes:
        m=o.data
        mat=m.materials[0].name
        if not mat.startswith(('body1','canopy','tire')):continue
        wheel=name.endswith(('_tire','_r_shaft')) or name=='f_shaft04'
        if not wheel and len(m.polygons)<10:continue
        assert not m.shape_keys and not len(o.vertex_groups) and len(m.materials)==1 and len(m.uv_layers)==1
        p=read(m.vertices,'co',3).astype('d')
        t=read(m.loops,'vertex_index',1,'i').reshape(-1,3)
        n=read(m.corner_normals,'vector',3).reshape(-1,3,3).astype('d')
        uv=read(m.uv_layers.active.uv,'vector',2).reshape(-1,3,2)
        v0=len(p)
        f0=len(t)
        # Two triangles in the original dorsal tip are each written three
        # times. Discard only exact repeats with identical corner attributes.
        _,first,inverse=np.unique(t,axis=0,return_index=True,return_inverse=True)
        if len(first)<len(t):
            back=first[inverse.ravel()]
            assert np.array_equal(uv[back],uv) and np.array_equal(n[back],n)
            keep=np.sort(first)
            t,n,uv=t[keep],n[keep],uv[keep]
            report['duplicates_removed']+=f0-len(t)
        stats=[]
        for level in range(2 if wheel or name.endswith('_hane_02') or name.startswith('canopy') or p[:,2].max()>13.15 else 1):
            p,t,n,uv,info=refine(p,t,n,uv,name,level)
            stats.append(info)
        if len(t)==f0:continue
        assert np.isfinite(p).all() and np.isfinite(n).all() and np.isfinite(uv).all()
        assert np.array_equal(read(m.vertices,'co',3),p[:v0])
        dst=bpy.data.meshes.new(m.name+'_refine')
        dst.vertices.add(len(p))
        write(dst.vertices,'co',p)
        dst.loops.add(t.size)
        dst.polygons.add(len(t))
        write(dst.loops,'vertex_index',t,'i')
        write(dst.polygons,'loop_start',np.arange(0,t.size,3),'i')
        dst.materials.append(m.materials[0])
        dst.update(calc_edges=True)
        layer=dst.uv_layers.new(name=m.uv_layers.active.name,do_init=False)
        write(layer.uv,'vector',uv)
        assert np.array_equal(read(layer.uv,'vector',2),uv.reshape(-1,2))
        dst.polygons.foreach_set('use_smooth',np.ones(len(t),'?'))
        dst.normals_split_custom_set(n.reshape(-1,3).tolist())
        dst.update()
        key=m.name
        o.data=dst
        if m.users==0:bpy.data.meshes.remove(m)
        dst.name=key
        report['parts'].append(dict(object=o.name,part=name,old_vertices=v0,new_vertices=len(p),
                                    old_faces=f0,new_faces=len(t),passes=stats))
    report['after']=sum(len(o.data.polygons) for o,_ in meshes)
    report['curved_edges']=sum(s['curved_edges'] for part in report['parts'] for s in part['passes'])
    report['radial_edges']=sum(s['radial_edges'] for part in report['parts'] for s in part['passes'])
    report['reversed']=0
    return report
