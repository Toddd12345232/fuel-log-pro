#!/usr/bin/env python3
"""Taiwan's lists for the Nearby and parking maps → Privacy page/data/tw-fuel.json and tw-park.json (people download them in the app).

Run: python3 -I tools/regions/build_tw.py          (raw data: read_tw.py; terms there). Then build_packs.py and upload.

- Petrol stations and chargers: OpenStreetMap (ODbL), Overture Maps, Open Charge Map's own members (CC BY 4.0), and Taipei's car parks that have chargers.
- Car parks: the lists of Taipei, New Taipei, Taoyuan, Taichung, Kaohsiung and Tainan (Open Government Data License 1.0), with prices for cars and for
  motorcycles (tw_fee.py reads them); elsewhere OpenStreetMap.
- Only parking anyone may use: nothing that is only rented by the month, and no residents' or staff's places. "Free" only where the source says so.
- No station has a price of its own here. CPC publishes one price for the whole country each week (read_tw_price.py → tw-prices.json); the app says what it is.
The same form as Japan's lists, so the app reads both the same way. What's different: chargers have a price a kWh (last field), and a visit's price is paid again each day."""
import collections, datetime, gzip, json, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import tw_fee
from build_jp import RAW, OUT, Near, km, where, clean, cut, hours, load, save
MADE = datetime.date.today().isoformat(); C = collections.Counter
HAN = re.compile(r"[\u3400-\u9fff\u3040-\u30ff]")
COUNTY = ["臺北市", "新北市", "基隆市", "桃園市", "新竹市", "新竹縣", "苗栗縣", "臺中市", "彰化縣", "南投縣", "雲林縣", "嘉義市", "嘉義縣", "臺南市", "高雄市", "屏東縣", "宜蘭縣", "花蓮縣", "臺東縣", "澎湖縣", "金門縣", "連江縣"]   # 1 to 22, the app has the same order
def counties():   # which county each place on the map is in
    out = {}; n = 0
    for l in open(RAW + "tw-county.csv", encoding="utf-8"):
        k, i, *r = l.rstrip("\n").split("|")
        if r and r[0]: n = COUNTY.index(r[0]) + 1
        else: out[(k, int(i))] = n
    return out
def fill(rows, at, pr, known):   # a place the query didn't have: what most of the three nearest have
    for r in rows:
        if not r[pr]:
            p = at(r); l = sorted((km(p, q), c) for q, c in known if abs(q[0] - p[0]) < .3 and abs(q[1] - p[1]) < .3)[:3]
            if l: r[pr] = C(c for _, c in l).most_common(1)[0][0]

# ---------- petrol stations ----------
# the chains first: many of them sell CPC's or Formosa's petrol and have that on the sign too. The colours are ours; no logos
BRANDS = [
  ("cpc", "台灣中油", "CPC", "#2F62C9", r"中油|\bcpc\b|中國石油"),
  ("fpcc", "台塑石油", "Formosa", "#2E8B57", r"台[塑朔]|臺塑|formosa"),
  ("npc", "全國加油站", "National", "#D23B45", r"全國"),
  ("taiya", "台亞", "Taiya", "#E8702A", r"[台臺]亞"),
  ("slc", "山隆", "Shan-Loong", "#8A5BB5", r"山隆|shan-?\s?long|sanlong"),
  ("ftc", "福懋", "Formosa Taffeta", "#1E9AA8", r"福懋"),
  ("smile", "速邁樂", "Smile", "#D9A300", r"速邁樂|\bsmile\b|統一精工|^統一(?:加油站)?$"),
  ("tsc", "台糖", "Taisugar", "#7A9A2E", r"[台臺]糖"),
  ("npgc", "北基", "NPGC", "#B03A6B", r"北基"),
  ("costco", "好市多", "Costco", "#546E7A", r"好市多|costco"),
  ("other", "其他", "Other", "#8C8577", r"$^")]
