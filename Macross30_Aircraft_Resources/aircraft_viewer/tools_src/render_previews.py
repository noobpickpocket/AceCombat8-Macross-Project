"""Software-render textured Macross 30 models from our exported GLBs (no display required).
Uses trimesh only for GLB loading; rasterization is a small numba orthographic z-buffer.
"""
import sys, os, math, argparse, time
sys.path.insert(0, r"C:\sky\macross30\tools\pylibs")
import numpy as np
import trimesh
from PIL import Image, ImageDraw, ImageFont
from numba import njit

GLB_DIR = r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked\aircraft_viewer\glb"
OUT_DIR = r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked\aircraft_viewer\preview"

@njit(cache=True)
def raster_material(sx, sy, sz, nx, ny, nz, tu, tv, faces, tex, base, use_tex, zbuf, img, L, do_alpha):
    H, W = zbuf.shape
    th, tw = tex.shape[0], tex.shape[1]
    for fi in range(faces.shape[0]):
        i0 = faces[fi, 0]; i1 = faces[fi, 1]; i2 = faces[fi, 2]
        x0 = sx[i0]; x1 = sx[i1]; x2 = sx[i2]
        y0 = sy[i0]; y1 = sy[i1]; y2 = sy[i2]
        z0 = sz[i0]; z1 = sz[i1]; z2 = sz[i2]
        minx = int(math.floor(min(x0, min(x1, x2)))); maxx = int(math.ceil(max(x0, max(x1, x2))))
        miny = int(math.floor(min(y0, min(y1, y2)))); maxy = int(math.ceil(max(y0, max(y1, y2))))
        if minx < 0: minx = 0
        if miny < 0: miny = 0
        if maxx > W - 1: maxx = W - 1
        if maxy > H - 1: maxy = H - 1
        if maxx < minx or maxy < miny: continue
        den = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(den) < 1e-9: continue
        for py in range(miny, maxy + 1):
            y = py + 0.5
            for px in range(minx, maxx + 1):
                x = px + 0.5
                w0 = ((y1 - y2) * (x - x2) + (x2 - x1) * (y - y2)) / den
                w1 = ((y2 - y0) * (x - x2) + (x0 - x2) * (y - y2)) / den
                w2 = 1.0 - w0 - w1
                if w0 < -1e-5 or w1 < -1e-5 or w2 < -1e-5: continue
                z = w0 * z0 + w1 * z1 + w2 * z2
                if z >= zbuf[py, px] - 1e-4: continue
                # interpolated normal in camera space
                nnx = w0 * nx[i0] + w1 * nx[i1] + w2 * nx[i2]
                nny = w0 * ny[i0] + w1 * ny[i1] + w2 * ny[i2]
                nnz = w0 * nz[i0] + w1 * nz[i1] + w2 * nz[i2]
                il = 1.0 / (math.sqrt(nnx * nnx + nny * nny + nnz * nnz) + 1e-9)
                lam = abs((nnx * L[0] + nny * L[1] + nnz * L[2]) * il)
                shade = 0.55 + 0.55 * (lam ** 0.75)
                r = base[0]; g = base[1]; b = base[2]; a = base[3]
                if use_tex:
                    u = w0 * tu[i0] + w1 * tu[i1] + w2 * tu[i2]
                    v = w0 * tv[i0] + w1 * tv[i1] + w2 * tv[i2]
                    u = u - math.floor(u)
                    v = v - math.floor(v)
                    ix = int(u * (tw - 1) + 0.5); iy = int(v * (th - 1) + 0.5)
                    if ix < 0: ix = 0
                    if ix >= tw: ix = tw - 1
                    if iy < 0: iy = 0
                    if iy >= th: iy = th - 1
                    r = tex[iy, ix, 0]; g = tex[iy, ix, 1]; b = tex[iy, ix, 2]; a = tex[iy, ix, 3]
                if do_alpha and a < 0.08: continue
                rr = min(1.0, r * shade); gg = min(1.0, g * shade); bb = min(1.0, b * shade)
                if do_alpha and a < 0.97:
                    img[py, px, 0] = img[py, px, 0] * (1 - a) + rr * a
                    img[py, px, 1] = img[py, px, 1] * (1 - a) + gg * a
                    img[py, px, 2] = img[py, px, 2] * (1 - a) + bb * a
                else:
                    img[py, px, 0] = rr; img[py, px, 1] = gg; img[py, px, 2] = bb
                    zbuf[py, px] = z

def basis_from_dir(direction, up=(0.0, 1.0, 0.0)):
    """direction = vector from target toward camera."""
    d = np.asarray(direction, dtype=np.float64); d /= np.linalg.norm(d)
    f = -d
    up = np.asarray(up, dtype=np.float64)
    r = np.cross(f, up); r /= np.linalg.norm(r)
    u = np.cross(r, f); u /= np.linalg.norm(u)
    return r, u, f

def load_scene(glb_path):
    return trimesh.load(glb_path, process=False)

