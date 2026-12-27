from pathlib import Path
import sys
sys.path.insert(0,str(Path.cwd()))
from bench import *
out=Path(bpy.data.filepath).parent.with_name('YF29_FGB_29')
gun=s.objects['we_290_']
s.frame_set(16)
w=[o for o in gun.children_recursive if o.type=='MESH']
body=[o for o in others if o not in w]
report={}
for f in [16]+list(range(32,50)):
 s.frame_set(f)
 pairs=hits(r,l)
 # The root bearing is nested in the forearm. Test fingers and exclude the anatomical wrist link.
 chassis={k:v for k,v in hits(r+l,body).items() if not ('_ude' in k and '_te' in k)}
 weapon=hits(r+l,w)
 print(f,sum(pairs.values()),sum(chassis.values()),sum(weapon.values()),' '.join((k for k in chassis))[:112],flush=True)
 report[str(f)]=dict(opposite=pairs,hull=chassis,weapon=weapon)
(out/'Checks'/('reach_'+sys.argv[-1]+'.json')).write_text(json.dumps(report,indent=1))
