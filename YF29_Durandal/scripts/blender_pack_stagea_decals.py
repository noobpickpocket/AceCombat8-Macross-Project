"""Relink Stage A decals and verify a separate, portable Blender file."""
import argparse
from pathlib import Path
import sys

import bpy


DECALS = ("T_YF29_Decal_SMS_C.png", "T_YF29_Decal_NUNS_C.png")


def signature():
    mesh, = [o for o in bpy.context.scene.objects if o.type == 'MESH']
    rig = mesh.find_armature()
    return (
        len(mesh.data.vertices), len(mesh.data.polygons),
        tuple(slot.name for slot in mesh.material_slots),
        tuple((b.name, b.parent.name if b.parent else None) for b in rig.data.bones),
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index('--') + 1:])
    source = args.source.absolute()
    out = args.out.resolve()
    if out == source or out.exists() or out.suffix.lower() != '.blend':
        raise ValueError('Use an unused .blend output path distinct from the source.')
    bpy.ops.wm.open_mainfile(filepath=str(source), use_scripts=False, load_ui=False)
    baseline = signature()
    for name in DECALS:
        image = bpy.data.images[name]
        path = (source.parent / "textures" / name).absolute()
        if not path.is_file():
            raise FileNotFoundError(path)
        image.filepath = "//textures/" + name
        image.reload()
        if min(image.size) == 0 or not image.has_data:
            raise RuntimeError(f'Could not decode {name}')
        image.pack()
    bpy.ops.wm.save_as_mainfile(filepath=str(out), compress=True, relative_remap=False)
    bpy.ops.wm.open_mainfile(filepath=str(out), use_scripts=False, load_ui=False)
    if signature() != baseline:
        raise RuntimeError("Rig or mesh inventory changed")
    for name in DECALS:
        image = bpy.data.images[name]
        if not image.packed_file or image.filepath.replace(chr(92), "/") != "//textures/" + name or min(image.size) == 0:
            raise RuntimeError(f'Packed image failed verification: {name}')
        print(name, tuple(image.size), image.packed_file.size, 'bytes packed')


if __name__ == '__main__':
    main()
