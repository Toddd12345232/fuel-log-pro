"""index.json: every list people can download, with its size and checksum. The app refuses a file that doesn't match, so this runs after any list has changed.
  python3 -I packs.py <folder with the lists>"""
import gzip, hashlib, json, os, sys
def index(OUT):
    out = {}
    for f in sorted(os.listdir(OUT)):
        i = f[:-5]
        if not f.endswith(("-fuel.json", "-park.json")): continue
        b = open(os.path.join(OUT, f), "rb").read(); d = json.loads(b); assert d["id"] == i and d["v"] == 1 and len(d["made"]) == 10, f
        assert b.startswith(b'{"v":1,"id":"' + i.encode() + b'"'), f
        out[i] = {"bytes": len(b), "zip": len(gzip.compress(b, 6)), "sha": hashlib.sha256(b).hexdigest(), "made": d["made"]}; print(i, d["made"], f"{len(b) / 1e6:.2f} MB, {out[i]['zip'] / 1e6:.2f} MB to download")
    json.dump({"v": 1, "packs": out}, open(os.path.join(OUT, "index.json"), "w"), indent=0)
if __name__ == "__main__": index(sys.argv[1])
