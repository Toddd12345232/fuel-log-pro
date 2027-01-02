#!/usr/bin/env python3
"""Japan's lists for the Nearby and parking maps → Privacy page/data/jp-fuel.json and jp-park.json (people download them in the app).

Run: python3 -I tools/regions/build_jp.py          (raw data: raw/, read by read_jp.py)

What may be used, and what has to be said (terms read 31 Dec 2026):
- OpenStreetMap (ODbL): petrol stations, chargers, car parks, motorcycle parking, cities. Credit "© OpenStreetMap contributors"; these two files are
  a database made from it, so they stay public under the same licence.
- Open Charge Map: only the places its own members added (data provider 1, CC BY 4.0).
- Police street rules, from JARTIC (typeD, commercial use allowed, name the source and say it was changed): where parking is allowed, and meters.
- Cities' own car park lists (CC BY 4.0, or Japan's public data licence), from the BODIK and Tokyo catalogues.
- Overture Maps places (read_overture.py, twice a year): AllThePlaces (CC0), Foursquare (Apache 2.0, keep its copyright line), Meta and Microsoft (CDLA Permissive
  2.0, keep its text with the data). more_jp.py adds them: no doubles, no closed ones, no private ones. Credits: Privacy page/data/SOURCES.txt.
- Roadside stations: the land ministry's list (Public Data License 1.0, name it), positions from OpenStreetMap.
- Not used: price websites, the parking chains' websites, the land ministry's petrol station list (not for commercial use).

The two rules that matter most: nothing says "free" unless the source says so, and no station gets a price (nobody publishes them openly):
the app shows the official average of the month in the prefecture's capital and says that it is one.
"""
import json, gzip, re, collections, os, sys, math, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import more_jp

HERE = os.path.dirname(os.path.abspath(__file__)); RAW = HERE + "/raw/"; OUT = (os.environ.get("MAPS_OUT") or os.path.normpath(HERE + "/../../Privacy page/data")) + "/"   # the jobs on GitHub say where
MADE = datetime.date.today().isoformat(); C = collections.Counter
load = lambda f: json.load(gzip.open(RAW + f, "rt", encoding="utf-8")) if f.endswith(".gz") else json.load(open(RAW + f, encoding="utf-8"))
def where(e):
    c = e.get("center", e); return (round(c["lat"], 5), round(c["lon"], 5)) if "lat" in c else None
def km(a, b): r = math.pi / 180; return math.hypot((a[1] - b[1]) * r * math.cos(a[0] * r), (a[0] - b[0]) * r) * 6371
def clean(s): return re.sub(r"\s+", " ", str(s or "").replace("\u3000", " ")).strip()
class Near:   # what's within a few hundred metres, quickly
    def __init__(s): s.g = collections.defaultdict(list)
    km = staticmethod(km)
    def add(s, p, x): s.g[(int(p[0] * 200), int(p[1] * 200))].append((p, x))
    def find(s, p, d):
        a, b = int(p[0] * 200), int(p[1] * 200); l = [(km(p, q), x) for i in (-1, 0, 1) for j in (-1, 0, 1) for q, x in s.g[(a + i, b + j)]]
        return min((x for x in l if x[0] <= d), key=lambda x: x[0], default=None)

# ---------- petrol stations ----------
# one company, many spellings. Esso, Mobil, General and JOMO became ENEOS; Shell and Idemitsu became apollostation. The colours are ours; no logos
BRANDS = [
  ("eneos", "ENEOS", "ENEOS", "#E8702A", r"eneos|エネオス|\besso\b|エッソ|mobile?\b|モービル|ゼネラル|general|jomo|ジョモ|enejet|エネジェット|dr\.?\s?drive"),
  ("apollo", "出光・apollostation", "apollostation (Idemitsu)", "#D23B45", r"apollo|アポロ|出光|idemitsu|シェル|shell"),
  ("cosmo", "コスモ石油", "Cosmo", "#2F62C9", r"cosmo|コスモ"),
  ("ja", "JA-SS", "JA-SS", "#2E8B57", r"\bja\b|ｊａ|ja-?ss|jass|^ja|農協|農業協同組合|a.?コープ"),
  ("hokuren", "ホクレン", "Hokuren", "#7A9A2E", r"ホクレン|hokuren"),
  ("kygnus", "キグナス", "Kygnus", "#1E9AA8", r"キグナス|kygnus"),
  ("solato", "太陽石油 SOLATO", "Solato", "#D9A300", r"solato|sorato|太陽石油|ソラト"),
  ("enex", "カーエネクス", "Car Enex", "#8A5BB5", r"carenex|car\s?enex|エネクス|enex"),
  ("marubeni", "丸紅エネルギー", "Marubeni Energy", "#A0522D", r"丸紅|marubeni"),
  ("mc", "三菱商事エネルギー", "Mitsubishi Corp. Energy", "#B03A6B", r"三菱商事|三菱|mitsubishi|mc.?energy"),
  ("usami", "宇佐美", "Usami", "#5C6BC0", r"宇佐美|usami"),
  ("costco", "コストコ", "Costco", "#546E7A", r"コストコ|costco"),
  ("other", "その他", "Other", "#8C8577", r"$^")]
