#!/usr/bin/env python3
"""Reads the sources of Japan's lists again → raw/jp-*. The monthly job on GitHub runs it; then build_jp.py and guard.py.

  python3 read_jp.py [osm] [ocm] [cities] [police] [overture]          nothing named: all of them

Terms: see build_jp.py and read_overture.py. What can't be read keeps the copy in raw/ (an old list of a city's car parks is still right about nearly all of them) and is
named in the last line; only OpenStreetMap has to answer. The police's files are 47, about 320 MB in all, once a month: one after the other, nothing of them is kept but
the few hundred lines about places where parking is allowed."""
import csv, gzip, io, json, os, re, subprocess, sys, tempfile, time, zipfile
import concurrent.futures as cf, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = HERE + "/raw/"; OLD = []
def get(u, data=None, wait=100, tries=3):
    for n in range(tries):
        with tempfile.NamedTemporaryFile() as f:
            r = subprocess.run(["/usr/bin/curl", "-sfL", "--compressed", "-m", str(wait), "-A", "fuel-map-builder/1.0", "-o", f.name, u] + (["--data-urlencode", "data=" + data] if data else []))
            b = open(f.name, "rb").read()
        if b and not r.returncode: return b
        time.sleep(5 + 15 * n)
    raise OSError(f"no answer ({r.returncode}): {u[:100]}")
def save(f, d):
    with open(RAW + f, "wb") as o: o.write(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0))   # the same content gives the same file
    print(f, f"{os.path.getsize(RAW + f) / 1e6:.2f} MB", flush=True)
def osm():
    A = '[out:json][timeout:95];area["ISO3166-1"="JP"][admin_level=2]->.j;'; U = "https://overpass-api.de/api/interpreter"
    Q = {"fuel": ("(nwr[amenity=fuel](area.j);nwr[amenity=charging_station](area.j););out center tags qt;", 15000), "places": ("(node[place=city](area.j);node[place=town](area.j);relation[boundary=administrative][admin_level=7](area.j);relation[boundary=administrative][admin_level=8](area.j););out center tags qt;", 2000),
         "park": ("(nwr[amenity=parking][fee=yes](area.j);nwr[amenity=parking][fee=no][name](area.j);nwr[amenity=parking][operator](area.j);nwr[amenity=parking][brand](area.j);nwr[amenity=motorcycle_parking](area.j););out center tags qt;", 20000)}
    for k, (q, least) in Q.items():
        for n in range(4):   # a busy server answers with half a list and a remark
            try: d = json.loads(get(U, A + q, 130))
            except (OSError, ValueError) as e: print(k, e); d = {"elements": []}
            if len(d["elements"]) >= least and "remark" not in d: break
            time.sleep(30 + 30 * n)
        else: sys.exit(f"OpenStreetMap: no whole list of {k}")
        save(f"jp-{k}-osm.json.gz", {"elements": d["elements"]})
    c = get(U, '[out:csv(::type,::id,"ISO3166-2";false;"|")][timeout:160];area["ISO3166-2"~"^JP-"][admin_level=4]->.p;foreach.p->.a(.a out;nwr[amenity=fuel](area.a);out;);', 180).decode("utf-8")
    if c.count("area|") != 47 or c.count("\n") < 15000: sys.exit("OpenStreetMap: not every prefecture")
    open(RAW + "jp-pref.csv", "w", encoding="utf-8").write(c)
def ocm():
    l = json.loads(get("https://api.github.com/repos/openchargemap/ocm-export/git/trees/HEAD:data/JP")); out = []
    if l.get("truncated"): raise OSError("Open Charge Map: too long a list")
    with cf.ThreadPoolExecutor(12) as e:
        for x in e.map(lambda f: json.loads(get("https://raw.githubusercontent.com/openchargemap/ocm-export/HEAD/data/JP/" + f["path"])), l["tree"]):
            if x.get("DataProviderID") == 1: a = x["AddressInfo"]; out.append({**{k: x.get(k) for k in ("ID", "Connections", "NumberOfPoints", "StatusTypeID")}, "AddressInfo": {k: a.get(k) for k in ("Title", "Latitude", "Longitude", "Town")}})
    save("jp-ocm.json.gz", sorted(out, key=lambda x: x["ID"]))