RX = [re.compile(b[4], re.I) for b in BRANDS]; OTHER = len(BRANDS) - 1; ORDER = [*range(2, OTHER), 0, 1]
def brand(*names): return next((i for i in ORDER for n in names if n and RX[i].search(n)), OTHER)
NOT = re.compile(r"加氣站|加氫|漁船|漁港|漁會|營區|軍用|部隊|機場內|桶裝|瓦斯|液化|物流|客運|公車|貨運|工廠|自用|洗車|換電|lpg|hydrogen|wash|motor\s?shop|機車行|輪胎|便利|超商|保養|修車|餐|咖啡", re.I)
def station(n):   # only what says more than the brand
    s = re.sub(r"股份有限公司|有限公司|,?\s*corporation,? taiwan|co\.?,? ltd\.?|taiwan|petroleum|oil corp\w*|台灣中油|臺灣中油|中國石油|中油|台塑石油|台塑化?|全國加油站|台亞石油|[台臺]亞|山隆通運|山隆|福懋興業|福懋|統一精工|統一速邁樂|速邁樂|smile|[台臺]糖|北基國際|北基|加油站|直營|加盟|\(.*?\)|（.*?）|cpc|formosa|gas station|petrol station", "", clean(n), flags=re.I).strip(" -－_·・,，、"); return s if len(s) > 1 or HAN.search(s) else ""
