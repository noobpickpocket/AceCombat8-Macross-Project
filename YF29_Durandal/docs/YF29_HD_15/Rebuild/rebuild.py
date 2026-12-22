"""Local, offline build using project-owner supplied inputs. Use a clean work directory."""
from pathlib import Path
import subprocess,sys,shutil,os,json,argparse
parser=argparse.ArgumentParser()
parser.add_argument('asset_root',type=Path,help='Local art_source folder')
parser.add_argument('--blender',default='blender')
parser.add_argument('--su47-maps',type=Path,help='Source folder for two additional cockpit maps')
parser.add_argument('--preview',action='store_true',help='Render previews with Cycles / OptiX')
args=parser.parse_args()
root=args.asset_root.resolve()
base=Path(__file__).resolve().parent
out=(base/'../../outputs/YF29_HD_15').resolve()
if out.exists() and any(out.iterdir()):raise SystemExit(f'Use a fresh build tree. Output already exists at {out}')
files={
'forms':'YF29_Twin_Cannon_06.blend','fg':'YF29_Fighter_to_GERWALK_03.blend','phase':'YF29_G_to_B_05.blend',
'rig':'stageA_new_model/YF29_StageA_Rigged_Portable.blend','modular':'stageA_new_model/YF29_StageA_Modular.blend',
'gear':'stageA_new_model/YF29_StageA_GearOn_Rigged.blend','baked':'stageA_new_model/YF29_StageA_Baked.blend',
'alto':'stage3_alto/YF29_Stage3_Alto.blend','cp':'YF29_Cockpit_14/YF29_Cockpit_14.blend'}
files={k:root/v for k,v in files.items()}
for k,f in files.items():
 if not f.is_file():raise FileNotFoundError(f)
extra=[(args.su47_maps or root/'YF29_Cockpit_14/Textures').resolve()/('T_PP0026_su47_CP_'+k+'.png') for k in ('N','MRO')]
for f in extra:
 if not f.is_file():raise FileNotFoundError(f)
os.chdir(base)
out.mkdir(parents=True,exist_ok=True)
def run(*argv):subprocess.run(list(map(str,argv)),check=True,cwd=base)
def blend(f,script,key):
 run(args.blender,'-b','--factory-startup','-Y','--python-exit-code','1',*([f] if f else []),'-P',script+'.py','--',key)
for key in ['forms','fg','cp']:blend(files[key],'harvest',key)
run(sys.executable,'paint.py',root)
run(sys.executable,'plates.py',root)
from plates import plate
for f in [*Path('input/cp').glob('*.png'),*extra]:
 if 'sky6144' not in f.stem:plate(f,'Cockpit14')
for key,source in files.items():
 for s in ['uv','model','validate']:blend(source,s,key)
hd=out/'YF29_HD_15.blend'
for k in 'FGB':
 blend(hd,'export_glb',k)
 blend(None,'verify_glb',k)
run(sys.executable,'inventory.py')
if args.preview:
 blend(files['forms'],'render','Old')
 blend(hd,'render','HD')
 shutil.copyfile(base.parent/'index.html',out/'index.html')
print('Saved',out)