def sheet(b):   # the first sheet of an .xlsx
    z = zipfile.ZipFile(io.BytesIO(b)); ns = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"; ss = []; rows = []
    if "xl/sharedStrings.xml" in z.namelist(): ss = ["".join(t.text or "" for t in si.iter(ns + "t")) for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(ns + "si")]
    for r in ET.fromstring(z.read(sorted(x for x in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml", x))[0])).iter(ns + "row"):
        d = {}
        for c in r.iter(ns + "c"):
            k = 0
            for ch in re.match(r"[A-Z]+", c.get("r") or "A")[0]: k = k * 26 + ord(ch) - 64
            v = c.find(ns + "v"); t = c.get("t"); d[k - 1] = (ss[int(v.text)] if t == "s" and v is not None else "".join(x.text or "" for x in c.iter(ns + "t")) if t == "inlineStr" else v.text if v is not None else "") or ""
        rows.append([d.get(i, "") for i in range(max(d) + 1)] if d else [])
    return rows
def table(b):
    if b[:2] == b"PK": return sheet(b)
    for e in ("utf-8-sig", "cp932", "utf-16"):
        try: return list(csv.reader(io.StringIO(b.decode(e))))
        except (UnicodeError, csv.Error): pass
    return []
def cities():
    src = json.load(open(RAW + "jp-city-sources.json", encoding="utf-8")); L = json.load(gzip.open(RAW + "jp-city.json.gz", "rt", encoding="utf-8"))
    def one(i):
        best = None
        for kind, u, _ in src[i][5]:
            if kind not in ("CSV", "XLSX"): continue
            try: r = [q for q in table(get(u, wait=40, tries=2)) if any(str(v).strip() for v in q)]
            except (OSError, zipfile.BadZipFile, ET.ParseError, IndexError, KeyError): continue
            h = next((k for k, q in enumerate(r[:12]) if any("名" in str(v) or "緯度" in str(v) for v in q) and sum(1 for v in q if str(v).strip()) >= 3), None)
            if h is None: continue
            rows = [dict(zip([str(v).strip().replace("\n", "") for v in r[h]], [str(v).strip() for v in q])) for q in r[h + 1:]]
            if rows and (best is None or len(rows) > len(best)): best = rows
        return best and [{k: v for k, v in r.items() if not re.search("連絡先|電話|メール|郵便番号|FormURL", k)} for r in best]   # nobody's phone number is needed
    with cf.ThreadPoolExecutor(4) as e: N = list(e.map(one, range(len(src))))
    new = 0
    for i, n in enumerate(N):   # only a list that looks like the old one
        if L[i] and n and .6 <= len(n) / len(L[i]) <= 2 and len(n[0].keys() & L[i][0].keys()) >= .7 * len(L[i][0]): new += L[i] != n; L[i] = n
        elif L[i]: OLD.append(src[i][2])
    print("cities read", sum(bool(n) for n in N), "of", sum(bool(l) for l in L), "changed", new); save("jp-city.json.gz", L)
def police():
    csv.field_size_limit(10 ** 9); d = json.loads(get("https://www.jartic.or.jp/d/opendata/opendata.json"))[0]; m = re.fullmatch(r"(20\d\d)年(\d{1,2})月", d["targetMonth"]); T = d["targetList"]; out = {}
    if not m or d["type"] != "typeD" or len(T) != 47: raise OSError("the police's list isn't as expected")
    for x in T:
        if not re.fullmatch(r"/\d+/typeD_\w+\.zip", x["link"]): raise OSError("the police's list isn't as expected")
        z = zipfile.ZipFile(io.BytesIO(get("https://www.jartic.or.jp/d/opendata" + x["link"], wait=300))); rows = []
        for i in z.infolist():
            if not i.filename.lower().endswith(".csv"): continue
            r = csv.reader(io.TextIOWrapper(z.open(i), "cp932", errors="replace")); h = next(r); c = h.index("共通規制種別コード")
            for q in r:
                if len(q) > c and q[c] in ("70", "72", "100", "102"): rows.append({h[j]: v for j, v in enumerate(q) if v != "" and j < len(h)})
        out[x["link"].split("typeD_")[1][:-4]] = rows; time.sleep(1)
    n = sum(map(len, out.values())); o = sum(map(len, json.load(gzip.open(RAW + "jp-street-police.json.gz", "rt", encoding="utf-8")).values())); print("street rules", o, "→", n)
    if not .9 <= n / o <= 1.15: raise OSError(f"street rules: {o} before, {n} now")
    save("jp-street-police.json.gz", out); json.dump({"roads": f"{m[1]}-{int(m[2]):02}"}, open(RAW + "jp-roads.json", "w"))
def overture():   # the newest release; read_overture.py needs pyarrow and openpyxl
    from pyarrow import fs
    S = fs.S3FileSystem(anonymous=True, region="us-west-2"); R = sorted(os.path.basename(f.path) for f in S.get_file_info(fs.FileSelector("overturemaps-us-west-2/release/")) if re.fullmatch(r"20\d\d-\d\d-\d\d\.\d+", os.path.basename(f.path)))[-1]
    old = json.load(gzip.open(RAW + "jp-overture.json.gz", "rt", encoding="utf-8"))
    if old["release"] == R: print("Overture: still", R); return
    r = subprocess.run([sys.executable, HERE + "/read_overture.py", R]); new = json.load(gzip.open(RAW + "jp-overture.json.gz", "rt", encoding="utf-8")) if not r.returncode else {"rows": []}
    if not .85 <= len(new["rows"]) / len(old["rows"]) <= 1.25: save("jp-overture.json.gz", old); raise OSError(f"Overture {R}: {len(old['rows'])} before, {len(new['rows'])} now")
def holidays():
    b = get("https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv")
    if len(re.findall(rb"^20\d\d/", b, re.M)) < 300: raise OSError("holidays: too short")
    open(RAW + "jp-holidays.csv", "wb").write(b)
if __name__ == "__main__":
    for w in sys.argv[1:] or ["osm", "ocm", "cities", "police", "holidays", "overture"]:
        t = time.time()
        try: globals()[w]()
        except (OSError, ValueError, KeyError, StopIteration, zipfile.BadZipFile, ImportError) as e:
            OLD.append(w); print(w, "kept as it was:", type(e).__name__, str(e)[:200], flush=True)
        print(f"  {w}: {time.time() - t:.0f} s", flush=True)
    print("KEPT OLD:", ", ".join(OLD) if OLD else "nothing")
