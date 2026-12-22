"""Interpolating edge refinement. Source vertices stay fixed, UVs remain face-varying."""
import numpy as np
def dot(x,y):return np.einsum('...i,...i->...',x,y)
def norm(x):return np.sqrt(dot(x,x))
def unit(x):return x/np.maximum(norm(x)[...,None],1e-15)
def fan_normals(p,t,weld):
    # Evaluate per-corner tangent planes across coincident UV splits.
    a=p[t];b=np.roll(a,-1,axis=1)-a;c=np.roll(a,1,axis=1)-a
    face=unit(np.cross(b[:,0],c[:,0]))
    normal=np.repeat(face,3,axis=0)
    angle=np.arccos(np.clip(dot(unit(b),unit(c)),-1,1)).ravel()
    v=weld[t.ravel()]
    order=np.argsort(v);count=np.bincount(v)
    start=np.cumsum(count)-count
    w=normal*angle[:,None];s=np.zeros_like(normal)
    for k in range(min(60,count.max())):
        i=np.where(count[v]>k)[0]
        if not len(i): break
        j=order[start[v[i]]+k]
        valid=dot(normal[i],normal[j])>.57
        s[i[valid]]+=w[j[valid]]
    return face,unit(s).reshape(-1,3,3)
def ring(q,tag):
    if tag in ('mf','mg','mb'):
        z=q[:,2]
        if tag=='mb':center=np.stack([.52-.002*z,.925-.009*z],1)
        else:center=np.stack([1.066-.008*z,.014+(-.017*z if tag=='mg' else .0*z)],1)
        center[:,0]*=np.sign(np.mean(q[:,0]))
        r=q.copy();r[:,:2]-=center;r[:,2]=0
        return r,(z<4.38)&(norm(r)>.23)&(norm(r)<1.55)
    if tag in ('rig','baked','alto'):
        r=q.copy();r[:,0]=0
        if tag=='alto':
            r[:,1]-=np.where(q[:,1]>0,601.48,-599.68);r[:,2]+=4.51
            valid=(q[:,0]<505)&(q[:,0]>5)
        else:
            r[:,1]-=np.sign(q[:,1])*581.714;r[:,2]-=18.035
            valid=(q[:,0]<365)&(q[:,0]>-103)
        return r,valid&(norm(r)>10)&(norm(r)<85)