def render_scene(scene, out_path, direction=(1.0, 0.75, 1.45), up=(0.0, 1.0, 0.0), W=1200, H=900, ss=2, margin=0.07, bg=(0.055, 0.07, 0.10), alpha_all=False, label=None, vflip=False):
    """Returns path. Renders supersampled then downsamples."""
    SW, SH = W * ss, H * ss
    # collect global bbox over scene geometry
    geoms = list(scene.geometry.values())
    allv = np.concatenate([np.asarray(g.vertices, dtype=np.float64) for g in geoms], axis=0)
    mn = allv.min(axis=0); mx = allv.max(axis=0); center = (mn + mx) / 2
    r, u, f = basis_from_dir(direction, up)
    rel = allv - center
    cx = rel @ r; cy = rel @ u; cz = rel @ f
    # scale with margin based on projected extents
    ex = cx.max() - cx.min(); ey = cy.max() - cy.min()
    scale = min((SW * (1 - 2 * margin)) / ex, (SH * (1 - 2 * margin)) / ey)
    cx0 = (cx.min() + cx.max()) / 2; cy0 = (cy.min() + cy.max()) / 2
    img = np.empty((SH, SW, 3), dtype=np.float32); img[:, :, 0] = bg[0]; img[:, :, 1] = bg[1]; img[:, :, 2] = bg[2]
    # subtle vertical gradient
    grad = np.linspace(0.9, 1.12, SH, dtype=np.float32)[:, None, None]
    img *= grad
    zbuf = np.full((SH, SW), np.inf, dtype=np.float32)
    # light in camera space: from upper-left-front
    L = np.array([-0.35, 0.55, -0.75], dtype=np.float32); L /= np.linalg.norm(L)
    for g in geoms:
        v = np.asarray(g.vertices, dtype=np.float64) - center
        sx = (W / 2 * ss + ((v @ r) - cx0) * scale).astype(np.float32) if False else None
        px = (((v @ r) - cx0) * scale + SW / 2).astype(np.float32)
        py = (SH / 2 - ((v @ u) - cy0) * scale).astype(np.float32)
        pz = (v @ f).astype(np.float32)
        # vertex normals from trimesh or geometric
        try:
            n = np.asarray(g.vertex_normals, dtype=np.float64)
        except Exception:
            n = np.zeros_like(v)
        if n.shape != v.shape: n = np.zeros_like(v)
        # detect bad normals
        ln = np.linalg.norm(n, axis=1)
        if np.mean(ln < 0.5) > 0.05:
            # calculate angle-weighted-ish vertex normals from face cross products
            n = np.zeros_like(v)
            faces = np.asarray(g.faces)
            fn = np.cross(v[faces[:,1]] - v[faces[:,0]], v[faces[:,2]] - v[faces[:,0]])
            for k in range(3):
                np.add.at(n, faces[:,k], fn)
            ln = np.linalg.norm(n, axis=1)
        ln[ln < 1e-10] = 1.0
        n = n / ln[:, None]
        ncr = n @ r; ncu = n @ u; ncf = n @ f
        faces = np.asarray(g.faces, dtype=np.int32)
        uv = getattr(g.visual, "uv", None)
        if uv is None:
            tu = np.zeros(len(v), dtype=np.float32); tv = np.zeros(len(v), dtype=np.float32)
        else:
            uv = np.asarray(uv, dtype=np.float64)
            tu = uv[:,0].astype(np.float32); tv = uv[:,1].astype(np.float32)
            if vflip: tv = 1.0 - tv
        mat = getattr(g.visual, "material", None)
        tex = np.zeros((1,1,4), dtype=np.float32); tex[0,0] = [0.6,0.6,0.6,1.0]
        base = np.array([0.62,0.62,0.64,1.0], dtype=np.float32)
        use_tex = False; do_alpha = False
        if mat is not None:
            imgp = getattr(mat, "baseColorTexture", None)
            if imgp is not None:
                try:
                    timg = imgp.convert("RGBA")
                    arr = np.asarray(timg, dtype=np.float32) / 255.0
                    # flip vertical? keep raw glTF UV convention: glTF textures top-left origin, our UV taken raw from game.
                    tex = np.ascontiguousarray(arr.astype(np.float32))
                    use_tex = True
                except Exception as ex:
                    print("tex load err", ex)
            mode = getattr(mat, "alphaMode", None)
            do_alpha = (mode == "BLEND")
        raster_material(px, py, pz, ncr.astype(np.float32), ncu.astype(np.float32), ncf.astype(np.float32),
                        tu, tv, faces, tex, base, use_tex, zbuf, img, L, do_alpha)
    # downsample
    im8 = np.clip(img, 0, 1)
    # gamma-ish brightness
    im8 = (np.power(im8, 1 / 1.15) * 255).astype(np.uint8)
    pil = Image.fromarray(im8, "RGB").resize((W, H), Image.LANCZOS)
    if label:
        d = ImageDraw.Draw(pil)
        try: font = ImageFont.truetype(r"C:\Windows\Fonts\segoeui.ttf", 26)
        except: font = None
        d.text((16, 14), label, fill=(235, 240, 250), font=font)
    pil.save(out_path)
    return out_path

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pid", default="171"); ap.add_argument("--pre", default="mf")
    ap.add_argument("--view", default="hero")
    ap.add_argument("--out", default=None)
    ap.add_argument("--w", type=int, default=1200); ap.add_argument("--h", type=int, default=900)
    a = ap.parse_args()
    views = {"hero": ((1.0, 0.75, 1.45), (0.0,1.0,0.0)), "top": ((0.0001,1.0,0.0),(0.0,0.0,1.0)), "front": ((0.0001,0.2,1.0),(0.0,1.0,0.0)), "left": ((-1.0,0.45,1.0),(0.0,1.0,0.0)), "right": ((1.0,0.45,-0.8),(0.0,1.0,0.0))}
    dr, up = views[a.view]
    sc = load_scene(os.path.join(GLB_DIR, f"{a.pre}_{a.pid}.glb"))
    out = a.out or os.path.join(OUT_DIR, f"{a.pre}_{a.pid}_{a.view}.png")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    t=time.time(); render_scene(sc, out, direction=dr, up=up, W=a.w, H=a.h, label=f"{a.pre}_{a.pid}")
    print("rendered", out, "in", round(time.time()-t,1), "s")
