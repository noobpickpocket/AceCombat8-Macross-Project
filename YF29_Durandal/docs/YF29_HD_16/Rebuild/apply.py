import sys,bpy
from pathlib import Path
out=Path('../../outputs/YF29_HD_16').resolve()
target=out/Path(bpy.data.filepath).name.replace('HD_15','HD_16')
changed=[]
for old in list(bpy.data.images):
 if old.source!='FILE':continue
 name=old.name
 f=out/'Textures'/'Forms'/name
 assert f.is_file(),f
 new=bpy.data.images.load(str(f),check_existing=False)
 new.colorspace_settings.name=old.colorspace_settings.name
 new.alpha_mode=old.alpha_mode
 old.user_remap(new);bpy.data.images.remove(old);new.name=name;new.pack()
 loc='//'+f.relative_to(out).as_posix();new.filepath_raw=loc
 for pf in new.packed_files:pf.filepath=loc
 changed.append(name)
assert len(changed)==12
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(target),compress=True,relative_remap=False)
print(target,len(changed))