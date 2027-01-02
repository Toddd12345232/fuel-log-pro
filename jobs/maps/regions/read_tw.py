#!/usr/bin/env python3
"""Gathers the sources of Taiwan's lists → raw/tw-*.json.gz. Then build_tw.py, build_packs.py and upload Privacy page/data/.

  python3 tools/regions/read_tw.py [cities] [osm] [ocm] [overture=2026-12-16.0]     (nothing named: the first three; Overture needs pyarrow, 3 minutes)
The weekly job on GitHub runs it. Taichung's and Kaohsiung's sites don't answer GitHub's computers, so those two are read on the Mac (from_mac.py); a list that
can't be read keeps its last copy in raw/, with the day it was read.

Terms, read 2 Jan 2027:
- The cities' lists and the holidays: Open Government Data License, version 1.0 (政府資料開放授權條款－第1版, https://data.gov.tw/license): free, also in apps that are
  sold, may be changed; name who gave it, and the licence. Compatible with CC BY 4.0.
- OpenStreetMap (ODbL), Open Charge Map (its own members' places, CC BY 4.0), Overture Maps (see read_overture.py).
- NOT used: CPC's station list (vipmbr.cpc.com.tw answers nobody outside Taiwan), TDX, the transport ministry's service (needs an account), the energy agency's
  price site (turns programs away), Taichung's motoretag service (its robots.txt asks programs to stay away; the same positions are in dataset 84195).
  None of these is to be got around."""
import concurrent.futures as cf, csv, gzip, io, json, os, re, subprocess, sys, time
import xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = (os.environ.get("MAPS_RAW") or HERE + "/raw") + "/"
def get(u, data=None, wait=45, tries=3):
    a = ["/usr/bin/curl", "-sfL", "-m", str(wait), "-A", "fuel-map-builder/1.0", u] + (["--data-urlencode", "data=" + data] if data else [])
    for n in range(tries):   # a city's server sometimes doesn't answer the first time
        r = subprocess.run(a, capture_output=True)
        if r.stdout and not r.returncode: break
        time.sleep(2 + 3 * n)
    if r.returncode or not r.stdout: raise SystemExit(f"no answer ({r.returncode}): {u[:90]}")
    return r.stdout
def save(f, d):
    with open(RAW + f, "wb") as o: o.write(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))   # the same content gives the same file
    print(f, f"{os.path.getsize(RAW + f) / 1e6:.2f} MB", flush=True)
rows = lambda b: list(csv.DictReader(io.StringIO(b.decode("utf-8-sig").lstrip("\ufeff"))))

CITY = {   # what, the dataset on data.gov.tw (or the city's own page), the address
  "taipei": "https://tcgbusfs.blob.core.windows.net/blobtcmsv/TCMSV_alldesc.json",
  "ntpc": "https://data.ntpc.gov.tw/api/datasets/b1464ef0-9c7c-4a6f-abf7-6bdf32847e68/json?size=1000&page=",
  "taoyuan": "https://opendata.tycg.gov.tw/api/dataset/f4cc0b12-86ac-40f9-8745-885bddc18f79/resource/0daad6e6-0632-44f5-bd25-5e1de1e9146f/download",
  "taichung1": "https://newdatacenter.taichung.gov.tw/api/v1/no-auth/resource.download?rid=098d6e7d-9615-4f78-be30-d902436c9a0",
  "taichung2": "https://newdatacenter.taichung.gov.tw/api/v1/no-auth/resource.download?rid=6e343cff-5508-47e2-8534-f34421b1e16",
  "taichung_at": "https://newdatacenter.taichung.gov.tw/api/v1/no-auth/resource.download?rid=c047b32f-b57a-459c-abd4-5969885c60a6",
  "kaohsiung": "https://data.kcg.gov.tw/File/DirectDownload/30c58c88-4f53-45a0-8393-e655feaaa65b",
  "kaohsiung2": "https://data.kcg.gov.tw/File/directDownload/aeb8ba3c-8eec-49f6-8768-91218c819909",
  "tainan": "https://data.tainan.gov.tw/File/ResourceCsvDownload/24b8d897-7971-45f9-8489-b4918ee41ed7",
  "tainan2": "https://data.tainan.gov.tw/File/ResourceCsvDownload/2949d6be-4a40-4ac1-af2c-945fd634a5c2"}
def catalogue(no):   # the addresses a data.gov.tw dataset has today: some change with each new file
    d = json.loads(get(f"https://data.gov.tw/api/v2/rest/dataset/{no}"))["result"]; return [(x.get("resourceDescription") or "", x["resourceDownloadUrl"]) for x in d["distribution"]]
PHONE = re.compile(r"\(?0\d{1,3}\)?[-\s]?\d{3,4}[-\s]?\d{3,4}(?:\s*[#轉]\s*\d+)?"); CONTACT = re.compile(r"^tel$|^phone$|電話|聯絡|連絡|傳真|mail|負責人", re.I)
def slim(r):   # nobody's phone number is needed
    return [PHONE.sub("", v) for v in r] if isinstance(r, list) else {k: v for k, v in r.items() if not CONTACT.search(k)}
