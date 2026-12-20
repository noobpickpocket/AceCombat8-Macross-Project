"""Headless metadata reader for Macross 30 MDL files (based on the
GreenTrafficLight/Macross-30-Blender-Addon parser layout, MIT-style community research).
Only reads headers: materials, texture names, frame names.
"""
import struct

class Reader:
    def __init__(self, data, pos=0):
        self.d = data; self.p = pos
    def u32(self):
        v = struct.unpack_from(">I", self.d, self.p)[0]; self.p += 4; return v
    def i32(self):
        v = struct.unpack_from(">i", self.d, self.p)[0]; self.p += 4; return v
    def u16(self):
        v = struct.unpack_from(">H", self.d, self.p)[0]; self.p += 2; return v
    def f32(self):
        v = struct.unpack_from(">f", self.d, self.p)[0]; self.p += 4; return v
    def s(self, n):
        b = self.d[self.p:self.p+n]; self.p += n
        return b.split(b"\0",1)[0].decode("utf-8", "replace")

def parse_mtrl_chunk(data, start):
    """MTRH chunk: returns (list of material dicts, chunk end)."""
    r = Reader(data, start + 4)
    size = r.u32(); r.u32(); r.u32(); count = r.u32()
    mtrls = []
    for i in range(count):
        cs = r.p
        t = data[cs:cs+4]; csize = struct.unpack_from(">I", data, cs+4)[0]
        r.p = cs + 16
        name = r.s(256)
        flag = r.u32()
        shader = r.s(32)
        props = data[r.p:r.p+88]; r.p += 88
        unknown_count = r.u32()
        extra = data[r.p:r.p+40]; r.p += 40
        tex_index = None
        for j in range(unknown_count):
            if (j == 0 and unknown_count < 5) or (j == 1 and unknown_count == 5):
                tex_index = r.u32(); r.p += 16
            else:
                r.p += 20
        mtrls.append(dict(name=name, shader=shader, tex_index=tex_index, unknown_count=unknown_count, size=csize, off=cs))
        r.p = cs + 16 + csize   # material 'size' excludes its 16-byte chunk header
        if r.p > len(data):
            raise ValueError("material overruns file")
    return mtrls, r.p

def parse_tex_chunk(data, start):
    r = Reader(data, start + 4); size = r.u32()
    count = r.u32(); namesize = r.u32()
    names = []
    if count > 10000 or namesize > 4096:
        raise ValueError(f"implausible TEX header count={count} namesize={namesize} at {start}")
    for i in range(count):
        names.append(r.s(namesize))
    return names, max(r.p, start + size)

def parse_frah_chunk(data, start):
    r = Reader(data, start + 4); size = r.u32(); r.u32(); r.u32()
    pos = r.p
    count = r.u32(); frames = []
    for i in range(count):
        cs = r.p
        csize = struct.unpack_from(">I", data, cs+4)[0]
        r.p = cs + 16
        idx = r.i32(); name = r.s(36)
        parent = r.i32(); child = r.i32(); sibling = r.i32()
        quat = tuple(round(r.f32(),5) for _ in range(4))
        sc = tuple(round(r.f32(),5) for _ in range(3))
        frames.append(dict(index=idx, name=name, parent=parent, child=child, sibling=sibling, quat=quat, scale=sc, size=csize))
        r.p = cs + 16 + csize
        if r.p > len(data):
            raise ValueError("frame overruns file")
    return frames, r.p

def inspect_mdl(data, max_chunks=30):
    """Returns metadata dict. Layout observed: 24-byte HLDM/_LDM header then chunks."""
    out = dict(materials=[], textures=[], frames=[], chunks=[])
    p = 24
    n = len(data)
    while p + 8 <= n and len(out["chunks"]) < max_chunks:
        tag = data[p:p+4]
        try: ts = tag.decode("ascii")
        except: ts = repr(tag)
        size = struct.unpack_from(">I", data, p+4)[0]
        if size < 0 or p + 16 + size > n:
            # invalid tail
            out["chunks"].append(dict(tag=ts, off=p, size=size, bad=True)); break
        out["chunks"].append(dict(tag=ts, off=p, size=size))
        end = p + 16 + size   # block size excludes its 16-byte header (tag,size,version,pad)
        try:
            if tag == b"HRTM":  # MTRH (reversed string in file)
                out["materials"], end = parse_mtrl_chunk(data, p)
            elif tag.strip() in (b"XET", b"TEX"):
                out["textures"], end = parse_tex_chunk(data, p)
            elif tag == b"HARF":  # FRAH
                out["frames"], end = parse_frah_chunk(data, p)
        except Exception as ex:
            out.setdefault("errors", []).append(f"{ts}: {ex}")
        if end <= p:
            out.setdefault("errors", []).append(f"no progress at {p}")
            break
        p = end
    return out

if __name__ == "__main__":
    import sys, json
    for fn in sys.argv[1:]:
        data = open(fn, "rb").read()
        info = inspect_mdl(data)
        print("=====", fn, len(data), "chunks:", [(c["tag"], c["size"], c.get("bad", False)) for c in info["chunks"]])
        print("materials:", [(m["name"], m["shader"], m["tex_index"], m["unknown_count"]) for m in info["materials"]])
        print("textures:", info["textures"])
        print("frames:", [(f["index"], f["name"], f["parent"]) for f in info["frames"]][:80])
        print("errors:", info.get("errors"))
