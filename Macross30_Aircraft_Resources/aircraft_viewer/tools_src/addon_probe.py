import sys, types, math, io, time, os, contextlib
# minimal mathutils stub so the community addon parser can run without Blender
mu=types.ModuleType("mathutils")
class Vector(tuple):
    def __new__(cls, vals): return tuple.__new__(cls, vals)
    def normalized(self):
        l=math.sqrt(sum(x*x for x in self)) or 1.0
        return Vector(tuple(x/l for x in self))
    x=property(lambda s:s[0]); y=property(lambda s:s[1]); z=property(lambda s:s[2])
mu.Vector=Vector
class Quaternion(tuple):
    def __new__(cls, vals=(1,0,0,0)): return tuple.__new__(cls, vals)
mu.Quaternion=Quaternion
class Matrix:
    @staticmethod
    def Identity(n): return Matrix()
mu.Matrix=Matrix; sys.modules["mathutils"]=mu
master=r"C:\sky\macross30\tools\Macross-30-Blender-Addon\Macross-30-Blender-Addon-master"; pkg=types.ModuleType("m30addon"); pkg.__path__=[master]; sys.modules["m30addon"]=pkg
from m30addon.Utilities import *
from m30addon.Resource import *
BASE=r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked\data\ms"
if __name__=="__main__":
    ids=["000","010","110","171","17e","190","210","220","250","270","290","300","305","510","b61","km0"]
    out=[]
    for pid in ids:
        for pre in ["mf","mb","mg"]:
            fn=os.path.join(BASE,pid,f"{pre}_{pid}.mdl")
            if not os.path.exists(fn): print("MISSING",fn); continue
            d=open(fn,"rb").read(); p=d.find(b"2HMG")
            br=BinaryReader(io.BytesIO(d),">"); br.seek(p); t=time.time()
            try:
                with contextlib.redirect_stdout(io.StringIO()):
                    g=GMH2(br)
                nv=sum(len(q.vertex_buffer["Positions"]) for x in g.gm2_list for q in x.gpmt_list)
                nf=sum(len(q.face_buffer) for x in g.gm2_list for q in x.gpmt_list)
                no=sum(1 for x in g.gm2_list for q in x.gpmt_list if not q.vertex_buffer["Normals"])
                tex=sum(1 for x in g.gm2_list for q in x.gpmt_list if q.has_texCoords)
                ng=sum(len(x.gpmt_list) for x in g.gm2_list)
                print(f"OK {pid} {pre} gm2={len(g.gm2_list)} gpmt={ng} verts={nv} faceidx={nf} normals_missing={no} tex={tex} sec={time.time()-t:.1f}",flush=True)
                out.append((pid,pre,True,len(g.gm2_list),ng,nv,nf))
            except Exception as ex:
                print(f"FAIL {pid} {pre} {type(ex).__name__}: {ex} sec={time.time()-t:.1f}",flush=True)
                out.append((pid,pre,False,str(ex)))