def fuel():
    pr = counties(); st = []; seen = Near(); left = C()
    for e in load("tw-fuel-osm.json.gz")["elements"]:
        t = e.get("tags", {}); at = where(e)
        if not at: continue
        n = clean(t.get("name:zh") or t.get("name")); names = [n, clean(t.get("brand")), clean(t.get("operator")), clean(t.get("name:en")), clean(t.get("brand:en"))]
        if t.get("access") in ("private", "no") or t.get("disused") == "yes" or t.get("opening_hours") in ("closed", "off"): left["not open to the public"] += 1; continue
        if NOT.search(" ".join(names[:3])) and not re.search("加油站", n) or re.search("漁船|漁港|營區|加氣站|加氫", " ".join(names[:3])): left["gas, fishing boats, soldiers' or a firm's own"] += 1; continue
        b = brand(*names); two = seen.find(at, 0.035)
        if two and (two[1] == b or OTHER in (b, two[1])): left["twice on the map"] += 1; continue
        en = clean(t.get("name:en")); en = "" if HAN.search(en) else station(en); h = hours(t.get("opening_hours")); s = t.get("self_service")
        seen.add(at, b); st.append([b, round(at[0] * 1e5), round(at[1] * 1e5), pr.get((e["type"], e["id"]), 0), cut(station(n) or (n if b == OTHER else ""), 40), cut(en, 48), 1 if s in ("yes", "only") else 2 if s == "no" else 0, "24" if h == "" else h or ""])
    osm = len(st); add = C(); old = str(datetime.date.today() - datetime.timedelta(days=200))[:7]
    for k, src, n, br, la, lo, conf, up, ad in sorted(load("tw-overture.json.gz")["rows"], key=lambda r: {"AllThePlaces": 0, "Foursquare": 1}.get(r[1], 2)):
        if k not in ("gas_station", "fueling_station") or NOT.search(n): continue
        # measured 2 Jan 2027 with the official lists of Kaohsiung and Tainan: of Meta's stations that weren't on the map and have a name of their own, 30 of 33 were on them
        if not (src == "AllThePlaces" or "加油站" in n and (src == "Foursquare" and up >= old or src.lower() == "meta" and (conf >= .7 or conf >= .5 and station(n)))): left["Overture: not sure enough"] += 1; continue
        b = brand(n, br)
        if seen.find((la, lo), 0.15): left["Overture: already there"] += 1; continue   # two stations this close are rare: more often the same one, a little off
        seen.add((la, lo), b); add[src] += 1; st.append([b, round(la * 1e5), round(lo * 1e5), 0, cut(station(n) or (clean(n) if b == OTHER else ""), 40), "", 0, ""])
    known = [((s[1] / 1e5, s[2] / 1e5), s[3]) for s in st if s[3]]; fill(st, lambda s: (s[1] / 1e5, s[2] / 1e5), 3, known); st = [s for s in st if s[3]]; st.sort(key=lambda s: (s[1] // 5000, s[2]))
    print("petrol stations", len(st), "map", osm, "Overture", dict(add), C(BRANDS[s[0]][2] for s in st).most_common()); print("  by county", {COUNTY[k - 1]: n for k, n in C(s[3] for s in st).most_common()}); print("  left out", dict(left)); print("  with a name", sum(bool(s[4]) for s in st), "hours", sum(bool(s[7]) for s in st))
    for s in st:
        while s[-1] in ("", 0): s.pop()
    return {"v": 1, "id": "tw-fuel", "made": MADE, "hol": " ".join(holidays()), "br": [list(b[:4]) for b in BRANDS], "st": st, "ev": chargers()}

def chargers():   # not the places where scooters swap batteries: nobody charges there
    SWAP = re.compile(r"gogoro|換電|交換站|睿能|ionex|光陽|e-?moving|swap|電池", re.I); P = {"socket:chademo": 28, "socket:type1": 1, "socket:type1_combo": 32, "socket:type2": 22, "socket:type2_combo": 31, "socket:tesla_supercharger": 30, "socket:nacs": 30, "socket:tesla_destination": 30}
    ev = []; near = Near(); left = C(); num = lambda v: int(m[0]) if (m := re.match(r"\d+", str(v or ""))) and 0 < int(m[0]) < 80 else 0
    for x in load("tw-city.json.gz")["taipei"]["park"]:   # Taipei's car parks say how many chargers they have and what a kWh costs
        k = num(x["ChargingStation"]); at = taipei_at(x)
        if not k or not at: continue
        kwh = {float(r["ParkingRates"]) for l in x["FareInfo"].values() for r in l if r["RateType"] == "9" and r["CUnit"] == "kWh" and r["ParkingType"] in ("C", "CM") and 2 <= float(r["ParkingRates"]) <= 30}
        near.add(at, 1); c = min(kwh) if len(kwh) == 1 else 0; ev.append([round(at[0] * 1e5), round(at[1] * 1e5), cut(clean(x["name"]), 40), "", "", k, 0, [], 1 if c else 0, "", int(c) if c == int(c) else c])
    city = len(ev)
    for e in load("tw-ev-osm.json.gz")["elements"]:
        t = e.get("tags", {}); at = where(e); n = clean(t.get("name:zh") or t.get("name")); o = clean(t.get("operator") or t.get("network") or t.get("brand"))
        if not at: continue
        if SWAP.search(" ".join((n, o, clean(t.get("brand")), clean(t.get("network"))))) or t.get("motorcar") == "no" or t.get("bicycle") in ("yes", "designated"): left["scooters' batteries"] += 1; continue
        if t.get("access") in ("private", "no", "permit", "residents", "employees"): left["not for the public"] += 1; continue
        if near.find(at, 0.06): left["already there"] += 1; continue
        kw = max([float(m) for k, v in t.items() if re.match(r"socket:\w+:output|charging_station:output|maxpower", k) for m in re.findall(r"(\d+(?:\.\d+)?)\s*kw", str(v), re.I)] or [0]); h = hours(t.get("opening_hours")); en = clean(t.get("name:en"))
        near.add(at, 1); ev.append([round(at[0] * 1e5), round(at[1] * 1e5), cut(n or o, 40), "" if HAN.search(en) else cut(en, 48), cut(o, 30) if o != n else "", num(t.get("capacity")), kw if kw <= 400 else 0, sorted({v for k, v in P.items() if t.get(k) not in (None, "no", "0")}), {"yes": 1, "no": 2}.get(t.get("fee"), 0), "24" if h == "" else h or ""])
    for x in load("tw-ocm.json.gz"):
        a = x["AddressInfo"]; at = (round(a["Latitude"], 5), round(a["Longitude"], 5)); nm = clean(a["Title"])
        if near.find(at, 0.1) or x.get("StatusTypeID") in (100, 150, 200) or not (21.7 < at[0] < 26.5) or SWAP.search(nm) or x.get("UsageTypeID") in (2, 3): left["Open Charge Map: there, closed or private"] += 1; continue
        c = x.get("Connections") or []; kw = max([y.get("PowerKW") or 0 for y in c] or [0]); T = {2: 28, 1: 1, 32: 32, 33: 31, 25: 22, 1036: 22, 27: 30, 30: 30, 8: 30}
        near.add(at, 1); ev.append([round(at[0] * 1e5), round(at[1] * 1e5), cut(nm, 40), "" if HAN.search(nm) else cut(nm, 48), "", min(60, x.get("NumberOfPoints") or sum(y.get("Quantity") or 0 for y in c) or 0), round(kw, 1) if kw <= 400 else 0, sorted({T[y["ConnectionTypeID"]] for y in c if y.get("ConnectionTypeID") in T}), 0, ""])
    for e in ev:
        if len(e) == 10: e.append(0)
        if e[6] == int(e[6]): e[6] = int(e[6])
        while e[-1] in ("", 0, []): e.pop()
    print("chargers", len(ev), "Taipei's car parks", city, "left out", dict(left)); return sorted(ev, key=lambda e: (e[0] // 5000, e[1]))

# ---------- parking ----------
def tm2(x, y):   # Taiwan's own grid (TWD97, TM2, 121°E) → latitude and longitude
    a, f, k0, e0 = 6378137.0, 1 / 298.257222101, .9999, 250000.0; e2 = f * (2 - f); M = y / k0; mu = M / (a * (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256)); q = (1 - math.sqrt(1 - e2)) / (1 + math.sqrt(1 - e2))
    p = mu + (3 * q / 2 - 27 * q ** 3 / 32) * math.sin(2 * mu) + (21 * q * q / 16 - 55 * q ** 4 / 32) * math.sin(4 * mu) + 151 * q ** 3 / 96 * math.sin(6 * mu); ep = e2 / (1 - e2); c, t = ep * math.cos(p) ** 2, math.tan(p) ** 2
    n = a / math.sqrt(1 - e2 * math.sin(p) ** 2); r = a * (1 - e2) / (1 - e2 * math.sin(p) ** 2) ** 1.5; d = (x - e0) / (n * k0)
    la = p - n * math.tan(p) / r * (d * d / 2 - (5 + 3 * t + 10 * c - 4 * c * c - 9 * ep) * d ** 4 / 24 + (61 + 90 * t + 298 * c + 45 * t * t) * d ** 6 / 720)
    lo = (d - (1 + 2 * t + c) * d ** 3 / 6 + (5 - 2 * c + 28 * t) * d ** 5 / 120) / math.cos(p); return round(math.degrees(la), 5), round(121 + math.degrees(lo), 5)
def num(v, top=20000):
    try: n = int(float(str(v).strip())); return n if 0 < n < top else 0
    except ValueError: return 0
def point(a, b):
    try: p = (round(float(a), 5), round(float(b), 5))
    except (TypeError, ValueError): return None
    return p if 21.7 < p[0] < 26.5 and 118 < p[1] < 122.3 else None
def moto_only(n): return "機車" in n and not re.search(r"汽|小型車|小客車|大型車|大客車|轎車", n)
def taipei_at(x):   # the middle of the car park; the entrance when that is all there is
    try: g = tm2(float(x["tw97x"]), float(x["tw97y"]))
    except (TypeError, ValueError): g = None
    e = (x.get("EntranceCoord") or {}).get("EntrancecoordInfo") or []; d = point(e[0].get("Xcod"), e[0].get("Ycod")) if e else None; g = point(*g) if g else None
    return d if d and (not g or km(d, g) < .4) else g   # the entrance is where you drive to, unless it's obviously a mistake
OPEN24 = re.compile(r"24\s*(?:H|小時|hr)|^0?0?[:：]?0*\s*[~\-至]\s*24|00:00:00-23:59|全天|全日", re.I)
def span(s):   # "08:00-20:00", "8~22時", "0800-2000" → (480, 1200); None when it says more than that
    m = re.fullmatch(r"(?:每日|每天)?\s*(\d{1,2})[:：時]?(\d\d)?(?:[:：]00)?\s*(?:時|點|分)?\s*[~\-～至到]\s*(\d{1,2})[:：時]?(\d\d)?(?:[:：](?:00|59))?\s*(?:時|點|分)?(?:收費)?", clean(s).replace("　", ""))
    if not m: return None
    a, b = int(m[1]) * 60 + int(m[2] or 0), int(m[3]) * 60 + int(m[4] or 0); b = 1440 if b == 1439 else b; return (a, b) if 0 <= a < 1440 and 0 < b <= 1440 and a != b else None
PRIVATE = re.compile(r"社區|住戶|員工|職員|宿舍|教職|專用停車|限.{0,6}(?:使用|車輛)|來賓|訪客|月租停車|(?<!不)對外未開放|不對外|公務車|自行車|腳踏車|大客車停車場|遊覽車|拖吊|保管場|貨車停車場|砂石", re.I)
SHED = re.compile(r"車棚|停車棚|學生|校內|系館|[^\s捷運體]系(?:機車|停車|地下)|師生|員生")   # a school's or a firm's own, when only the map has it
TIGHT = re.compile(r"地下|立體|機械|塔|B\d|附設停車空間", re.I)
def park():
    D = load("tw-city.json.gz"); cp = []; has = Near(); left = C(); n_ = C(); pr = counties()
    def rates(text, car, moto, charged=None):   # → {"C": [fee, rate, words], "M": [...]}
        r = tw_fee.read(text); out = {}; words = clean(text)
        if r.get("month") and "C" not in r and "M" not in r: return None   # only by the month: not for everyone
        if not r.get("said") and not car and moto and "C" in r: r["M"] = r.pop("C")   # a place for motorcycles only
        for w in "CM":
            x = r.get(w); h = None
            if isinstance(x, dict) and charged: x = {**x, "b": [[d, *charged, p, n] if (a, b) == (0, 1440) else [d, a, b, p, n] for d, a, b, p, n in x["b"]]} if "b" in x else x
            out[w] = ["n", 0, ""] if x == "free" else ["y", x, ""] if isinstance(x, dict) else ["y", 0, words] if x == "?" else ["", 0, ""]
        return out
    def put(city, at, n, text, car, moto, flat, op, who, op_h, charged=None, en="", ht=0):
        n = clean(n)
        if not at: left[city + ": no position"] += 1; return
        if PRIVATE.search(n): left[city + ": not for everyone"] += 1; return
        if re.search(r"大型車|大客車|大車|拖車|聯結車", n) and not re.search(r"小型車|小車|小客車|汽車|轎車|機車", n + str(text or "")): left[city + ": for lorries and coaches"] += 1; return
        r = rates(text, car, moto, charged)
        if r is None: left[city + ": only rented by the month"] += 1; return
        only = moto_only(n) and not (car and moto)   # its name says it's for motorcycles: never shown for a car. A price that doesn't say for what is theirs then
        if only: moto, car = moto or car or 0, 0; r["M"] = r["M"] if r["M"][0] or re.search(r"小型車|汽車|小客車", text or "") else r["C"]
        cars = not only and (car or not moto or r["C"][0]); base = lambda ty, q, cap: cp.append([ty, round(at[0] * 1e5), round(at[1] * 1e5), cut(n, 40), en, op, q[0], q[1], cut(q[2], 160), cap, op_h, 0 if ty == "M" else ht, who])
        if cars: base("PL" if flat else "P", r["C"], car); n_[city] += 1
        if only or moto or r["M"][0]: base("M", r["M"], moto); n_[city + " (motorcycles)"] += 1
        has.add(at, n)
    for x in D["taipei"]["park"]:
        h = x["serviceTime"]; s = span(h); put("臺北市", taipei_at(x), x["name"], x["payex"], num(x["totalcar"]), num(x["totalmotor"]), not TIGHT.search(x["name"] + x["summary"] + x["address"]), "", 0 if "民營" in x["type2"] else 1, "" if OPEN24.search(h) else f"wfsh:{s[0]}-{s[1]}" if s else "?")
    for x in D["ntpc"]:
        h = x["SERVICETIME"]; s = span(h)
        try: at = point(*tm2(float(x["TW97X"]), float(x["TW97Y"])))
        except ValueError: at = None
        put("新北市", at, x["NAME"], x["PAYEX"], num(x["TOTALCAR"]), num(x["TOTALMOTOR"]), "平面" in x["SUMMARY"] and not TIGHT.search(x["NAME"] + x["SUMMARY"]), "", 1 if x["TYPE"] == "1" else 0, "" if OPEN24.search(h) else f"wfsh:{s[0]}-{s[1]}" if s else "?")
    for x in D["taoyuan"]: put("桃園市", point(x["wgsX"], x["wgsY"]), x["parkName"], x["payGuide"], num(x["totalSpace"]), 0, not TIGHT.search((x["parkName"] or "") + (x["address"] or "")), "", 1 if "公有" in (x["introduction"] or "") else 0, "?")
    P = {p["停車場編號"]: p for p in D["taichung_at"]}   # Taichung: the positions are in a list of their own, by the city's number; the district has to be the same
    def tc(x): p = P.get(x["編號"]); return point(p["緯度（Y座標）"], p["經度（X座標）"]) if p and x["行政區"] in p["位址"] else None
    for pub, l in ((1, D["taichung1"]), (0, D["taichung2"])):
        for x in l:
            n = clean(x.get("停車場名稱") or x.get("名稱")); at = tc(x); h = x["收費時段"] or ""; free = re.fullmatch(r"(?:未收費|交通局免費|免費)", clean(x["收費資訊"])); text = "免費停車" if free and False else ("免費" if free else x["收費資訊"])
            put("臺中市", at, re.sub(r"P$", "停車場", re.sub(r"^[^-]+區-(?:民營|交通局|公所|[^-]{1,6})-", "", n)), text, num(x["車格數"]), 0, not TIGHT.search(n), "", pub, "" if OPEN24.search(h) else "?", None if OPEN24.search(h) or free else span(h))
    was = None
    for x in D["kaohsiung"]:
        if x["場名"].strip() in ("-", "") and was: x = {**{k: (was[k] if v.strip() in ("-", "") and k not in ("大車", "小車", "機車") else v) for k, v in x.items()}}
        else: was = x
        put("高雄市", point(x["緯度"], x["經度"]), re.sub(r"(?<!停車場)$", "停車場", clean(x["場名"])), x["收費標準"], num(x["小車"]), num(x["機車"]), "平面" in x["型式"], "", 1, "?")
    for x in D["tainan"]:
        a = re.split("[，,、]", x["經緯度"] or ""); h = clean(x["收費時間"]); all_day = OPEN24.search(h)
        put("臺南市", point(*a[:2]) if len(a) > 1 else None, x["停車場名稱"], x["收費費率"], num(x["一般小型車數量"]), num(x["一般機車數量"]), not TIGHT.search(x["停車場名稱"] + x["停車場地址"]), "", 1, "" if all_day else "?", None if all_day else span(re.sub("，.*", "", h)))
    for x in D["tainan2"]: put("臺南市", point(x["座標_緯度"], x["座標_經度"]), x["停車場名稱"], "小型車免費。機車免費" if num(x["機車_一般[統計]"]) else "免費", num(x["小型車_一般[統計]"]), num(x["機車_一般[統計]"]), True, "", 1, "?") if "免費" in x["停車場名稱"] else None
    # lists that give no position (Kaohsiung's private car parks, some of Taichung's): used when the map or Overture has one place of that name in the city
    name = lambda v: re.sub(r"停車場|停車|[\s()（）\-－]|高雄|[台臺]中|Times|站$|P$", "", clean(v), flags=re.I); spot = collections.defaultdict(list); O = load("tw-overture.json.gz")["rows"]
    for la, lo, n in [(r[4], r[5], r[2]) for r in O if r[0] == "parking" and r[3] != "嘟嘟房"] + [(*where(e), e["tags"].get("name")) for e in load("tw-park-osm.json.gz")["elements"] if where(e)]: spot[name(n)].append((la, lo))
    def find(n, box):
        l = [q for q in spot.get(name(n), []) if box[0] < q[0] < box[1]] if len(name(n)) > 2 else []; return l[0] if l and all(km(l[0], q) < .15 for q in l) and not has.find(l[0], .05) else None
    for x in D["kaohsiung2"]:
        if x[4] and x[0].isdigit() and (at := find(x[4], (22.4, 23.3))): h = clean(x[11]); w = span(h); put("高雄市", at, x[4], x[10], num(x[8]), num(x[9]), "平面" == x[3].strip(), "", 0, "" if h == "24" or OPEN24.search(h) else f"wfsh:{w[0]}-{w[1]}" if w else "?")
    for x in D["taichung1"] + D["taichung2"]:
        n = clean(x.get("停車場名稱") or x.get("名稱")); short = re.sub(r"P$", "停車場", re.sub(r"^[^-]+區-(?:民營|交通局|公所|[^-]{1,6})-", "", n))
        if not tc(x) and (at := find(short, (24.0, 24.5))): put("臺中市", at, short, x["收費資訊"], num(x["車格數"]), 0, not TIGHT.search(n), "", 0, "" if OPEN24.search(x["收費時段"] or "") else "?")
    own = len(cp)
    # Dodohome's own list of its car parks (AllThePlaces, CC0): open to anyone, by the hour
    for r in O:
        if r[3] != "嘟嘟房": continue
        n, _, ad = r[8].partition(","); moto = "機車" in r[8] and "汽機車" not in r[8]
        if has.find((r[4], r[5]), .06): left["Dodohome: in a city's list"] += 1; continue
        cp.append(["M" if moto else "P" if TIGHT.search(ad) else "PL", round(r[4] * 1e5), round(r[5] * 1e5), cut("嘟嘟房 " + clean(n), 40), "", "", "y", 0, "", 0, "?", 0, 0]); has.add((r[4], r[5]), "嘟嘟房"); n_["Dodohome"] += 1
    # everywhere else, and what the cities' lists don't have: the map
    seenM = Near(); GOOD = re.compile(r"公園|公有|公共|市立|鄉立|鎮立|公所|觀光|遊客|登山|步道|海水浴|沙灘|海灘|漁港|瀑布|風景|展望|溫泉|老街|夜市|車站|火車站|高鐵|捷運|轉運|國小|國中|運動|體育|森林|古道|燈塔|農場|免費停車|第.停車場|收費停車")
    for e in load("tw-park-osm.json.gz")["elements"]:
        t = e.get("tags", {}); at = where(e); n = clean(t.get("name:zh") or t.get("name")); ac = t.get("access", ""); moto = t.get("amenity") == "motorcycle_parking" or moto_only(n)
        if not at or not point(*at): continue
        if ac in ("private", "no", "permit", "customers", "employees", "residents", "delivery", "unknown") or PRIVATE.search(n) or re.search(r"醫院|診所|餐廳|飯店|民宿|旅館|賣場|全聯|家樂福|超市|便利商店|7-?11|全家|教會|工廠|公司|大學|學院|高中|幼兒園|消防|派出所|銀行|好市多|大潤發|愛買|特力屋|ikea|麥當勞|加油站|汽車旅館|motel|hotel", n, re.I): left["map: a shop's, a school's or private"] += 1; continue
        raw = clean(t.get("charge")); fee = {"yes": "y", "no": "n"}.get(t.get("fee"), "y" if raw else ""); ok = ac in ("yes", "permissive", "public", "destination")
        if not ok and SHED.search(n): left["map: a school's or firm's own"] += 1; continue
        if not moto and fee != "y" and not ok and not (n and GOOD.search(n)): left["map: nobody says it's public"] += 1; continue
        two = has.find(at, .06)
        if two and (two[0] < .035 or not n or len(set(n) & set(two[1])) >= min(4, len(set(n)))): left["map: in a city's list"] += 1; continue
        k = "M" if moto else "C"; two = seenM.find(at, .03)
        if two and two[1] == k: left["map: twice"] += 1; continue
        seenM.add(at, k); r = {}; words = ""
        if raw:
            s = re.sub(r"(?i)nt\$|ntd|twd|\bnt\b", "", raw); s = re.sub(r"(?i)\s*(?:per|/)\s*(?:1\s*)?(?:hours?|hr|h)\b", "元/小時", s); s = re.sub(r"(?i)\s*(?:per|/)\s*(30|60)\s*(?:minutes?|mins?|m)\b", r"元/\1分鐘", s); s = re.sub(r"(?i)\s*/\s*(?:day|visit|time)\b", "元/次", s); q = tw_fee.read(s); r = q.get("M" if moto and "M" in q else "C"); words = "" if isinstance(r, dict) or not re.search(r"\d", raw) or "http" in raw else raw
        lv = t.get("parking", ""); ht = re.match(r"(\d(?:\.\d+)?)\s*m?$", t.get("maxheight", "")); ht = float(ht[1]) if ht and 1.4 <= float(ht[1]) <= 6 else 0; h = hours(t.get("opening_hours")); en = clean(t.get("name:en")); en = "" if HAN.search(en) else cut(en, 48)
        nm = "" if re.fullmatch(r"(?:收費|免費|公有|平面|地下|機車|汽車)*(?:停車場|停車格|parking(?: lot)?|P)", n, re.I) else cut(n, 40); op = cut(clean(t.get("operator")), 30); tight = lv in ("multi-storey", "underground") or 0 < ht < 2.3
        row = lambda ty, f, rt, w, cap: cp.append([ty, round(at[0] * 1e5), round(at[1] * 1e5), nm, en, op, f, rt or 0, cut(w, 160), cap, "?" if h is None else h, 0 if ty == "M" else ht, 1 if re.search("公有|公所|市政府|縣政府|交通局", n + op) else 0, pr.get((e["type"], e["id"]), 0)])
        row("M" if moto else "P" if tight else "PL", fee, r if isinstance(r, dict) else 0, words, num(t.get("capacity"))); cm = num(t.get("capacity:motorcycle"))
        if not moto and (cm or t.get("motorcycle") in ("yes", "designated")): row("M", "", 0, "", cm)
    ops = [o for o, _ in C(c[5] for c in cp if c[5]).most_common()]; ix = {o: i + 1 for i, o in enumerate(ops)}
    for c in cp: c[5] = ix.get(c[5], 0); del c[13:]
    cp.sort(key=lambda c: (c[1] // 5000, c[2])); f = lambda w: C("free" if c[6] == "n" else "price" if c[7] else "words" if c[8] else "paid, no price" if c[6] else "not said" for c in cp if (c[0] == "M") == w)
    print("car parks", len(cp), "from the cities", own, dict(n_)); print("  cars", dict(f(False))); print("  motorcycles", dict(f(True))); print("  left out", dict(left))
    for c in cp:
        while c[-1] in ("", 0): c.pop()
    return {"v": 1, "id": "tw-park", "made": MADE, "roads": D["read"][:7], "hol": " ".join(holidays()), "ops": ops, "cp": cp, "st": [], "area": places(pr), "cities": ["臺北市", "新北市", "桃園市", "臺中市", "臺南市", "高雄市"]}

def holidays(): return sorted(load("tw-holidays.json.gz"))
def places(pr):   # counties, districts and towns, for the search box: [name, English, lat, lng, size, county]
    seen = {}
    for e in load("tw-places-osm.json.gz")["elements"]:
        t = e.get("tags", {}); at = where(e); n = clean(t.get("name")); rel = e["type"] == "relation"
        if not at or not n or not rel and t.get("place") not in ("city", "town", "suburb"): continue
        top = n in COUNTY; c = COUNTY.index(n) + 1 if top else pr.get((e["type"], e["id"]), 0)
        if not rel and not top or not re.search("[區市鄉鎮縣]$", n): continue
        en = clean(t.get("name:en")); en = "" if HAN.search(en) else re.sub(r"\s*(City|District|Township|County)$", "", en); k = (n, c)
        if k not in seen or top and not rel: seen[k] = [n, en, round(at[0], 4), round(at[1], 4), 0 if top else 1, 0 if top else c]
    l = sorted(seen.values(), key=lambda x: x[4]); print("places to search for", len(l), "without a county", [x[0] for x in l if x[4] and not x[5]][:8]); return l

if __name__ == "__main__":
    want = sys.argv[1:] or ["fuel", "park"]
    if "fuel" in want: save(fuel())
    if "park" in want: save(park())
