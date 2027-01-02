#!/usr/bin/env python3
"""More places for Japan's maps, from Overture Maps (places theme) → raw/jp-overture.json.gz, and the roadside stations → raw/jp-michi.json.gz.

Run about twice a year: python3 tools/regions/read_overture.py 2026-12-16.0          (the release's name, https://docs.overturemaps.org/release/; needs pyarrow and openpyxl; 2 minutes)
then build_jp.py, build_packs.py and upload Privacy page/data/.

Terms, read 1 Jan 2027 (https://docs.overturemaps.org/attribution/): free, also in apps that are sold. Each row says where it comes from:
  AllThePlaces (CC0): the companies' own lists of their places. Foursquare (Apache 2.0, keep its notice). Meta and Microsoft (CDLA Permissive 2.0, put its text with the data).
  Roadside stations (道の駅): the land ministry's list (Public Data License 1.0) says which ones exist; OpenStreetMap says where they are.

How good each one is, measured on 1 Jan 2027: how many of its Cosmo and apollostation stations, and Mitsui Repark car parks, the companies' own lists no longer have.
  petrol:   OpenStreetMap 15%, Foursquare 9% (5% when it was updated in the last six months), Meta 34% (17% when its confidence is 0.90 to 0.98), Microsoft 86%
  coin parks: OpenStreetMap 18%, Foursquare 34%, Meta 46%. Coin car parks come and go, so only the companies' own lists are used for those.
Left out on purpose: 特P and akippa (people's own spaces, to be booked first), bicycles, monthly and members' spaces."""
import collections, concurrent.futures as cf, gzip, html, json, os, re, struct, sys, urllib.parse, urllib.request, io
HERE = os.path.dirname(os.path.abspath(__file__)); RAW = HERE + "/raw/"; C = collections.Counter
BIKE = re.compile(r"自転車|駐輪|サイクル|サイカパーク(?!.*(?:バイク|二輪))|bicycle|cycle|原付", re.I)
PRIVATE = re.compile(r"月極|月決|定期|専用|契約|予約|社員|従業員|職員|学生|居住者|入居者|マンション|来客|来賓|関係者|会員|バス駐|大型バス|車庫|特P|akippa|仮設|臨時|跡地|モータープール|ガレージ", re.I)
PUB = re.compile(r"公園|市営|区営|町営|村営|県営|都営|府営|道営|公共|公営|観光|登山|海岸|海浜|海水浴|ビーチ|展望|渓谷|渓|滝|湖|池|沼|ダム|神社|神宮|大社|天満宮|八幡宮|寺|城|駅|空港|港|フェリー|美術館|博物館|記念館|資料館|図書館|動物園|水族館|植物園|遊園|スキー場|ゲレンデ|キャンプ場|競馬場|競輪|競艇|ボートレース|球場|スタジアム|アリーナ|体育館|運動場|グラウンド|文化会館|市民会館|市役所|区役所|町役場|村役場|県庁|高原|岬|山頂|山麓|峠|温泉|広場|緑地|河川敷|庭園|遺跡|史跡|古墳|遊歩道|自然|森|牧場|トンネル")
COIN = re.compile(r"タイムズ|times|リパーク|repark|名鉄協商|NPC|パラカ|パーク(?!ゴルフ|ウェイ)|park|コイン|時間貸|ステーション|ホテル|旅館|店|銀行|病院|医院|クリニック|ビル|マンション|スーパー|p\.?zone", re.I)
src = lambda r: next((s for s in r["src"] if s[0] != "Overture"), ["?", None, ""])

def overture(rel):
    import pyarrow as pa, pyarrow.parquet as pq
    from pyarrow import fs
    pa.set_io_thread_count(64); S = fs.S3FileSystem(anonymous=True, region="us-west-2"); R = f"overturemaps-us-west-2/release/{rel}/theme=places/type=place/"
    jobs = []
    for f in S.get_file_info(fs.FileSelector(R)):
        if not f.size: continue
        m = pq.ParquetFile(S.open_input_file(f.path)).metadata; ix = {m.row_group(0).column(i).path_in_schema: i for i in range(m.num_columns)}; g = []
        for k in range(m.num_row_groups):
            a, b = (m.row_group(k).column(ix["bbox." + x]).statistics for x in ("xmin", "ymin"))
            if a is None or a.max >= 122 and a.min <= 154 and b.max >= 20 and b.min <= 46: g.append(k)
        jobs += [(f.path, g[i:i + 12]) for i in range(0, len(g), 12)]
    print(len(jobs), "blocks to read", flush=True)
    cols = ["geometry", "confidence", "names.primary", "taxonomy", "basic_category", "brand.names.primary", "addresses", "sources"]
    def one(j):
        out = []
        for r in pq.ParquetFile(S.open_input_file(j[0]), pre_buffer=True).read_row_groups(j[1], columns=cols).to_pylist():
            a = (r["addresses"] or [{}])[0] or {}; n = (r["names"] or {}).get("primary") or ""; k = r["basic_category"]
            if a.get("country") != "JP" or not (k in ("gas_station", "fueling_station", "parking") or n.startswith("道の駅")): continue
            x, y = struct.unpack("<dd", r["geometry"][5:21])
            out.append({"x": x, "y": y, "c": r["confidence"], "n": n, "bc": k, "tax": r["taxonomy"], "br": ((r["brand"] or {}).get("names") or {}).get("primary"), "ad": [a.get("freeform"), a.get("locality")], "src": [[s["dataset"], s["record_id"], s["update_time"]] for s in r["sources"] or []]})
        return out
    with cf.ThreadPoolExecutor(4) as ex: return [r for l in ex.map(one, jobs) for r in l]