FAR = ("taichung1", "taichung2", "taichung_at", "kaohsiung", "kaohsiung2")   # these don't answer GitHub's computers
def cities(only=None):
    f = RAW + "tw-city.json.gz"; D = json.load(gzip.open(f, "rt", encoding="utf-8")) if os.path.exists(f) else {}; at = D.get("at") or {k: D.get("read", "") for k in CITY}; U = dict(CITY); long = lambda v: len(v["park"] if isinstance(v, dict) else v)
    def one(k):
        u = U[k]; no = {"taichung1": 83754, "taichung2": 83934, "taichung_at": 84195}.get(k)
        if no: u = catalogue(no)[0][1]
        if k == "ntpc":
            out = []
            for p in range(20):
                l = json.loads(get(u + str(p))); out += l
                if len(l) < 1000: return out
        b = get(u, tries=1 if k in FAR and only is None and os.environ.get("GITHUB_ACTIONS") else 3)
        if k == "taipei": d = json.loads(b)["data"]; return {"at": d["UPDATETIME"], "park": d["park"]}
        if k == "taoyuan": return [{c.tag: c.text for c in q} for q in ET.fromstring(b)]
        if k == "kaohsiung2": return [r[:13] for r in csv.reader(io.StringIO(b.decode("utf-8-sig"))) if len(r) > 12 and r[1]]
        return rows(b)
    def safe(k):
        try: v = one(k)
        except (SystemExit, ValueError, KeyError, IndexError, ET.ParseError) as e: return None, str(e) or type(e).__name__
        if k in D and not .7 <= long(v) / max(1, long(D[k])) <= 1.4: return None, f"{long(D[k])} places before, {long(v)} now"
        v = {**v, "park": [slim(r) for r in v["park"]]} if k == "taipei" else [slim(r) for r in v]
        x = (v["park"] if k == "taipei" else v)[0]; y = (D[k]["park"] if k == "taipei" else D[k])[0] if k in D else x   # the same columns?
        return (v, "") if (len(x) == len(y) if isinstance(x, list) else len(x.keys() & y.keys()) >= .7 * len(y)) else (None, "other columns than before")
    want = [k for k in U if only is None or k in only]; old = []; today = time.strftime("%Y-%m-%d")
    with cf.ThreadPoolExecutor(5) as e:
        for k, (v, why) in zip(want, e.map(safe, want)):
            if v is None:
                old.append(f"{k} of {at.get(k)}"); print(f"{k} kept as it was on {at.get(k)}: {why}")
                if k not in D: raise SystemExit("never read before: " + k)
            else: D[k] = v; at[k] = today
    D["at"] = at; D["read"] = min(at[k] for k in U); print({k: long(D[k]) for k in U}); save("tw-city.json.gz", D); print("KEPT OLD:", ", ".join(old) if old else "nothing")
    if only is not None: return not old
    hol = {}   # every day off that isn't just a Saturday or Sunday, and the Saturdays people work: 2 = off
    try: days = catalogue(14718)
    except SystemExit as e: print("days off kept as they were:", e); return
    for n, u in days:
        m = re.search(r"(11[5-9])年", n)
        if m and "Google" not in n and "google" not in n:
            for r in rows(get(u)):
                d = r.get("西元日期", ""); w = r.get("星期", "")
                if re.fullmatch(r"20\d{6}", d) and r["是否放假"] == "2" and (w not in ("六", "日") or r.get("備註")): hol[d] = r.get("備註") or ""
    print("holidays", len(hol), sorted({d[:4] for d in hol}))
    if len(hol) >= 15 and str(time.localtime().tm_year) in {d[:4] for d in hol}: save("tw-holidays.json.gz", hol)
    else: print("days off kept as they were")

def osm():
    A = 'area["ISO3166-1"="TW"][admin_level]->.a;'; no = '["access"!~"^(private|customers|no|permit|employees|residents)$"]'
    Q = {"fuel": 'nwr["amenity"="fuel"](area.a);', "ev": 'nwr["amenity"="charging_station"](area.a);',
         "park": f'nwr["amenity"="parking"]{no}["fee"](area.a);nwr["amenity"="parking"]{no}["name"](area.a);nwr["amenity"="motorcycle_parking"]{no}(area.a);',
         "places": 'relation["boundary"="administrative"]["admin_level"~"^(4|7|8)$"](area.a);node["place"~"^(city|town|suburb)$"](area.a);'}
    # which county each station and district is in: a line per county, then what's inside it (raw/tw-county.csv)
    c = get("https://overpass-api.de/api/interpreter", '[out:csv(::type,::id,name,"name:en";false;"|")][timeout:80];area["ISO3166-1"="TW"]->.a;rel["boundary"="administrative"]["admin_level"="4"](area.a)->.c;foreach.c->.x(.x out tags;.x map_to_area->.m;(rel["boundary"="administrative"]["admin_level"~"^(7|8)$"](area.m);node["place"~"^(city|town|suburb)$"](area.m);nwr["amenity"="fuel"](area.m););out ids;);', 90).decode("utf-8")
    if c.count("\n") < 2000: raise SystemExit("counties: too few lines")
    open(RAW + "tw-county.csv", "w", encoding="utf-8").write(c); time.sleep(2)
    for k, q in Q.items(): save(f"tw-{k}-osm.json.gz", {"elements": json.loads(get("https://overpass-api.de/api/interpreter", f"[out:json][timeout:60];{A}({q});out center tags;", 75))["elements"]}); time.sleep(2)

