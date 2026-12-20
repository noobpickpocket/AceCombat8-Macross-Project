"""Export selected Macross 30 MDL models to self-contained GLB files for viewing.

Uses the GMH2/GMPT vertex parser from GreenTrafficLight/Macross-30-Blender-Addon
(MIT-style community research; see aircraft_viewer/README.txt) via addon_probe's
mathutils stub. Texture mapping uses MTRH material .tex_index -> TEX name list.
"""
import os, sys, io, json, struct, contextlib, time, argparse
from collections import defaultdict, OrderedDict
import numpy as np
from PIL import Image

sys.path.insert(0, r"C:\sky\macross30\tools")
import addon_probe as G
from mdl_meta import inspect_mdl

MS_BASE = r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked\data\ms"
COMMON = r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked\data\commontexture"

def find_texture(pid, name):
    for p in (os.path.join(MS_BASE, pid, name), os.path.join(COMMON, name)):
        if os.path.isfile(p):
            return p
    return None

def dds_to_png(path):
    im = Image.open(path).convert("RGBA")
    bio = io.BytesIO()
    im.save(bio, format="PNG", compress_level=6)
    return bio.getvalue(), im.size

def parse_model(path, pid):
    data = open(path, "rb").read()
    info = inspect_mdl(data)
    ch = {c["tag"]: c for c in info["chunks"]}
    br = G.BinaryReader(io.BytesIO(data), ">")
    br.seek(ch["2HMG"]["off"])
    with contextlib.redirect_stdout(io.StringIO()):
        gh = G.GMH2(br)
    br.seek(ch["HMTA"]["off"])
    atm = G.ATMH(br)
    return info, gh, atm

def quat_matrix(q):
    w, x, y, z = q
    n = w*w + x*x + y*y + z*z
    if n < 1e-12: return np.eye(3)
    s = 2.0 / n
    return np.array([[1-s*(y*y+z*z), s*(x*y-z*w), s*(x*z+y*w)],
                     [s*(x*y+z*w), 1-s*(x*x+z*z), s*(y*z-x*w)],
                     [s*(x*z-y*w), s*(y*z+x*w), 1-s*(x*x+y*y)]], dtype=np.float64)

def get_world_mats(data, info):
    """Rest-pose world matrices from ESKL (same fields the Blender addon reads)."""
    ch = {c["tag"]: c for c in info["chunks"]}
    br = G.BinaryReader(io.BytesIO(data), ">")
    br.seek(ch["HARF"]["off"]); fr = G.FRAH(br)
    br.seek(ch["LKSE"]["off"])
    with contextlib.redirect_stdout(io.StringIO()):
        G.ESKL(br, fr)
    frames = fr.fram_list; count = len(frames); W = [None]*count
    def get(i):
        if W[i] is not None: return W[i]
        f = frames[i]
        R = quat_matrix(tuple(f.quaternion)); T = np.array(f.translation, dtype=np.float64); S = np.array(f.scale, dtype=np.float64)
        M = np.eye(4); M[:3,:3] = R * S[None,:]; M[:3,3] = T
        pi = f.parent_index
        if 0 <= pi < count and pi != i: M = get(pi) @ M
        W[i] = M; return M
    return [get(i) for i in range(count)]