def keep(R):   # → [kind, source, name, brand, lat, lng, confidence, updated, address]
    out = []; left = C()
    for r in R:
        s = src(r); k = s[0]; n = re.sub(r"\s+", " ", r["n"].replace("\u3000", " ")).strip(); tax = (r["tax"] or {}).get("primary"); up = (s[2] or "")[:7]
        row = [None, k, n, r["br"] if k == "AllThePlaces" else None, round(r["y"], 5), round(r["x"], 5), round(r["c"], 2), up, (r["ad"][0] or "") if k == "AllThePlaces" else ""]
        if r["bc"] in ("gas_station", "fueling_station"):
            if k == "Meta" or k == "meta":
                if not .9 <= r["c"] < .98: left["petrol: Meta isn't sure enough"] += 1; continue
            row[0] = "fuel"
        elif n.startswith("道の駅"): row[0] = "michi"
        elif tax == "bike_parking" or BIKE.search(n): left["bicycles"] += 1; continue
        elif k == "AllThePlaces":
            if PRIVATE.search(n): left["monthly, members' or booked first"] += 1; continue
            row[0] = "moto" if tax == "motorcycle_parking" or re.search("バイク|二輪", n) else "park"
        elif PRIVATE.search(n): left["monthly, members' or booked first"] += 1; continue
        elif k == "Foursquare" and PUB.search(n) and not COIN.search(n): row[0] = "moto" if re.search("バイク|二輪", n) else "public"
        else: left["parking: " + k + ", nobody says it's public, or a coin park that may have gone"] += 1; continue
        out.append(row)
    print("kept", C((r[0], r[1]) for r in out)); print("left out", dict(left)); return sorted(out, key=lambda r: (r[0], r[4], r[5]))

def michi():   # {"names": [[prefecture, name]], "at": [[name, what it is, lat, lng]]}
    import openpyxl
    get = lambda u, d=None: urllib.request.urlopen(urllib.request.Request(u, d, {"User-Agent": "fuel-map-builder/1.0"}), timeout=90).read()
    W = openpyxl.load_workbook(io.BytesIO(get("https://www.mlit.go.jp/road/Michi-no-Eki/file/list.xlsx")), read_only=True).active; names = []
    for r in W.iter_rows(min_row=2, values_only=True):
        if r[0] and r[1]: names.append([str(r[0]).strip(), re.sub(r"\s+", " ", str(r[1]).replace("\u3000", " ")).strip()])
        elif len(names) > 1000: break
    q = '[out:json][timeout:50];area["ISO3166-1"="JP"][admin_level=2]->.j;nwr["name"~"^道の駅"](area.j);out center tags;'
    at = []
    for e in json.loads(get("https://overpass-api.de/api/interpreter", urllib.parse.urlencode({"data": q}).encode()))["elements"]:
        c = e.get("center", e); t = e["tags"]; k = next((a + "=" + t[a] for a in ("amenity", "highway", "tourism", "shop", "building", "public_transport") if a in t), "")
        if re.search("bus_stop|traffic_signals|platform|station|stop_position|toilets|motorway_junction|charging|fuel", k) or re.search("入口|前$|駐車場.*(大型|バス)", t["name"]): continue
        at.append([t["name"], k, round(c["lat"], 5), round(c["lon"], 5), t.get("name:en", ""), t.get("fee", "")])
    return {"names": names, "at": at}

if __name__ == "__main__":
    if len(sys.argv) > 2: R = json.load(gzip.open(sys.argv[2], "rt", encoding="utf-8"))   # already read
    else: R = overture(sys.argv[1])
    save = lambda f, d: (gzip.open(RAW + f, "wt", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":"))), print(f, round(os.path.getsize(RAW + f) / 1e6, 2), "MB"))
    save("jp-overture.json.gz", {"release": sys.argv[1], "rows": keep(R)}); m = michi(); print("roadside stations", len(m["names"]), "on the map", len(m["at"])); save("jp-michi.json.gz", m)
