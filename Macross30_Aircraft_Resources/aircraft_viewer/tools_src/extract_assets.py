"""Extract Macross 30 aircraft-related asset trees from the PIDX packs.
Read-only on the game dump; writes decompressed files under OUT.
"""
import sys, os, json, time, hashlib, collections
sys.path.insert(0, r"C:\sky\macross30\tools")
from m30lib import Pidx

IDX = r"D:\新建文件夹\MC ac8 mod\0051_PS3\PS3_GAME\USRDIR\data\pack\pack.idx"
ROOT = r"D:\新建文件夹\MC ac8 mod\0051_PS3\PS3_GAME\USRDIR"
OUT = r"D:\新建文件夹\MC ac8 mod\0051_PS3_unpacked"
MANIFEST = r"C:\sky\macross30\analysis\extract_manifest.tsv"
SUMMARY = r"C:\sky\macross30\analysis\extract_summary.json"
CATEGORIES = ["data/ms/", "data/addpack/", "data/commontexture/", "data/weapon/", "data/cockpit/", "data/arms/"]

def main():
    t0 = time.time()
    P = Pidx(IDX)
    E = P.entries
    parent = {}
    for i, e in enumerate(E):
        if e["is_folder"] and e["pno"]:
            for c in range(e["off"], e["off"] + e["pno"]):
                parent[c] = i
    cache = {}
    def logical(i):
        v = cache.get(i)
        if v is not None: return v
        parts = []
        j = i
        while True:
            parts.append(E[j]["name"])
            if j not in parent: break
            j = parent[j]
        v = "/".join(reversed(parts))
        cache[i] = v
        return v
    selected = []
    seen_paths = collections.Counter()
    for i, e in enumerate(E):
        if e["is_folder"]: continue
        lp = logical(i)
        if any(lp.startswith(p) for p in CATEGORIES):
            # sanity: no path traversal or invalid windows filename chars
            if any(ch in lp for ch in '<>:"|?*') or any(part in ('', '.', '..') for part in lp.split('/')):
                print("UNSAFE PATH", repr(lp)); continue
            seen_paths[lp] += 1
            selected.append((i, lp, e))
    dups = {k: v for k, v in seen_paths.items() if v > 1}
    print("selected files:", len(selected), "duplicate logical paths:", len(dups), flush=True)
    if dups: print(list(dups.items())[:20])

    os.makedirs(OUT, exist_ok=True)
    os.makedirs(os.path.dirname(MANIFEST), exist_ok=True)
    stats = collections.defaultdict(lambda: dict(files=0, decoded_bytes=0, unknown=0))
    kinds = collections.Counter()
    errors = []
    rows = []
    with open(MANIFEST, "w", encoding="utf-8", newline="") as mf:
        mf.write("idx\tpath\tpack\toff\tsize\tzsize\tcompression\tsha256\n")
        for n, (i, lp, e) in enumerate(selected):
            cat = next(p for p in CATEGORIES if lp.startswith(p))
            try:
                data, kind = P.read_entry(e, ROOT)
                if len(data) != e["size"]:
                    raise ValueError(f"decoded length {len(data)} != index size {e['size']}")
                outp = os.path.join(OUT, *lp.split("/"))
                os.makedirs(os.path.dirname(outp), exist_ok=True)
                with open(outp, "wb") as f:
                    f.write(data)
                h = hashlib.sha256(data).hexdigest()
                # verify written file
                if os.path.getsize(outp) != len(data) or hashlib.sha256(open(outp, "rb").read()).hexdigest() != h:
                    raise IOError("written file failed verification: " + lp)
                rows.append((i, lp, e["packname"], e["off"], e["size"], e["zsize"], kind, h))
                mf.write("\t".join(map(str, rows[-1])) + "\n")
                kinds[kind] += 1
                s = stats[cat]; s["files"] += 1; s["decoded_bytes"] += len(data); s["unknown"] += (kind == "unknown")
            except Exception as ex:
                errors.append((i, lp, repr(ex)))
                print("ERR", i, lp, repr(ex), flush=True)
            if (n + 1) % 500 == 0:
                print(f"{n+1}/{len(selected)} elapsed {time.time()-t0:.1f}s", flush=True)
    P.close()
    summary = dict(total_files=len(rows), total_decoded_bytes=sum(r[4] for r in rows), kinds=dict(kinds),
                   categories={k: dict(v) for k, v in stats.items()}, errors=errors,
                   elapsed_sec=round(time.time()-t0, 1), out=OUT)
    with open(SUMMARY, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2)[:4000])

if __name__ == "__main__":
    main()
