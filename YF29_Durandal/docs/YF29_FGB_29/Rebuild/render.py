from pathlib import Path
import bpy,sys,json
sys.path.insert(0,str(Path.cwd()))
import studio
s=bpy.context.scene
mode=sys.argv[-1]
studio.engine(4 if mode=='proof' else 6 if mode=='movie' else 24)
s.render.resolution_x,s.render.resolution_y={'proof':(672,420),'movie':(1440,900),'still':(2400,1500)}[mode]
folder=Path.cwd()/('finalmovie' if mode=='movie' else mode)
folder.mkdir(exist_ok=True)
proof=[16,68,128,171,242,292,337,363,413,453,477,507,530,581,621,653,677,699,733,823,824,896]
frames=list(range(1,265))+[f for start,end in [(265,337),(338,434),(435,507),(508,604),(605,677),(678,750),(751,823),(824,896)]for f in range(start,end+1,2)]
if mode=='movie':Path('movie.json').write_text(json.dumps(frames))
for f in frames if mode=='movie' else proof if mode=='proof' else [16,128,242,337,507,530,677,699]:
 s.frame_set(f)
 target=folder/f'{f:04d}.png'
 if mode=='movie' and target.exists():continue
 s.render.filepath=str(target);bpy.ops.render.render(write_still=True)