def ocm():
    l = json.loads(get("https://api.github.com/repos/openchargemap/ocm-export/contents/data/TW"))
    with cf.ThreadPoolExecutor(8) as e: D = [json.loads(x) for x in e.map(lambda f: get(f["download_url"]), l)]
    D = [x for x in D if (x.get("DataProvider") or {}).get("ID", x.get("DataProviderID")) == 1]; print("Open Charge Map", len(l), "its members' own", len(D)); save("tw-ocm.json.gz", D)

def newest():   # petrol stations, car parks and chargers from Overture's newest release, if it's new and looks like the last one
    f = "tw-overture.json.gz"; old = json.load(gzip.open(RAW + f, "rt", encoding="utf-8"))
    try:
        from pyarrow import fs
        S = fs.S3FileSystem(anonymous=True, region="us-west-2"); R = sorted(x for x in (os.path.basename(i.path) for i in S.get_file_info(fs.FileSelector("overturemaps-us-west-2/release/"))) if re.fullmatch(r"20\d\d-\d\d-\d\d\.\d+", x))[-1]
        if R == old["release"]: print("Overture: still", R); return
        overture(R); n = len(json.load(gzip.open(RAW + f, "rt", encoding="utf-8"))["rows"])
        if .85 <= n / len(old["rows"]) <= 1.25: return
        print(f"Overture {R}: {len(old['rows'])} before, {n} now: kept the old one")
    except (OSError, ImportError, KeyError, TypeError, ValueError, IndexError) as e: print("Overture kept as it was:", type(e).__name__, str(e)[:200])
    save(f, old)

def overture(rel):   # petrol stations, car parks and chargers in and around Taiwan
    import struct, pyarrow as pa, pyarrow.parquet as pq
    from pyarrow import fs
    pa.set_io_thread_count(64); S = fs.S3FileSystem(anonymous=True, region="us-west-2"); F = [f for f in S.get_file_info(fs.FileSelector(f"overturemaps-us-west-2/release/{rel}/theme=places/type=place/")) if f.size]
    def parts(f):
        m = pq.ParquetFile(S.open_input_file(f.path)).metadata; ix = {m.row_group(0).column(i).path_in_schema: i for i in range(m.num_columns)}; g = []
        for k in range(m.num_row_groups):
            a, b = (m.row_group(k).column(ix["bbox." + x]).statistics for x in ("xmin", "ymin"))
            if a is None or a.max >= 118 and a.min <= 122.3 and b.max >= 21.7 and b.min <= 26.5: g.append(k)
        return [(f.path, g[i:i + 3]) for i in range(0, len(g), 3)]
    def one(j, again=4):
        out = []
        try: T = pq.ParquetFile(S.open_input_file(j[0]), pre_buffer=True).read_row_groups(j[1], columns=["geometry", "confidence", "names.primary", "basic_category", "brand.names.primary", "addresses", "sources"]).to_pylist()
        except OSError:   # the line drops now and then
            if not again: raise
            time.sleep(3); return one(j, again - 1)
        for r in T:
            a = (r["addresses"] or [{}])[0] or {}; n = (r["names"] or {}).get("primary") or ""; k = r["basic_category"] or ""; x, y = struct.unpack("<dd", r["geometry"][5:21])
            if not (118 < x < 122.3 and 21.7 < y < 26.5) or a.get("country") not in ("TW", None) or not (k in ("gas_station", "fueling_station", "parking") or "charging" in k or re.search("停車場|加油站|充電", n)): continue
            s = next((s for s in r["sources"] if s["dataset"] != "Overture"), {"dataset": "?", "update_time": ""}); out.append([k, s["dataset"], n, ((r["brand"] or {}).get("names") or {}).get("primary"), round(y, 5), round(x, 5), round(r["confidence"] or 0, 2), (s["update_time"] or "")[:7], a.get("freeform") or ""])
        return out
    with cf.ThreadPoolExecutor(5) as e: J = [j for l in e.map(parts, F) for j in l]; print(len(J), "blocks to read", flush=True); R = [r for l in e.map(one, J) for r in l]
    save("tw-overture.json.gz", {"release": rel, "rows": sorted(R, key=lambda r: (r[0], r[4], r[5]))})

if __name__ == "__main__":
    for w in sys.argv[1:] or ["cities", "osm", "ocm"]: {"cities": cities, "osm": osm, "ocm": ocm, "overture": newest, "far": lambda: cities(FAR)}[w]() if "=" not in w else overture(w.split("=")[1])