RX = [(i, re.compile(b[4], re.I)) for i, b in enumerate(BRANDS)]; OTHER = len(BRANDS) - 1
def brand(t):
    for k in ("brand", "brand:ja", "brand:en", "name", "name:ja", "name:en", "operator", "official_name"):
        v = clean(t.get(k))
        for i, r in RX:
            if v and r.search(v): return i
    return OTHER
JAP = re.compile(r"[\u3040-\u30ff\u4e00-\u9fff]")
WORDS = re.compile(r"eneos|エネオス|esso|エッソ|mobil|モービル|ゼネラル|general|jomo|apollo\s?station|アポロステーション|出光興産|出光|idemitsu|昭和シェル|シェル|showa|shell|コスモ|cosmo|kygnus|キグナス|solato|ja-ss|jass|ja\s?ss|carenex|カーエネクス|石油|oil|ガソリンスタンド|gas\s?station|service\s?station|サービスステーション|セルフ|self|[\s\-・()（）]|ss$|s\.s\.?$|給油所|station|株式会社|\(株\)|（株）", re.I)
def extra(name):   # only a name that says more than the brand does
    n = clean(name); return n if n and WORDS.sub("", n) else ""
def cut(s, n):   # too long for a line: whole words, and a sign that there was more
    return s if len(s) <= n else (s[:n - 1].rsplit(" ", 1)[0] if " " in s[n // 2:n - 1] else s[:n - 1]).rstrip(" (（,、/-") + "…"
def firm(o):   # who runs a car park: some people wrote a description there
    o = o.split(";")[0].strip(); return "" if re.search(r"^it.s |\bparking (area|lot|#)|reservation|temporar|^motorcycle|^P$|無料|有料|estacionamento", o, re.I) else cut(o, 30)
def hours(s):   # opening_hours → the app's code: w Monday to Thursday, f Friday, s Saturday, h Sunday and holidays. "" always open, None not understood
    s = clean(s)
    if not s: return None
    if s in ("24/7", "00:00-24:00", "Mo-Su 00:00-24:00", "Mo-Su,PH 00:00-24:00", "24時間", "24時間営業"): return ""
    D = ["Mo", "Tu", "We", "Th", "Fr", "Sa", "Su"]; day = {k: [] for k in "wfsh"}
    for part in [p.strip() for p in s.split(";") if p.strip()]:
        m = re.fullmatch(r"((?:(?:Mo|Tu|We|Th|Fr|Sa|Su|PH)(?:-(?:Mo|Tu|We|Th|Fr|Sa|Su))?,?\s?)*)\s*(off|closed|\d{1,2}:\d\d\s?-\s?\d{1,2}:\d\d)", part)
        if not m: return None
        ds = set()
        for x in [y for y in re.split(r"[,\s]+", m[1]) if y]:
            if x == "PH": continue
            a, _, b = x.partition("-"); i, j = D.index(a), D.index(b or a); ds |= set(range(i, j + 1)) if i <= j else set(range(i, 7)) | set(range(0, j + 1))
        if not m[1].strip(): ds = set(range(7))
        if not ds: continue   # only about holidays
        wk = ds & {0, 1, 2, 3}
        if wk and len(wk) < 4: return None   # not the same from Monday to Thursday: more than the code can say
        v = None
        if m[2] not in ("off", "closed"):
            a, b = [int(h) * 60 + int(q) for h, q in (z.strip().split(":") for z in m[2].split("-"))]
            if b > 1440: b -= 1440
            if not (0 <= a < 1440 and 0 <= b <= 1440): return None
            v = f"{a}-{b}" if b != a else "0-1440"
        for k, i in (("w", 0), ("f", 4), ("s", 5), ("h", 6)):
            if i in ds: day[k] = [v] if v else []
    by = collections.OrderedDict()
    for k in "wfsh":
        for v in day[k]: by[v] = by.get(v, "") + k
    if not by: return None
    out = ";".join(f"{ks}:{v}" for v, ks in by.items()); return "" if out == "wfsh:0-1440" else out

def fuel():
    E = load("jp-fuel-osm.json.gz")["elements"]; pref = {}; p = 0
    for l in open(RAW + "jp-pref.csv", encoding="utf-8"):
        k, i, c = l.strip().split("|")
        if k == "area": p = int(c[3:]) if c else p
        else: pref[(k, int(i))] = p
    st = []; ev = []; seen = Near(); left = C(); names = {}
    for e in E:
        t = e.get("tags", {}); at = where(e)
        if not at: continue
        if t.get("access") in ("private", "no") or t.get("disused") == "yes" or t.get("opening_hours") in ("closed", "off"): left["not open to the public"] += 1; continue
        if t.get("amenity") == "charging_station": ev.append((at, t)); continue
        n = clean(t.get("name:ja") or t.get("name")); allnames = " ".join(clean(t.get(k)) for k in ("name", "brand", "operator"))
        if re.search(r"水素|hydrogen|オートガス|GYXIS|アストモス|LPガス|プロパン|エコスタンド|天然ガス|駐屯地|基地|AAFES|運送|輸送センター|漁協|漁業協同組合|マリーナ", allnames, re.I): left["hydrogen, gas, boats or one company's own"] += 1; continue
        b = brand(t); two = seen.find(at, 0.03)
        if two and (BRANDS[two[1]][0] == BRANDS[b][0] or OTHER in (b, two[1])): left["twice on the map"] += 1; continue
        seen.add(at, b); en = clean(t.get("name:en")); ja = extra(n) or clean(t.get("branch:ja") or t.get("branch")); en = "" if JAP.search(en) else extra(en)
        if b == OTHER and not ja: ja = n if n not in ("ガソリンスタンド", "Gas Station", "セルフ") else ""
        h = hours(t.get("opening_hours")); s = t.get("self_service"); flag = 1 if s in ("yes", "only") else 2 if s == "no" else 0
        st.append([b, round(at[0] * 1e5), round(at[1] * 1e5), pref.get((e["type"], e["id"]), 0), cut(ja, 40), cut(en, 48) if en != ja else "", flag, "24" if h == "" else h or ""])
    more_jp.fuel(st, load("jp-overture.json.gz")["rows"], sys.modules[__name__])   # the companies' own lists, and others
    # a station the prefecture query didn't have: the nearest one's
    g = Near(); [g.add((s[1] / 1e5, s[2] / 1e5), s[3]) for s in st if s[3]]; no = 0
    known = [tuple(s) for s in st if s[3]]
    for s in st:
        if not s[3]:   # the nearest three decide; far from any other (an island, a mountain road) look further
            p = (s[1] / 1e5, s[2] / 1e5); f = more_jp.close(g, p, .45)[:3] or sorted((km(p, (x[1] / 1e5, x[2] / 1e5)), x[3]) for x in known if abs(x[1] - s[1]) < 30000 and abs(x[2] - s[2]) < 30000)[:3]; s[3] = C(x for d, x in f).most_common(1)[0][0] if f else 0; no += 1
    left["no prefecture"] = sum(not s[3] for s in st); st = [s for s in st if s[3]]; st.sort(key=lambda s: (s[1] // 5000, s[2]))
    for s in st:   # shorter: no empty ends
        while s[-1] in ("", 0): s.pop()
    # chargers
    P = {"socket:chademo": 28, "socket:type1": 1, "socket:type1_combo": 1, "socket:type2": 22, "socket:type2_combo": 31, "socket:tesla_supercharger": 30, "socket:nacs": 30, "socket:tesla_destination": 30}
    evs = []; near = Near()
    for at, t in ev:
        n = clean(t.get("name:ja") or t.get("name")); o = clean(t.get("operator") or t.get("network") or t.get("brand")); pl = sorted({v for k, v in P.items() if t.get(k) not in (None, "no", "0")})
        kw = max([float(m) for k, v in t.items() if re.match(r"socket:\w+:output|charging_station:output|maxpower", k) for m in re.findall(r"(\d+(?:\.\d+)?)\s*kw", str(v), re.I)] or [0]); cap = re.match(r"\d+", t.get("capacity", "")); en = clean(t.get("name:en"))
        near.add(at, 1); evs.append([round(at[0] * 1e5), round(at[1] * 1e5), cut(n or o, 40), "" if JAP.search(en) else cut(en, 48), firm(o) if o != n else "", int(cap[0]) if cap and 0 < int(cap[0]) < 60 else 0, kw if kw <= 400 else 0, pl, {"yes": 1, "no": 2}.get(t.get("fee"), 0), "24" if hours(t.get("opening_hours")) == "" else hours(t.get("opening_hours")) or ""])
    osm = len(evs)
    for x in load("jp-ocm.json.gz"):
        a = x["AddressInfo"]; at = (round(a["Latitude"], 5), round(a["Longitude"], 5))
        if near.find(at, 0.12) or x.get("StatusTypeID") in (100, 150, 200) or not (20 < at[0] < 46): continue
        c = x.get("Connections") or []; kw = max([y.get("PowerKW") or 0 for y in c] or [0]); T = {2: 28, 1: 1, 32: 1, 33: 31, 25: 22, 1036: 22, 27: 30, 30: 30, 8: 30}
        near.add(at, 1); nm = re.sub(r",? Japa?n?$", "", clean(a["Title"])); evs.append([round(at[0] * 1e5), round(at[1] * 1e5), cut(nm, 40), "" if JAP.search(nm) else cut(nm, 48), "", min(60, x.get("NumberOfPoints") or sum(y.get("Quantity") or 0 for y in c) or 0), kw if kw <= 400 else 0, sorted({T[y["ConnectionTypeID"]] for y in c if y.get("ConnectionTypeID") in T}), 0, ""])
    left["prefecture taken from the nearest station"] = no
    print("petrol stations", len(st), C(BRANDS[s[0]][2] for s in st).most_common()); print("  left out", dict(left)); print("  with a name", sum(len(s) > 4 and bool(s[4]) for s in st), "hours", sum(len(s) > 7 for s in st), "self", sum(len(s) > 6 and s[6] == 1 for s in st)); print("chargers", len(evs), "from OpenStreetMap", osm)
    return {"v": 1, "id": "jp-fuel", "made": MADE, "hol": " ".join(holidays()), "br": [list(b[:4]) for b in BRANDS], "st": st, "ev": evs}

# ---------- what parking costs, in the many ways it is written ----------
# → {"b": [[days, from, to, price, minutes], ...], "m": [[most, hours or 0 for "a day", days, from, to], ...], "f": price for one visit} or None when any of it isn't understood
Z = str.maketrans("０１２３４５６７８９：～〜，．／（）￥－−", "0123456789:~~,./()¥--")
def money(text, moto=False):
    s = clean(text).translate(Z).replace("\\", "¥"); low = s.lower()
    if not s or re.search(r"month|月極|定期|https?:|参照|から\d+円～|～\d+円|\d円~|[~〜]\s?¥?\d+円|最初|以降|無料|free|first|初|繁盛|motor|bus|car\b|車|バイク|二輪|原付|バス|身体|不明|unknown|weekend|休日料金", low): return None
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s); s = re.sub(r"通常料金|基本料金|通常|オールタイム|全日|終日", " ", s); s = re.sub(r"JPN", "JPY", s); s = re.sub(r"(?i)(min|分)\.\s", r"\1; ", s); s = re.sub(r"(?<=hours),|(?<=hour),", ";", s)
    s = re.sub(r"(\d+)円\s*/\s*(\d+分)", r"\1円/\2", s); s = re.sub(r"@\s+\(", "@(", s); s = re.sub(r"(?i)(min(?:ute)?s?)\.?\s*\((\d[\d:\s-]*)\)", r"\1@(\2)", s); s = re.sub(r"(?i)\bper\b", "/", s)
    days = lambda d: {"": "wfsh", "Mo-Su": "wfsh", "Mo-Fr": "wf", "Mo-Sa": "wfs", "Sa": "s", "Sa,Su": "sh", "Sa-Su": "sh", "Su": "h", "Su,PH": "h", "Sa,Su,PH": "sh", "Sa-Su,PH": "sh", "Mo-Su,PH": "wfsh", "平日": "wf", "土日祝": "sh", "土日祝日": "sh"}.get(re.sub(r"\s", "", d or ""))
    DAY = r"((?:Mo|Tu|We|Th|Fr|Sa|Su|PH)(?:[-,]\s?(?:Mo|Tu|We|Th|Fr|Sa|Su|PH))*|平日|土日祝日?)?\s*"; T = r"(\d{1,2}):?(\d\d)?(?:時)?"; SPAN = r"(?:" + T + r"\s*(?:-|~|から)\s*(?:翌)?" + T + r")?\s*"
    YEN = r"(?:¥\s?(\d+)|(\d+)\s*(?:jpy|yen|円|¥))"; PER = r"(?:\s*/\s*|\s*per\s*|\s*)(\d+)?\s*(min(?:ute)?s?|m\b|分|h(?:ou)?rs?|h\b|時間?|days?|日|泊)"
    out = {"b": [], "m": []}
    def span(a, b, c, d):
        if a is None: return 0, 1440
        x, y = int(a) * 60 + int(b or 0), int(c) * 60 + int(d or 0); return x % 1440, 1440 if y in (1440, 1439) else y % 1440
    def unit(n, u):
        n = int(n or 1); u = u.lower(); return n if re.match(r"m|分", u) else n * 60 if re.match(r"h|時", u) else n * 1440
    parts = [p.strip(" .、。") for p in re.split(r"[;；\n]|(?<=\d分),|(?<=min),|(?<=円),|、|。|\.\(|\((?=max|最大)|(?<=\))\s", s, flags=re.I) if p.strip(" .、。)")]
    band = None   # in Japanese the most for a part of the day follows its price: "7:00~18:00 20分100円、最大900円"
    for p in parts:
        p = p.strip("() ")
        at = re.search(r"@\s*\(?([^()]*)\)?$", p); spans = at[1].split(",") if at else [None]; q = p[:at.start()] if at else p
        for sp in spans:
            r = (sp + " " + q) if sp else q
            m = re.fullmatch(DAY + SPAN + r"(?:max(?:imum)?|最大(?:料金)?|24時間最大)\s*[:：]?\s*" + DAY + SPAN + YEN + r"(?:" + PER + r")?", r, re.I) or None
            if m:
                g = m.groups(); d = days(g[0] or g[5]); a = span(*(g[1:5] if g[1] else g[6:10])); 
                if d is None: return None
                n = unit(g[12], g[13]) if g[13] else 0
                if n and n % 60: return None
                if not n and band and a == (0, 1440): a = band
                out["m"].append([int(g[10] or g[11]), n // 60, d, *a]); continue
            m = re.fullmatch(DAY + SPAN + YEN + PER, r, re.I)
            if m: g = m.groups(); pr, n = int(g[5] or g[6]), unit(g[7], g[8])
            else:
                m = re.fullmatch(DAY + SPAN + r"(\d+)\s*(min(?:ute)?s?|分|h(?:ou)?rs?|時間)\s*(?:/|ごと(?:に)?|毎(?:に)?)?\s*" + YEN, r, re.I)
                if m: g = m.groups(); pr, n = int(g[7] or g[8]), unit(g[5], g[6])
                else:
                    m = re.fullmatch(r"(?:一律\s*)?" + YEN + r"(?:\s*/?\s*(?:1?回|day|日))?", r, re.I)
                    if m and len(parts) == 1: out["f"] = int(m[1] or m[2]); continue
                    return None
            d = days(g[0])
            if d is None: return None
            if n >= 720 and g[1] is None: out["m"].append([pr, n // 60, d, 0, 1440])
            else: out["b"].append([d, *span(*g[1:5]), pr, n]); band = span(*g[1:5]) if g[1] is not None and not at else None
    if any(not (10 <= b[3] <= 3000 and 5 <= b[4] <= 720) for b in out["b"]) or any(not (50 <= m[0] <= 20000) for m in out["m"]) or not (out["b"] or out["m"] or out.get("f")): return None
    part = [m for m in out["m"] if not m[1] and (m[3], m[4]) != (0, 1440)]
    if part and len({(m[3], m[4]) for m in part}) < len({(b[1], b[2]) for b in out["b"]}): return None   # two parts of the day but one "most": of which?
    if out.get("f") and not (300 <= out["f"] <= 5000): return None
    if not out["m"]: del out["m"]
    if not out["b"]: del out["b"]
    return out

# ---------- parking ----------
PUBLIC = re.compile(r"市営|区営|町営|村営|県営|都営|府営|道営|公営|公共|公社|公団|[市区町村県都府]$|市役所|国土交通|自治体|財団法人")
SHOP = re.compile(r"セブン.?イレブン|ファミリーマート|ローソン|ミニストップ|デイリーヤマザキ|セイコーマート|イオン|マクドナルド|ガスト|すき家|吉野家|コメダ|パチンコ|病院|クリニック|医院|歯科|薬局|銀行|スーパー|店$|店舗|専用|契約|社員|職員|お客様|来客|月極|団地|マンション|ハイツ|住宅|寮|個人|不動産(?!リアル)|エステート|ハウジング|大学|学校|幼稚園|保育|教会|関係者", re.I)
def number(v): m = re.match(r"\d+", str(v or "")); return int(m[0]) if m and 0 < int(m[0]) < 20000 else 0
def height(v):
    m = re.match(r"(\d(?:\.\d+)?)\s*m?$", str(v or "").strip()); return float(m[1]) if m and 1.4 <= float(m[1]) <= 6 else 0
def park():
    E = load("jp-park-osm.json.gz")["elements"]; cp = []; ops = C(); left = C(); has = Near(); has2 = Near(); st = C()
    def add(at, n, en, op, ty, fee, rate, text, cap, op_h, ht, who):
        cp.append([ty, round(at[0] * 1e5), round(at[1] * 1e5), cut(n, 40), cut(en, 48), firm(op), fee, rate or 0, cut(text, 160), cap, op_h if op_h is not None else "?", ht, who]); (has2 if ty == "M" else has).add(at, 2 if op in own else n or op)
    own = set()   # the cities whose own lists are read
    # the cities' own lists come first
    src = load("jp-city-sources.json"); cities = []
    for i, rows in enumerate(load("jp-city.json.gz")):
        if not rows or i in (5, 25, 32, 39, 57, 58, 60, 61): continue   # bicycles, tenants' spaces (25), plans, the same list twice
        def col(r, *ks): return next((clean(v) for k in ks for q, v in r.items() if k in q and clean(v) and not (k == "料金" and re.search("種別|備考|定期", q))), "")
        k0 = len(cp); own.add(src[i][2])
        for r in rows:
            n = re.sub(r"[ァ-ヶー]{6,}$", "", col(r, "駐車場_名称", "駐車場名", "名称")); la, lo = col(r, "緯度"), col(r, "経度")
            try: at = (float(la), float(lo))
            except ValueError: left["city list: no position"] += 1; continue
            if at[0] > 100: at = at[::-1]   # Uji has them the wrong way round
            if not (24 < at[0] < 46 and 122 < at[1] < 146) or not n: left["city list: no position"] += 1; continue
            fee = "; ".join(x for x in (col(r, "利用料金 一時", "料金1", "駐車料金", "料金"), col(r, "料金備考")) if x and x != "-"); kind = col(r, "料金種別"); veh = col(r, "車種", "可能車種"); note = col(r, "備考", "説明", "概要"); bike = number(col(r, "駐車台数_バイク", "一般原動機付自転車・特定小型原動機付自転車・自動二輪")); cars = number(col(r, "駐車台数_普通車", "収容台数", "台数"))
            lot = "自転車" in n or "駐輪" in n or i in (40, 41, 53, 59)
            if lot and not (bike or re.search("自動二輪|単車|バイク", fee + veh + col(r, "一時利用料_自動二輪"))): left["city list: bicycles only"] += 1; continue
            if re.search(r"利用者以外|関係者|月極|定期のみ|契約", note + n) or re.search("無料", fee + kind) and re.search("利用者", note): left["city list: not for everyone"] += 1; continue
            two = lot or re.search("二輪", n); t2 = col(r, "一時利用料_自動二輪") if lot else ""
            if two and t2: fee = t2
            a, b = col(r, "開始時"), col(r, "終了時"); h = None
            if a and b and re.match(r"\d", a): b = "24:00" if b in ("23:59", "0:00", "00:00") else b; h = hours(f"{a[:5].zfill(5)}-{b[:5].zfill(5)}")
            elif re.search("24時間", col(r, "利用時間", "営業時間")): h = ""
            free = kind == "無料" or fee == "無料"; rate = money(fee)
            add((round(at[0], 5), round(at[1], 5)), n, col(r, "名称_英字", "名称（英字）"), src[i][2], "M" if two else "P" if height(col(r, "高さ")) else "PL", "n" if free else "y" if fee or kind == "有料" else "", rate, "" if rate or free else fee, bike if two else cars, h, 0, 1)
            if bike and not two: add((round(at[0], 5), round(at[1], 5)), n, col(r, "名称_英字", "名称（英字）"), src[i][2], "M", "n" if free else "", None, "", bike, h, 0, 1)
        if len(cp) > k0: cities.append(src[i][2])
    for e in E:
        t = e.get("tags", {}); at = where(e); ac = t.get("access", "")
        if not at: continue
        if ac in ("private", "no", "permit", "customers", "employees", "residents", "unknown") or ";" in ac: left["not for the public"] += 1; continue
        n = clean(t.get("name:ja") or t.get("name")); op = clean(t.get("operator") or t.get("brand") or t.get("network")); fee = {"yes": "y", "no": "n"}.get(t.get("fee"), "y" if t.get("charge") else ""); moto = t.get("amenity") == "motorcycle_parking"; words = " ".join([n, op, clean(t.get("description")), clean(t.get("note"))])
        if SHOP.search(words) and not re.search(r"時間貸|コイン|リパーク|タイムズ|times", words, re.I) or re.search(r"month|月", str(t.get("charge", "")), re.I): left["a shop's, a home's or rented by the month"] += 1; continue
        ok = ac in ("yes", "permissive", "public", "destination")
        if not moto and fee != "y" and not ok and not (n and re.search(r"公園|公共|市営|区営|町営|村営|県営|観光|登山|海岸|海水浴|展望|道の駅|渓谷|滝|湖|神社|寺|城|駅|無料駐車場|第.駐車場", n)): left["free or unknown, and nobody says who may use it"] += 1; continue
        two = (has2 if moto else has).find(at, 0.03)   # coin car parks stand side by side: only the same one twice, or one of a city's own list
        if two and (two[0] < 0.008 or two[1] in (2, n or op)): left["twice on the map"] += 1; continue
        rate = money(t.get("charge")); en = clean(t.get("name:en")); lv = t.get("parking", ""); ht = height(t.get("maxheight")); tight = lv in ("multi-storey", "underground", "mechanical_tower") or 0 < ht < 2.3
        who = 1 if PUBLIC.search(op) or PUBLIC.search(n) else 0; text = "" if rate else clean(t.get("charge")); h = hours(t.get("opening_hours"))
        if text and "http" in text or re.fullmatch(r"\D*", text): text = ""
        n = "" if re.fullmatch(r"(有料|月極|コイン|無料)?(駐車場|パーキング|parking|P|駐輪場|バイク駐車場)", n, re.I) else n
        add(at, n or "", "" if JAP.search(en) else en, op if op != n else "", "M" if moto else "P" if tight else "PL", fee, rate, text, number(t.get("capacity")), h if t.get("opening_hours") else None, ht, who)
        cm = number(t.get("capacity:motorcycle"))
        if not moto and (cm or t.get("motorcycle") in ("yes", "designated")): add(at, n or "", "" if JAP.search(en) else en, op if op != n else "", "M", "", None, "", cm, h if t.get("opening_hours") else None, 0, who)
    # rented by the month, members', or to be booked first: never, however it's tagged ("only for small cars" or motorcycles is fine)
    no = re.compile(r"月極|月決|契約|予約|特P|アースカー|akippa|社員|従業員|職員専用|居住者|入居者|来客|来賓|(?<!軽)(?<!軽自動車)(?<!軽四)(?<!二輪)(?<!二輪車)(?<!バイク)(?<!オートバイ)専用", re.I); n = len(cp); cp[:] = [c for c in cp if not no.search(c[3] + " " + c[5])]; left["monthly, members' or booked first"] = n - len(cp)
    V = load("jp-overture.json.gz")["rows"]; me = sys.modules[__name__]; more_jp.park(cp, V, me); more_jp.michi(cp, load("jp-michi.json.gz"), V, json.load(open(OUT + "jp-fuel.json", encoding="utf-8"))["st"], me)
    # operators once, as a list
    names = [o for o, _ in C(c[5] for c in cp if c[5]).most_common()]; ix = {o: i + 1 for i, o in enumerate(names)}
    for c in cp: c[5] = ix.get(c[5], 0)
    cp.sort(key=lambda c: (c[1] // 5000, c[2])); st.update("fee " + (c[6] or "?") for c in cp)
    print("car parks", len(cp), C(c[0] for c in cp), dict(st)); print("  with a price that's understood", sum(bool(c[7]) for c in cp), "in its own words", sum(bool(c[8]) for c in cp), "spaces", sum(c[9] > 0 for c in cp), "hours", sum(c[10] != "?" for c in cp), "name", sum(bool(c[3]) for c in cp)); print("  left out", dict(left)); print("  cities", len(set(cities)), sorted(set(cities)))
    for c in cp:
        if c[10] == "?" : c[10] = "?"
        while c[-1] in ("", 0): c.pop()
    street = police(); return {"v": 1, "id": "jp-park", "made": MADE, "roads": load("jp-roads.json")["roads"], "hol": " ".join(holidays()), "ops": names, "cp": cp, "st": street, "area": places(), "cities": sorted(set(cities))}

def holidays():
    out = []
    for l in open(RAW + "jp-holidays.csv", encoding="cp932"):
        m = re.match(r"(202[678])/(\d+)/(\d+),", l)
        if m: out.append(m[1] + m[2].zfill(2) + m[3].zfill(2))
    return out

# ---------- street parking, from the police's lists of road rules ----------
def police():
    D = load("jp-street-police.json.gz"); rows = []; left = C(); seen = Near()
    def one(x, meter):
        pts = [tuple(map(float, p.split(" "))) for p in x["規制場所の経度緯度"].split(";") if re.fullmatch(r"[\d.]+ [\d.]+", p)]
        if not pts: left["no position"] += 1; return
        tot = [0]; 
        for a, b in zip(pts, pts[1:]): tot.append(tot[-1] + km(a[::-1], b[::-1]))
        half = tot[-1] / 2; i = next((i for i in range(len(pts) - 1) if tot[i + 1] >= half), 0); a = pts[i]; b = pts[min(i + 1, len(pts) - 1)]; d = (tot[i + 1] - tot[i]) if len(pts) > 1 else 0; f = (half - tot[i]) / d if d else 0
        at = (round(a[1] + (b[1] - a[1]) * f, 5), round(a[0] + (b[0] - a[0]) * f, 5)); m = round(tot[-1] * 1000)
        cond = x.get("規制条件", "") + (x.get("県別規制種別名称") or ""); A, B, G, O = (int(float(x.get("対象車両コード1_" + k) or 0)) for k in "ABCD")   # one file has them as 1E+11
        if re.search("タクシー|貨物|自転車|バス|高齢|標章|特定原付", cond): left["only for taxis, deliveries, bicycles or older drivers"] += 1; return
        cars = A in (1, 10, 100, 1000, 10000) or not (A or B or G or O); bikes = str(O).zfill(15); bikes = O and any(bikes[-i] == "1" for i in (1, 2, 5))
        if not cars and not bikes: left["only for taxis, deliveries, bicycles or older drivers"] += 1; return
        if not (24 < at[0] < 46): left["no position"] += 1; return
        def tm(v): v = str(v).zfill(4); return int(v[:-2]) * 60 + int(v[-2:])
        ex = {v for k, v in x.items() if k.startswith("除外曜日")}; on = {v for k, v in x.items() if k.startswith("規制曜日")}; ds = "wf" if ex & {"1", "2"} else "wfs" if ex & {"3", "5"} else "wfh" if "4" in ex else "wfsh"
        if on & {"1", "2"}: ds = "sh"
        elif on & {"3", "5"}: ds = "h"
        sp = []
        for i in "123":
            a, b = x.get(f"規制時間{i}_開始"), x.get(f"規制時間{i}_終了")
            if a is not None and b is not None: a, b = tm(a), tm(b); sp.append(f"{ds}:{a % 1440}-{b if b <= 1440 else b - 1440}")
        # sure: 0 when some days or hours aren't in the list, only on the sign
        sure = 0 if "99" in ex | on or not sp and x.get("指定時間", "").count("-") else 1; h = ";".join(sp) if sp else ("" if ds == "wfsh" else ds + ":0-1440"); h = "" if h == "wfsh:0-1440" else h
        z = str(x.get("指定時間", "")).translate(Z); lim = re.match(r"(\d{2,3})(?:分.*)?$", z); lim = int(lim[1]) if lim else 0; lim = lim if 10 <= lim <= 240 else 0
        near = seen.find(at, 0.06 if meter else 0.03)
        if near and near[1] == ("M" if bikes and not cars else "P"): left["the same stretch twice"] += 1; return
        seen.add(at, "M" if bikes and not cars else "P"); rows.append([1 if meter else 0, "M" if bikes and not cars else "PL", round(at[0] * 1e5), round(at[1] * 1e5), h, lim, m if m < 3000 else 0, number(x.get("駐車可台数")) or number(x.get("パーキングメーター基数")), sure])
    for x in (x for v in D.values() for x in v if x["共通規制種別コード"] == "72"): one(x, True)
    for x in (x for v in D.values() for x in v if x["共通規制種別コード"] == "70"): one(x, "パーキング設置" in (x.get("県別規制種別名称") or ""))
    rows.sort(key=lambda r: (r[2] // 5000, r[3])); print("street", len(rows), "meters", sum(r[0] for r in rows), C(r[1] for r in rows), "with a limit", sum(r[5] > 0 for r in rows), "no hours", sum(not r[4] for r in rows), "from", len(D), "prefectures; left out", dict(left)); return rows

def places():   # cities, wards and towns, for the search box
    seen = {}; 
    for e in load("jp-places-osm.json.gz")["elements"]:
        t = e.get("tags", {}); at = where(e); n = clean(t.get("name")); lv = t.get("admin_level"); pl = t.get("place")
        if not at or not n: continue
        node = e["type"] == "node"
        if not node and not (n.endswith("区") or n.endswith("市")): continue
        if node and pl not in ("city", "town"): continue
        en = clean(t.get("name:en")); en = "" if JAP.search(en) else re.sub(r"\s*(City|Ward|Town|-shi|-ku|-machi|-cho)$", "", en); k = (n, round(at[0], 1), round(at[1], 1))
        if any((n, round(at[0] + a, 1), round(at[1] + b, 1)) in seen for a in (-.1, 0, .1) for b in (-.1, 0, .1)): continue
        seen[k] = [n, en, round(at[0], 4), round(at[1], 4), 0 if n.endswith("区") else 1 if n.endswith("市") else 2]
    l = sorted(seen.values(), key=lambda x: x[4])
    # its prefecture is the nearest petrol station's: many wards share a name
    g = collections.defaultdict(list); [g[(s[1] // 20000, s[2] // 20000)].append(((s[1] / 1e5, s[2] / 1e5), s[3])) for s in json.load(open(OUT + "jp-fuel.json", encoding="utf-8"))["st"]]
    for x in l:
        a, b = int(x[2] * 5), int(x[3] * 5); near = [(km((x[2], x[3]), q), p) for i in (-1, 0, 1) for j in (-1, 0, 1) for q, p in g[(a + i, b + j)]]; x.append(min(near)[1] if near else 0)
    print("places to search for", len(l), C(x[4] for x in l), "without a prefecture", sum(not x[5] for x in l)); return l

def save(D):
    os.makedirs(OUT, exist_ok=True); b = json.dumps(D, ensure_ascii=False, separators=(",", ":")).encode(); open(OUT + D["id"] + ".json", "wb").write(b); print(f"→ {D['id']}.json {len(b) / 1e6:.2f} MB, {len(gzip.compress(b, 9)) / 1e6:.2f} MB to download\n")

if __name__ == "__main__":
    want = sys.argv[1:] or ["fuel", "park"]
    if "fuel" in want: save(fuel())
    if "park" in want: save(park())