class GLB:
    def __init__(self):
        self.bin = bytearray()
        self.views = []
        self.accessors = []

    def _align(self, a=4):
        while len(self.bin) % a:
            self.bin.append(0)

    def add_view(self, data, target=None):
        self._align(4)
        off = len(self.bin)
        self.bin.extend(data)
        v = {"buffer": 0, "byteOffset": off, "byteLength": len(data)}
        if target is not None: v["target"] = target
        self.views.append(v)
        return len(self.views) - 1

    def add_accessor(self, arr, ctype, atype, target=None, minmax=False, normalized=False):
        n = arr.shape[0]
        ncomp = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}[atype]
        data = arr.astype({5126: np.float32, 5125: np.uint32, 5123: np.uint16}[ctype], copy=False).tobytes()
        vi = self.add_view(data, target)
        a = {"bufferView": vi, "componentType": ctype, "count": int(n), "type": atype}
        if normalized: a["normalized"] = True
        if minmax:
            a["min"] = [float(arr[:, i].min()) for i in range(ncomp)]
            a["max"] = [float(arr[:, i].max()) for i in range(ncomp)]
        self.accessors.append(a)
        return len(self.accessors) - 1

    def finish(self, doc, outpath):
        doc["buffers"] = [{"byteLength": len(self.bin)}]
        doc["bufferViews"] = self.views
        doc["accessors"] = self.accessors
        jb = json.dumps(doc, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        while len(jb) % 4: jb += b" "
        b = bytes(self.bin)
        while len(b) % 4: b += b"\0"
        total = 12 + 8 + len(jb) + 8 + len(b)
        with open(outpath, "wb") as f:
            f.write(struct.pack("<4sII", b"glTF", 2, total))
            f.write(struct.pack("<I4s", len(jb), b"JSON")); f.write(jb)
            f.write(struct.pack("<I4s", len(b), b"BIN\0")); f.write(b)
        return total

def export_model(pid, pre, outdir, verbose=True, skin_rest=False):
    path = os.path.join(MS_BASE, pid, f"{pre}_{pid}.mdl")
    info, gh, atm = parse_model(path, pid)
    W = None
    if skin_rest:
        W = get_world_mats(open(path, "rb").read(), info)
    mats = info["materials"]; texts = info["textures"]; frames = info["frames"]
    # The addon heuristic picks slot 1 for 5-slot materials (correct for YF-30 decal
    # materials), but VF-1S 30th's body material has an IBL map there. Fall back to
    # its first real texture slot when the heuristic lands on cmn_envmap/cmn_iblmap.
    if any(m.get("tex_index") is not None and m["unknown_count"] == 5 and
           texts[m["tex_index"]].lower().startswith(("cmn_envmap", "cmn_iblmap")) for m in mats):
        raw = open(path, "rb").read()
        for m in mats:
            ti = m.get("tex_index")
            if ti is not None and m["unknown_count"] == 5 and texts[ti].lower().startswith(("cmn_envmap", "cmn_iblmap")):
                for j in range(5):
                    cand = struct.unpack_from(">I", raw, m["off"] + 440 + j * 20)[0]
                    if 0 <= cand < len(texts) and not texts[cand].lower().startswith(("cmn_envmap", "cmn_iblmap")):
                        m["tex_index"] = cand; break
    # sanity checks
    assert len(gh.gm2_list) > 0 and len(atm.atmc_list) > 0
    unique_g = len(set(x.gm2_index for x in atm.atmc_list))
    if unique_g != len(atm.atmc_list):
        print("WARNING repeated GM2 instances", pid, pre, unique_g, len(atm.atmc_list))
    # Group all geometry by material index
    groups = defaultdict(list)
    for ai, a in enumerate(atm.atmc_list):
        assert 0 <= a.gm2_index < len(gh.gm2_list), (pid, a.gm2_index)
        assert 0 <= a.mtrl_index < len(mats), (pid, a.mtrl_index)
        gm2 = gh.gm2_list[a.gm2_index]
        for q in gm2.gpmt_list:
            pos = np.asarray(q.vertex_buffer["Positions"], dtype=np.float32).reshape(-1, 3)
            nv = len(pos)
            if nv == 0: continue
            normals = np.asarray(q.vertex_buffer["Normals"], dtype=np.float32).reshape(-1, 3) if q.vertex_buffer["Normals"] else np.zeros((nv, 3), np.float32)
            uvs = np.asarray(q.vertex_buffer["TexCoords_1"], dtype=np.float32).reshape(-1, 2) if q.vertex_buffer["TexCoords_1"] else np.zeros((nv, 2), np.float32)
            assert len(normals) == nv and len(uvs) == nv, (pid, pre, gm2.name)
            # Game UVs use a bottom-left origin (Blender addon stores [u, 1-v] in bmesh).
            # glTF texture coordinates are top-left, so flip V for the GLB copy only.
            uvs = np.array(uvs, dtype=np.float32, copy=True)
            uvs[:, 1] = 1.0 - uvs[:, 1]
            if W is not None:
                M = W[a.fram_index]
                pos = (pos.astype(np.float64) @ M[:3,:3].T + M[:3,3]).astype(np.float32)
                nr = (normals.astype(np.float64) @ np.linalg.inv(M[:3,:3])).astype(np.float32) if False else (normals.astype(np.float64) @ M[:3,:3].T).astype(np.float32)
                normals = nr
            idx = np.asarray(q.face_buffer, dtype=np.uint32).reshape(-1, 3)
            if len(idx) and int(idx.max()) >= nv:
                raise ValueError(f"index out of range {pid} {pre} {gm2.name}: {idx.max()} >= {nv}")
            # drop degenerate triangles (same index twice)
            if len(idx):
                ok = (idx[:,0]!=idx[:,1]) & (idx[:,1]!=idx[:,2]) & (idx[:,0]!=idx[:,2])
                idx = idx[ok]
            groups[a.mtrl_index].append((pos, normals, uvs, idx, gm2.name))
    if verbose: print(f"export {pid} {pre}: gm2={len(gh.gm2_list)} atmc={len(atm.atmc_list)} materials_used={len(groups)}", flush=True)
    gl = GLB(); meshes_prims = []; materials = []; textures = []; images = []; texcache = {}; pngcache = {}
    for mi in sorted(groups):
        m = mats[mi]
        parts = groups[mi]
        pos_all = np.concatenate([p[0] for p in parts], axis=0)
        nr_all = np.concatenate([p[1] for p in parts], axis=0)
        uv_all = np.concatenate([p[2] for p in parts], axis=0)
        # fix zero normals by geometric normals
        ln = np.linalg.norm(nr_all, axis=1)
        badn = (ln < 1e-5) | ~np.isfinite(ln)
        if badn.any():
            nr_all[~np.isfinite(nr_all)] = 0
            nr_all[badn] = [0, 1, 0]
            ln = np.linalg.norm(nr_all, axis=1); ln[ln < 1e-12] = 1
        nr_all = nr_all / ln[:, None]
        base = 0; inds = []
        for p in parts:
            inds.append(p[3] + base); base += len(p[0])
        idx_all = np.concatenate(inds, axis=0) if inds else np.zeros((0,3), np.uint32)
        # GLTF expects triangles; indices flattened
        idx_flat = idx_all.reshape(-1).astype(np.uint32)
        a_pos = gl.add_accessor(pos_all, 5126, "VEC3", 34962, minmax=True)
        a_nr = gl.add_accessor(nr_all, 5126, "VEC3", 34962)
        a_uv = gl.add_accessor(uv_all, 5126, "VEC2", 34962)
        a_ix = gl.add_accessor(idx_flat.reshape(-1, 1), 5125, "SCALAR", 34963) if False else None
        # SCALAR accessor builder expects shape (n,1) and ncomp=1
        vi = gl.add_view(idx_flat.astype(np.uint32).tobytes(), 34963)
        gl.accessors.append({"bufferView": vi, "componentType": 5125, "count": int(len(idx_flat)), "type": "SCALAR"})
        a_ix = len(gl.accessors) - 1
        prim = {"attributes": {"POSITION": a_pos, "NORMAL": a_nr, "TEXCOORD_0": a_uv}, "indices": a_ix, "mode": 4, "material": len(materials)}
        # glTF material
        md = {"name": m["name"], "doubleSided": True,
              "pbrMetallicRoughness": {"metallicFactor": 0.0, "roughnessFactor": 0.65}}
        ti = m.get("tex_index")
        texname = texts[ti] if (ti is not None and 0 <= ti < len(texts)) else None
        if texname and not texname.lower().startswith(("cmn_envmap", "cmn_iblmap")):
            tp = find_texture(pid, texname)
            if tp:
                if tp not in texcache:
                    png, size = dds_to_png(tp)
                    gl._align(4); off = len(gl.bin); gl.bin.extend(png)
                    gl.views.append({"buffer": 0, "byteOffset": off, "byteLength": len(png)})
                    images.append({"bufferView": len(gl.views)-1, "mimeType": "image/png", "name": texname})
                    texcache[tp] = len(images) - 1
                timg = texcache[tp]
                # map image to a texture + sampler
                tidx = next((k for k,t in enumerate(textures) if t["source"] == timg), None)
                if tidx is None:
                    textures.append({"source": timg, "sampler": 0}); tidx = len(textures) - 1
                md["pbrMetallicRoughness"]["baseColorTexture"] = {"index": tidx}
                if "cxexxxx" in m.get("shader", ""):
                    md["alphaMode"] = "BLEND"
        else:
            md["pbrMetallicRoughness"]["baseColorFactor"] = [0.62, 0.62, 0.62, 1.0]
        materials.append(md); meshes_prims.append(prim)
    glbname = f"{pre}_{pid}.glb"; outpath = os.path.join(outdir, glbname)
    doc = {"asset": {"version": "2.0", "generator": "Macross30 PIDX/MDL headless exporter"},
           "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"mesh": 0, "name": f"{pre}_{pid}"}],
           "meshes": [{"name": f"{pre}_{pid}", "primitives": meshes_prims}],
           "materials": materials,
           "images": images, "textures": textures,
           "samplers": [{"magFilter": 9729, "minFilter": 9987, "wrapS": 10497, "wrapT": 10497}]}
    total = gl.finish(doc, outpath)
    return dict(pid=pid, pre=pre, glb=outpath, bytes=total, materials=len(materials), images=len(images), primitives=len(meshes_prims), source=path)

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ids", default="000,010,110,171,17e,190,210,220,250,270,290,300,305,510,b61,km0")
    ap.add_argument("--pres", default="mf")
    ap.add_argument("--out", default=r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked\aircraft_viewer\glb")
    ap.add_argument("--skin-rest", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    results=[]; t0=time.time()
    for pre in a.pres.split(","):
        for pid in a.ids.split(","):
            try: results.append(export_model(pid, pre, a.out, skin_rest=a.skin_rest))
            except Exception as ex:
                import traceback; traceback.print_exc(); print("FAILED", pid, pre, ex)
    with open(os.path.join(os.path.dirname(a.out), f"export_{'_'.join(a.pres.split(','))}.json"), "w", encoding="utf-8") as f: json.dump(results, f, ensure_ascii=False, indent=2)
    print("DONE", len(results), "in", round(time.time()-t0,1), "seconds; total bytes", sum(r["bytes"] for r in results))