def refine(p,t,n,tag,amount):
    # Stable edge identities. Attribute seams are not physically welded.
    scale=max(1e-6,np.ptp(p,axis=0).max())
    weld=np.unique(np.rint((p-p.min(0))/(scale*1.e-6)).astype('i'),axis=0,return_inverse=True)[1].ravel()
    ed=np.stack([t,np.roll(t,-1,axis=1)],2).reshape(-1,2)
    e,ie=np.unique(np.sort(ed,axis=1),axis=0,return_inverse=True);ie=ie.ravel()
    a,b=p[e[:,0]],p[e[:,1]];mid=(a+b)*.5
    wkey=np.sort(weld[ed],axis=1)
    ident=np.unique(wkey[:,0].astype('int64')*len(p)+wkey[:,1],return_inverse=True)[1].ravel()
    unique=ident[np.unique(ie,return_index=True)[1]]
    fc,s=fan_normals(p,t,weld)
    face=np.repeat(fc,3,axis=0)
    c=np.bincount(ident)
    summed=np.stack([np.bincount(ident,weights=x) for x in face.T],1)
    agree=norm(summed)/c
    safe=(c==2)&(agree>.913)
    d=p[ed[:,1]]-p[ed[:,0]]
    f=s.reshape(-1,3);g=np.roll(s,-1,axis=1).reshape(-1,3)
    # Hermite midpoint using a tangent at each end, with a restrained gain on flat panels.
    raw=(g*dot(d,g)[:,None]-f*dot(d,f)[:,None])*.125
    bend=np.stack([np.bincount(ident,weights=x) for x in raw.T],1)/c[:,None]
    # Lock open boundaries, panel creases and coincident layers.
    bend*=((safe & (agree<.99996))*amount)[:,None]
    offset=bend[unique]
    affected=np.zeros(len(e),bool)
    if tag:
        ra,va=ring(a,tag);rb,vb=ring(b,tag)
        rm=(ra+rb)*.5
        la,lb=norm(ra),norm(rb);avg=(la+lb)*.5
        cos=dot(unit(ra),unit(rb))
        # Interpolate the radius instead of the chord of each nozzle and fairing.
        affected=va&vb&(cos>.22)&(cos<.99999)&(abs(la-lb)<.64*avg)
        bias=unit(rm)*(avg-norm(rm))[:,None]
        if tag in ('mf','mg','mb'):
            gain=np.where(mid[:,2]<-3.1,.99,.92)
            # Radius interpolation also handles the hard lip and terminal open rings.
            offset[affected]=bias[affected]*gain[affected,None]
        else:
            affected&=(cos>.44)&(abs(la-lb)<.33*avg)&(np.abs(a[:,0]-b[:,0])<110)
            offset[affected]=bias[affected]*.86
    first=len(p)
    x,y,z=t.T;u,v,w=ie.reshape(-1,3).T+first
    tri=np.stack([x,u,w,u,y,v,w,v,z,u,v,w],1).reshape(-1,3)
    # Do not allow a displacement to reverse a triangle. Also lock the aliases of its edges.
    for attempt in range(24):
        q=np.vstack([p,mid+offset]);q=q.astype('f').astype('d')
        aa,bb,cc=q[tri].transpose(1,0,2)
        area=np.cross(bb-aa,cc-aa).reshape(-1,4,3)
        base=np.cross(p[y]-p[x],p[z]-p[x])
        denom=dot(base,base)
        bad=(np.min(dot(area,base[:,None,:]),axis=1)<.024*denom)&(denom>scale**4*1e-21)
        if not np.any(bad):break
        freeze=np.unique(ident.reshape(-1,3)[bad])
        ids=np.isin(unique,freeze)
        if not np.any(offset[ids]):break
        offset[ids]=0
    # Guard slivers at Blender single-precision storage. Red/green subdivision
    # shares the lock across both sides of seams and triangulates transition faces.
    take=np.array([[0,3,5],[3,1,4],[5,4,2],[3,4,5]])
    cases={0:[[0,1,2]],7:take.tolist()}
    for j in range(3):
        i=(j+1)%3;k=(j+2)%3
        cases[1<<j]=[[j,j+3,k],[j+3,i,k]]
        cases[(1<<j)|(1<<i)]=[[j,j+3,k],[j+3,i+3,k],[j+3,i,i+3]]
    lock=np.zeros(len(c),dtype=bool)
    src=np.repeat(np.arange(len(t)),4)
    ids=np.tile(take,(len(t),1))
    for retry in range(25):
        aa,bb,cc=q[tri].transpose(1,0,2)
        sign=dot(np.cross(bb-aa,cc-aa),base[src])
        bad=(sign<=0)&(denom[src]>0)
        if not np.any(bad):break
        lock[ident.reshape(-1,3)[src[bad]].ravel()]=True
        use=~lock[unique]
        which=use[ie.reshape(-1,3)]@np.array([1,2,4])
        length=np.array([len(cases[j]) for j in range(8)])[which]
        src=np.repeat(np.arange(len(t)),length)
        ids=np.empty((len(src),3),'i')
        for k,v in cases.items():ids[which[src]==k]=np.tile(v,((which==k).sum(),1))
        edgeids=np.cumsum(use)-1
        lookup=np.column_stack([t,first+edgeids[ie.reshape(-1,3)]])
        tri=lookup[src[:,None],ids];q=np.vstack([p,mid[use]+offset[use]]).astype('f').astype('d')
    assert not bad.any()
    if lock.any():
        affected=affected[use];offset=offset[use];e=e[use]
    # Blend authored split normals into the new shell normal at round surfaces only.
    sm=n.copy()
    if tag:
        r,mask=ring(p,tag);rad=unit(r[t])
        choose=mask[t]&(dot(rad,s)>.54)&(dot(rad,n)>.15)
        shell=unit(s*.48+rad*.52)
        sm[choose]=shell[choose]
    edge_norm=unit(sm+np.roll(sm,-1,axis=1))
    no=np.concatenate([sm,edge_norm],1)[src[:,None],ids]
    return q,tri,no,e,[len(e),int((norm(offset)>scale*1e-7).sum()),int((affected&(norm(offset)>scale*1e-7)).sum()),int(bad.sum()),int(lock.sum())],src,ids
def interpolate(d,src,ids,discrete=False):
    mid=d if discrete else (d+np.roll(d,-1,axis=1))*.5
    return np.concatenate([d,mid],axis=1)[src[:,None],ids]