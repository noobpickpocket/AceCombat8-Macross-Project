import bpy,sys,math
from pathlib import Path
here=Path(__file__).resolve().parent
sys.path.insert(0,str(here));import studio
s=bpy.context.scene
base=here/'../../outputs/YF29_GF_19/Preview';lbl=sys.argv[-1]
studio.engine(17)
def shot(title,f,a,e,c,w,r=1500,h=895):
 s.frame_set(f);studio.look(a,e,c,w,64)
 s.render.resolution_x=r;s.render.resolution_y=h;s.render.filepath=str(base/(title+'_'+lbl+'.png'));bpy.ops.render.render(write_still=True)
shot('Fighter',96,-41,29,(0,.7,3.85),35,1760,1080)
shot('Nozzle',96,-131,20,(10.02,9.46,4.02),4.12)
shot('Wing',96,-48,36,(9.54,5.1,3.96),13.3)
shot('Dorsal',96,-50,44,(1.3,1.43,4.26),13.58)
shot('Wheel',1,-65,1,(.0,-10.8,1.06),4.16)
if lbl=='19':
 shot('Ramp',1,-65,13,(0,-7.85,5.62),9.9)
 shot('Legs',63,-134,-16,(0,.4,2.98),35.4)
 shot('Turret',209,-43,15,(0,4,7.18),20.4)
 shot('Ground',2,-48,13,(0,1.12,3.63),34)
 shot('Under',96,-47,-43,(0,.7,3.11),34)
 shot('Gear',71,-48,-22,(0,-10.54,2.56),7.69)
 shot('Vector',122,-48,18,(7.5,4.9,3.61),18)
