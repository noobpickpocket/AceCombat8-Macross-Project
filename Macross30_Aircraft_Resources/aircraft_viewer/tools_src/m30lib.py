"""Minimal read-only parser for Macross 30 PS3 PIDX pack.idx + data packs.

PIDX layout (little-endian):
  magic 'PIDX'
  u32 packs_off, packs, info_off, files, dummy, offset2, offset2_size,
      names_off, names_size
  pack table: 32-byte records (name_off,0,0,0, md5[16])
  info table: 6 u32 per record: is_folder, name_off, pack_name_off, offset, size, zsize
  if is_folder != 0 the record is a directory record and the last fields are not file data
  names blob is a pool of null-terminated names referenced by offsets from its start.
"""
import os, struct, zlib, json

class Pidx:
    def __init__(self, idx_path):
        self.idx_path = idx_path
        with open(idx_path, "rb") as f:
            b = f.read()
        self.raw = b
        if b[:4] != b"PIDX":
            raise ValueError("not a PIDX file")
        (self.packs_off, self.packs, self.info_off, self.files, self.dummy,
         self.offset2, self.offset2_size, self.names_off, self.names_size) = struct.unpack_from("<9I", b, 4)
        self.names = b[self.names_off:self.names_off + self.names_size]
        self.packnames = []
        for i in range(self.packs):
            no = struct.unpack_from("<I", b, self.packs_off + i * 32)[0]
            self.packnames.append(self.str(no))
        self.entries = []
        for i in range(self.files):
            a, no, pno, off, size, zsize = struct.unpack_from("<6I", b, self.info_off + i * 24)
            e = {"idx": i, "is_folder": bool(a), "name": self.str(no), "name_off": no,
                 "off": off, "size": size, "zsize": zsize, "pno": pno}
            if not a:
                e["packname"] = self.str(pno)
            self.entries.append(e)
        self._handles = {}

    def str(self, off):
        if off >= len(self.names):
            return f"<bad:{off}>"
        e = self.names.find(b"\0", off)
        if e < 0:
            e = len(self.names)
        return self.names[off:e].decode("utf-8", "replace")

    def pack_path(self, e, root):
        # packname is relative to USRDIR, e.g. data/pack/data2.dat
        return os.path.join(root, *e["packname"].split("/"))

    def raw_entry(self, e, root):
        path = self.pack_path(e, root)
        f = self._handles.get(path)
        if f is None:
            f = open(path, "rb")
            self._handles[path] = f
        f.seek(e["off"])
        if e["zsize"] == 0 or e["zsize"] >= e["size"]:
            data = f.read(e["size"])
        else:
            data = f.read(e["zsize"])
        if len(data) != (e["size"] if (e["zsize"] == 0 or e["zsize"] >= e["size"]) else e["zsize"]):
            raise IOError(f"short read for {e['name']} at {e['off']}")
        return data

    def close(self):
        for f in self._handles.values():
            f.close()
        self._handles.clear()

    def read_entry(self, e, root, allow_unknown=True):
        """Return (data, kind) where kind is raw/zlib/segs/unknown."""
        if e["is_folder"]:
            raise ValueError("folder entry")
        if e["zsize"] == 0 or e["zsize"] >= e["size"]:
            return self.raw_entry(e, root), "raw"
        raw = self.raw_entry(e, root)
        out, kind = decompress_payload(raw, e["size"])
        if kind == "unknown" and not allow_unknown:
            raise ValueError("unknown compressed payload")
        return out, kind


def decode_segs(raw, expected_size=None):
    """Decode Macross 'segs' chunked-deflate container (QuickBMS SEGS_UNPACK semantics)."""
    if raw[:4] != b"segs":
        raise ValueError("not segs")
    flags, chunks, full_size, full_zsize = struct.unpack_from(">HHII", raw, 4)
    base_off = 0
    base2_off = 16 + chunks * 8
    out = bytearray(full_size)
    workaround = False
    first_off = struct.unpack_from(">I", raw, 16 + 4)[0] - 1
    if first_off == 0:
        workaround = True
    pos = 16
    for i in range(chunks):
        zsize, size, off = struct.unpack_from(">HHI", raw, pos)
        pos += 8
        off -= 1
        off += base2_off if workaround else base_off
        if size == 0:
            size = 0x10000
        if size == zsize:
            chunk = raw[off:off + zsize]
        else:
            chunk = zlib.decompress(raw[off:off + zsize], -15)
            if len(chunk) != size:
                raise ValueError(f"segs chunk {i} decoded {len(chunk)} != {size}")
        # QuickBMS appends sequentially to the memory file
        start = sum((struct.unpack_from(">H", raw, 16 + j * 8 + 2)[0] or 0x10000) for j in range(i))
        out[start:start + len(chunk)] = chunk
    if expected_size is not None and len(out) != expected_size:
        raise ValueError(f"segs full size {len(out)} != expected {expected_size}")
    return bytes(out), dict(flags=flags, chunks=chunks, full_size=full_size, full_zsize=full_zsize)


def decompress_payload(raw, expected_size=None):
    if raw[:4] == b"segs":
        out, _info = decode_segs(raw, expected_size)
        return out, "segs"
    if raw[:4] in (b" 3;0", b" 3;1"):
        return raw, "unknown"
    try:
        out = zlib.decompress(raw)
        return out, "zlib"
    except Exception:
        # some titles use raw deflate
        try:
            out = zlib.decompress(raw, -15)
            return out, "rawdeflate"
        except Exception:
            return raw, "unknown"

if __name__ == "__main__":
    import sys
    p = Pidx(sys.argv[1])
    print("packs", p.packnames)
    from collections import Counter
    print(Counter(e["packname"] for e in p.entries if not e["is_folder"]))
