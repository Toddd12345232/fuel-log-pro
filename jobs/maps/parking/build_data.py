"""Makes Fuel Log App/park-hk.js, the parking page's data.   python3 -I tools/parking/build_data.py <data folder> [<out.js>]

<data folder>, all official open data:
  basic.json, vac.json   Transport Department car parks and live spaces (resource.data.one.gov.hk/td/carpark/basic_info_all.json, vacancy_all.json)
  meters.csv, occ.csv    parking meters and live occupancy (…/td/psiparkingspaces/spaceinfo/parkingspaces.csv, occupancystatus/occupancystatus.csv)
  gdb/RdNet_IRNP.gdb     every on-street space, with or without a meter (static.data.gov.hk/td/road-network-v2/RdNet_IRNP.gdb.zip)
  ig/iGeoCOM_POI.csv     Lands Department, places in Hong Kong; type CPO = car park (open.hkmapservice.gov.hk … productName=iGeoCom, CSV)
  prh-estates.json, hos-courts.json, flatted-factory.json, shopping-centres.json   Housing Authority: its estates and who runs their car parks (www.housingauthority.gov.hk/datagovhk/)
  gpa.json               Government Property Agency, prices of 19 car parks in government buildings (gpa.gov.hk/doc/psi/ds/psi-t-cp_ENG.json)
  wk.json                West Kowloon Cultural District, prices and live spaces (openapi.westkowloon.hk/datagovhk/carpark)
  hol.json               Hong Kong's public holidays (1823.gov.hk/common/ical/en.json)
Only parking that is open to the public (the app's rule since 29 Dec 2026; people add their home or work themselves in the app). The Transport Department's
car parks all sell parking by the hour. The Lands Department's list only says "car park", also for homes, offices and factories, so each of its places
needs proof from another official list, see proof() below.
OpenStreetMap was only used to check that nothing big is missing: its licence would need a credit and sharing the list.
Live spaces are not in the file: the app downloads vacancy_all.json and occupancystatus.csv itself.
(tools/parking/sample/data.json was made with an earlier version of this script.)

Kinds of day: w Monday to Thursday, f Friday, s Saturday, h Sunday and public holidays. Hours are written "wf:1140-420;sh:0-1440": minutes from
midnight; an end before (or at) the beginning is on the next day.
window.PARK_HK = { made, hol: public holidays,
  cp: car parks [name, Chinese, lat, lng, who, vehicles, id, photo?, height, prices, passes, standard price?, address, Chinese address, text, Chinese text, last checked, opening hours]
      who: g government, h public housing, l Link, p private, t private on government land, o not told. vehicles: P M L H C. prices: see table() in rates.py. passes: see passes.py
  mt: meters [street, Chinese, section, Chinese, lat, lng, A cars and vans G goods C coaches, longest stay (min), hours code, unit (min), price a unit, the spaces' numbers "10AB,11A"]
  ns: street spaces without a meter [street, Chinese, lat, lng, M A G C, spaces, hours or "" (any time), the sign's own words when they couldn't be read, 1 = perhaps a meter by now] }
"""
import sys, os, json, csv, re, math, collections as C, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rates import table, shown, clean
from passes import passes
from gdb import tables, rows as gdbrows, hk80
HERE = os.path.dirname(os.path.abspath(__file__))
D = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Fuel Log App", "park-hk.js"); J = lambda n: json.load(open(f"{D}/{n}", encoding="utf-8-sig"))
def km(a, b): r = math.pi/180; return 6371*math.hypot((a[1]-b[1])*r*math.cos(a[0]*r), (a[0]-b[0])*r)
sp = lambda s: re.sub(r"\s+", " ", s or "").strip(" ,")
fix = lambda s: re.sub(r"\b(Mtr|Hk|Ymca|Ho|Ii|Iii|Ifc|Stt|Jc|Kx|Ntk)\b", lambda m: m[0].upper() if m[0] != "Ho" else m[0], sp(s).title().replace("'S", "'s").replace("’S", "’s"))

# ---- the Housing Authority: its car parks (open data)
def bare(n):   # "Phase 2 Carpark of Tin Ching Estate", "Tin Ching Estate" -> tinching
    n = re.sub(r"\((?![iv]+\)|[\d &()]+\)).*?\)", " ", n.lower())
    return re.sub(r"\W", "", re.sub(r"\b(?:phases? [\d&, ]+|blocks? \w+|car ?parks?(?: ?(?:no\.? ?)?(?:[a-d]|\d))?|multi-storey|estate|court|shopping centre|shopping|centre|factory|of|the|cp[a-d]?|phase [iv]+|[iv]+|\d+)\b", " ", n))
try: import standard   # another price list, if there is one
except ImportError: standard = None
STANDARD = bool(standard and standard.ON)
HA = {bare(e["Estate Name"]["en"]) for f in ("prh-estates", "hos-courts", "flatted-factory", "shopping-centres") for e in J(f + ".json") if len((e.get("Carpark Management") or {}).get("en") or "") > 3 and not re.search(r"private corporation|\bLink\b", e["Carpark Management"]["en"], re.I)}   # those whose car park is still the Housing Authority's
if STANDARD: HA = standard.names(D, bare)
ha = lambda n: bare(n) in HA and not re.search(r"Plaza|Mall|Tower|Garden|Villa|Building|Commercial", n)

# who runs it: g government, h public housing, l Link, p private (t = private on land let by the government for a few years), o not told
GOV = r"Government|Sports? (?:Ground|Cent)|Swimming Pool|Playground|Leisure|Lookout|Municipal Services|Town Hall|Recreation Ground|Stadium|Tennis|Velodrome|\bBeach\b|Queen Mary Hospital|\bBCP\b|Bridge Hong Kong Port|Promenade|Peak Galleria Public|\bPark\b(?! Central| Place| Towers?| Signature| Avenue| Hotel| Mall)"
# names that only sound like a public park, stadium or hospital: homes, hotels, offices, theme parks and private hospitals (read by eye, 29 Dec 2026)
NOTGOV = r"Technology Park|Fairview Park|Avon Park|LOHAS Park|Highland Park|Park Belvedere|Go Park|Park Lane|Richwood Park|Wetland Seasons? Park|Corporation Park|Grand Promenade|Disneyland|Ocean Park|Art Park|^Stadium$|Hotel|St\.? Paul|St\.? Teresa|Union Hospital"
def who(i, name, web):
    bare = sp(re.sub(r"\bcar ?parks?\b", " ", name, flags=re.I))
    if "linkhk" in web or "linkreit" in web: return "l"
    if re.match(r"tdcp", i): return "g"
    if ha(name): return "h"
    if i.startswith("tdstt"): return "t"
    if i and re.search(r"\b(?:Estate|Court)\b", name) and not re.search(r"Mall|Plaza|Commercial", name): return "h"   # not on the Housing Authority's list, so no standard price
    if re.search(GOV + r"|Hospital", bare) and not re.search(r"Mall|Plaza|Commercial|Sanatorium|Baptist|Adventist|Gleneagles|Canossa|" + NOTGOV, bare): return "g"
    return "p"

# opening hours, for the few that say they are closed to the public at some hours: (words that must still be in the text, hours)
OPEN = {"Technology Plaza": ("Mon - Sat: 0700 - 2200Sun & PH: 0800 - 2000", "wfs:420-1320;h:480-1200"), "Wan Po Road Pet Garden": ("23:00-07:00:Close", "wf:420-1380;sh:0-1440"),
        "Tung Chung Ying Tung Road Car Park": ("Sat, Sun & Public Holidays only", "sh:0-1440"), "Sai Kung Mei Fuk Street Car Park": ("Sat, Sun & Public Holidays only", "sh:0-1440")}
def tidy(t): return re.sub(r"^(?:高度限制:\s*)+(?:\d(?:\.\d+)?[ ]*米?\s*(?:\n|$))?", "", clean(t)).strip()
basic = {b["park_id"]: b for b in J("basic.json")["car_park"]}; V = J("vac.json")["car_park"]
vac = {v["park_id"]: {t["type"]: t["service_category"][0] for t in v["vehicle_type"]} for v in V}
cp = []; stat = C.Counter(); std = 0; shut = 0
for i, b in basic.items():
    if b.get("opening_status") == "CLOSED": shut += 1; continue
    name = sp(b["name_en"]); web = b.get("website_en") or ""; p = (float(b["latitude"]), float(b["longitude"])); txt = shown(b["remark_en"]); r = table(b["remark_en"]); ps = passes(b["remark_en"])
    v = {t for t in {**vac.get(i, {}), **r, **ps} if t in "PMLHC" and len(t) == 1} or {"P"}; hrs = ""
    if name in OPEN:
        if OPEN[name][0] in txt: hrs = OPEN[name][1]
        else: print("  LOOK: the text about opening hours changed:", name)
    w = who(i, name, web); stat[w] += 1; s = 0
    if STANDARD and w == "h" and ha(name) and not r and "$" not in txt and any(x.get("category") == "HOURLY" for x in vac.get(i, {}).values()): s = standard.region(b["district_en"], p); r = {t: standard.STD[s][t] for t in v if t in standard.STD[s]}; std += 1
    cp.append([name, sp(b["name_tc"]), round(p[0], 5), round(p[1], 5), w, "".join(t for t in "PMLHC" if t in v), i, 1 if b.get("carpark_photo") else 0, float(b.get("height") or 0), r, ps, s, sp(b.get("displayAddress_en")), sp(b.get("displayAddress_tc")), txt[:900], tidy(b.get("remark_tc") or "")[:700], "", hrs])

# ---- the Lands Department's other car parks: where they are, without prices or live numbers
STOP = re.compile(r"\b(car ?parks?|capark|parking|multi-?storey|public|fee-?paying|hourly|the|of|at|in|and|no|phase|building|bldg|centre|center|shopping|commercial|estate|court|plaza|limited|ltd|hong kong|kowloon|hk|wilson|open|air|temporary)\b", re.I)
def key(n): return set(STOP.sub(" ", re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\(.*?\)", " ", n.lower()))).split())
def zkey(n): return re.sub(r"停車場|公眾|多層|時租|（.*?）|\(.*?\)|\s|第|期|號|商場|中心|廣場|大廈|邨|苑|座", "", n)
def same(a, za, b, zb, d):
    if d < .02: return True
    if d > .5: return False
    ka, kb, za, zb = key(a), key(b), zkey(za), zkey(zb)
    z = bool(za and zb and (za == zb or len(za) > 1 and len(zb) > 1 and (za in zb or zb in za))); e = bool(ka and kb and (ka <= kb or kb <= ka) and any(len(w) > 2 for w in ka & kb))
    return (z or e) and d < .25 or z and e
# proof that the public may park there: the entrance is in the road file (RUN_IN_OUT: "only those for public parking sites with 100 or more parking spaces, or
# parking sites provided online vacancy information"); or it has chargers for public use (Environmental Protection Department); or it's a car park on land let by
# the government for a few years (a lot number after the street's name); or it's a shopping centre's, a station's or an open-air car park; or its own name says public,
# hourly or visitors. A name in both lists has to match, near by, and by more than the district's name
AREAS = {"mong", "kok", "tsim", "sha", "tsui", "yau", "ma", "tei", "tong", "kwun", "sham", "shui", "po", "bay", "central", "wan", "chai", "causeway", "happy", "valley", "north", "point", "quarry", "kennedy", "town", "aberdeen", "stanley", "tsuen", "kwai", "chung", "fong", "tsing", "yi", "tin", "tai", "fanling", "sheung", "yuen", "long", "tuen", "mun", "tseung", "kwan", "sai", "kung", "tung", "cheung", "san", "pokfulam", "hung", "hom", "road", "street", "west", "east", "south"}
AREAZ = set("旺角 尖沙咀 油麻地 深水埗 九龍城 九龍灣 觀塘 中環 金鐘 灣仔 銅鑼灣 跑馬地 北角 鰂魚涌 柴灣 堅尼地城 堅城 香港仔 赤柱 荃灣 葵芳 葵涌 青衣 沙田 馬鞍山 大埔 粉嶺 上水 元朗 天水圍 屯門 將軍澳 西貢 東涌 長沙灣 荔枝角 新蒲崗 黃大仙 薄扶林 紅磡 香港 九龍 新界 大興".split())
NOISE = re.compile(STOP.pattern[:-3] + r"|management|managed|by|link|lot|comprising|blocks?|towers?|house|mansion|gardens?|industrial|factory)\b", re.I)
def key2(n): return set(NOISE.sub(" ", re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\(.*?\)", " ", n.lower().replace("'", "")))).split())
def zkey2(n): return re.sub(r"花園|工業|公司|有限|[^\w]", "", zkey(n))
def named(a, za, b, zb):
    ka, kb, x, y = key2(a) - AREAS, key2(b) - AREAS, zkey2(za), zkey2(zb); x, y = ("" if q in AREAZ else q for q in (x, y))
    if za and zkey(za) == zkey(zb) or sp(a).lower() == sp(b).lower(): return True
    return bool(x and y and (x == y or len(x) > 1 and len(y) > 1 and (x in y or y in x))) or bool(ka and kb and (ka <= kb or kb <= ka) and (ka == kb or len("".join(ka & kb)) > 4))
ENTR = [(n or "", z or "", hk80(*r["geom"])) for r in gdbrows(tables(f"{D}/gdb/RdNet_IRNP.gdb")["RUN_IN_OUT"]) for n, z in ((r["BUILDING_ENAME"], r["BUILDING_CNAME"]), (r["REMARKS"], ""))]
EVPUB = [(e[1], e[2], (e[7], e[8])) for e in json.load(open(next(f for f in (D + "/chargers-epd.json", os.path.join(HERE, "..", "nearby", "chargers-epd.json")) if os.path.exists(f)), encoding="utf-8"))["list"]]
LOT = re.compile(r"\((?:STT|ST|KX|MX|TL|NX|SX|YL|TM|SHX|EHX|TP|TW|STTKE|N)\s*(?:No\.?)?\s*\d+[A-Z]?\)", re.I)
NOPROOF = {"Ching Chun Court", "Lai Kok Estate", "Queen Elizabeth Hospital"}   # read by eye: matched a neighbour; the hospital's visitor car park has its own entry
def proof(n, z, p):
    if n in NOPROOF: return ""
    if LOT.search(n) or "(temporary car park)" in n: return "let for a few years"
    if re.search(r"public|hourly|visitor", n, re.I) or re.search("公眾|公衆|時租|訪客", z): return "its name"
    if re.search(r"\bMall\b|Shopping (?:Centre|Arcade|Square)|Station Car ?park|Open Car ?park", n, re.I) or re.search("商場|購物中心|露天停車場", z): return "shops, a station or open-air"
    bare_ = lambda t: re.sub(r"\W", "", t.lower())
    near = lambda a, b, q: km(p, q) <= .2 and named(n, z, a, b) or km(p, q) <= .4 and (bare_(a) == bare_(n) or z != "" and bare_(b) == bare_(z) or len(bare_(n)) > 9 and re.match(re.escape(bare_(n)) + r"(?!\d)", bare_(a)) is not None)
    if any(near(*e) for e in ENTR): return "entrance"
    if any(near(*e) for e in EVPUB): return "public chargers"
    return ""
extra = C.Counter(); shown_ = C.Counter(); left = []
for r in csv.DictReader(open(f"{D}/ig/iGeoCOM_POI.csv", encoding="utf-8-sig")):
    if r["TYPE"] != "CPO": continue
    p = hk80(float(r["EASTING"]), float(r["NORTHING"])); n, z = sp(r["ENGLISHNAME"]), sp(r["CHINESENAME"])
    if any(same(n, z, c[0], c[1], km(p, (c[2], c[3]))) for c in cp if abs(c[2]-p[0]) < .006 and abs(c[3]-p[1]) < .006): extra["already there"] += 1; continue
    tmp = re.search(r"\(?\b(?:STT|ST|KX|MX|TL|NX|SX|YL|TM|SHX|ST)\s*(?:No\.?)?\s*\d+[A-Z]?\)?", n)
    if n.isupper() or sum(ch.isupper() for ch in n) > .7*sum(ch.isalpha() for ch in n): n = fix(n)
    if tmp: n = sp(re.sub(r"\(.*?\)", "", n)) + " (temporary car park)"
    ad = sp(r["E_ADDRESS"]); ad = fix(ad) if ad.isupper() else ad; d = r["REV_DATE"].split("/")
    why = proof(n, z, p); shown_[why or "none: left out"] += 1
    if not why: left.append(n); continue
    w = "t" if tmp else who("", n, r["WEB_SITE"]); w = "o" if w == "p" else w; extra[w] += 1
    cp.append([n, z, round(p[0], 5), round(p[1], 5), w, "P", "", 0, 0, {}, {}, 0, ad, sp(r["C_ADDRESS"]), "", "", f"{d[2]}-{int(d[1]):02}", ""])
print("Lands Department's places by proof", dict(shown_)); print("  left out:", "; ".join(sorted(left)))
# ---- prices from two more official lists. The Government Property Agency runs its car parks, so its prices and hours replace the Transport Department's copy, which was older (26 Dec 2026)
kk = lambda n: re.sub(r"\W|car ?park(?: of)?|public", "", re.sub(r"\(.*?\)|, west kowloon cultural district|^wkcd ", "", n.lower())); byname = {}; fill = []
for c in cp: byname.setdefault(kk(c[0]), c)
# every line of theirs stands alone, so the lines about passes, months and single special days can't be mixed up with the price by the hour. A small van pays what a car pays
def gpa(t): t = re.sub(r"Van-type Light Goods Vehicles?", "van", t); return table("\n".join(l for l in t.split("\n") if not re.search(r"(?:Day|Night|Monthly) Parking|Special days|per quarter|kwh", l, re.I))), passes(t)
NIGHT, FULL = re.compile(r"Mondays to Fridays \(except public holidays\)\s*Night-time\s*\(19:00 – 07:00"), re.compile(r"Saturdays, Sundays and public holidays\s*24 Hours")
for g in json.loads(open(f"{D}/gpa.json", encoding="utf-8-sig").read(), strict=False):
    c = byname.get(kk(g["Car Park Name"])); t = g["Park Fee Information"]; o = g["Opening Hours"]
    if g["Car Park Name"].startswith("Heung Yuen Wai"):   # two places in the Transport Department's list, by vehicle; both must be booked ahead
        for c in cp:
            if c[0].startswith("Heung Yuen Wai BCP"): c[9], c[10] = ({v: x for v, x in q.items() if v in c[5]} for q in gpa(t)) if "P" in c[5] else ({"L": gpa(t)[0]["P"]}, {}); c[14], c[15] = "\n".join(sp(l) for l in t.split("\n") if sp(l) and "onthly" not in l), ""; fill.append(c[0])
        continue
    if not c: print("  not found:", g["Car Park Name"]); continue
    c[9], c[10] = gpa(t); c[14] = "\n".join(sp(l) for l in t.split("\n") if sp(l) and "onthly" not in l); c[15] = ""; fill.append(c[0])
    c[5] = "".join(v for v in "PMLHC" if v in c[5] or v in c[9] or v in c[10])
    if NIGHT.search(o): c[17] = "wf:1140-420;" + ("sh:420-420" if FULL.search(o) else "s:840-420;h:420-420" if re.search(r"Saturdays \(except public holidays\)\s*14:00 – 07:00", o) else sys.exit("hours not read: " + c[0]))
    elif not o.startswith("24 Hours") and "24-hour" not in o: print("  hours not read:", c[0], o)
for w in J("wk.json")["carParks"]:
    n = sp(w["name"]["en"]); c = next((c for c in cp if c[6] and c[6] == w["td_eParking_id"]), None) or byname.get(kk(n)) or next((c for c in cp if c[1] == w["name"]["tc"]), None); a, b = (float(re.sub(r"[^\d.]", "", w[k])) for k in ("hourly_park_weekdays_except_public_holidays", "hourly_park_Sat_Sun_and_public_holidays"))
    if not c: stat["West Kowloon not placed"] += 1; continue   # its own list gives the same position for all five
    if not c[9]: c[9] = {"P": [["wf", [[0, 48, a, a, 0, 0]]], ["sh", [[0, 48, b, b, 0, 0]]]]}; c[14] = c[14] or f"Mon to Fri ${a:g} an hour. Sat, Sun and holidays ${b:g} an hour."; fill.append(c[0])
print("car parks", len(cp), "| Transport Department", len(basic), dict(stat), "closed", shut, "| Housing Authority's standard price", std, "| Lands Department", dict(extra), "| prices from other lists", len(fill), fill)
print("  hourly price", {t: sum(t in c[9] for c in cp) for t in "PMLHC"}, "| day, night or 24 h", {t: sum(t in c[10] for c in cp) for t in "PMLHC"}, sum(bool(c[10]) for c in cp), "| any price", sum(bool(c[9] or c[10]) for c in cp), "| opening hours", sum(bool(c[17]) for c in cp))

# ---- meters, one entry per side of street and price
rows = [r for r in csv.reader(open(f"{D}/meters.csv", encoding="utf-8-sig")) if len(r) > 20]; rows = rows[next(k for k, r in enumerate(rows) if "PoleId" in r):]; H = {n: k for k, n in enumerate(rows[0])}; g = C.defaultdict(list)
for r in rows[1:]:
    if int(re.sub(r"\D", "", r[0]) or 0) > 90000: continue
    g[tuple(r[H[k]].upper() for k in ("Street", "SectionOfStreet", "VehicleType", "LPP", "OperatingPeriod", "TimeUnit", "PaymentUnit"))].append(r)
def split(rs, pos, far):   # a long street is cut where the spaces are further apart than this
    parts = []
    for r in rs:
        p = pos(r); near = [q for q in parts if any(km(p, y) < far for y in q["p"])]
        if near:
            q = near[0]; [(q["p"].extend(o["p"]), q["r"].extend(o["r"]), parts.remove(o)) for o in near[1:]]
        else: q = {"p": [], "r": []}; parts.append(q)
        q["p"].append(p); q["r"].append(r)
    return parts
mid = lambda ps: min(ps, key=lambda p: km(p, (sum(q[0] for q in ps)/len(ps), sum(q[1] for q in ps)/len(ps))))   # on a real space, not between two bends
mt = []
for k, rs in g.items():
    if k[4][-1] in "ZP": continue   # Z: the department's own tests; P: one place whose hours aren't explained anywhere
    for q in split(rs, lambda r: (float(r[H["Latitude"]]), float(r[H["Longitude"]])), .15):
        a = mid(q["p"]); poles = {}; r = q["r"][0]
        for x in q["r"]: n, l = re.fullmatch(r"(\d+)([A-Z]+)", x[H["ParkingSpaceId"]]).groups(); poles.setdefault(n, []).append(l)
        mt.append([fix(k[0]), sp(r[H["Street_tc"]]), fix(k[1]), sp(r[H["SectionOfStreet_tc"]]), round(a[0], 5), round(a[1], 5), k[2], int(k[3]), re.sub(r"\d", "", k[4]), int(k[5]), float(k[6]), ",".join(n + "".join(l) for n, l in poles.items())])

# ---- on-street spaces without a meter that anybody may use: [street, Chinese, lat, lng, M A G C, spaces, hours on the sign]
# "Free" needs proof (the app's rule: no data never says Free). N in this file = no meter, and no meter = free of charge for every kind of vehicle:
# Audit Commission, Report No. 72 (April 2019), chapter 1, 1.8(d): "16,667 non-metered (i.e. free of charge) parking spaces"; motorcycles also info.gov.hk P201102150219.
# But the road file is behind the list of meters: a space where a meter stands by now is left out (the meter is on the map with its price). Close to such
# new meters of its own kind, or when the file doesn't say N, nobody can tell: 1 at the end, and the app gives no price. No meter anywhere is for motorcycles.
class Near:   # the distance in m to the nearest of these places
    def __init__(s, ps): s.g = C.defaultdict(list); [s.g[(round(p[0], 3), round(p[1], 3))].append(p) for p in ps]
    def __call__(s, p): return min((km(p, q)*1000 for a in (-1, 0, 1) for b in (-1, 0, 1) for q in s.g.get((round(round(p[0], 3) + a/1000, 3), round(round(p[1], 3) + b/1000, 3)), ())), default=999)
GISP = list(gdbrows(tables(f"{D}/gdb/RdNet_IRNP.gdb")["GISP_ON_STREET_PARKING"])); known = Near([hk80(r["X_COOR"], r["Y_COOR"]) for r in GISP if r["METER_NONMETER"] == "M"])
newm = [(p, r[H["VehicleType"]].upper()) for r in rows[1:] for p in [(float(r[H["Latitude"]]), float(r[H["Longitude"]]))] if known(p) > 2.5]; anynew = Near([p for p, _ in newm]); newof = {k: Near([p for p, t in newm if t == k]) for k in "AGC"}
def meter_now(t, p, n):   # 0 no meter, 1 perhaps, 2 yes
    if t == "M": return 0 if n == "N" else 1
    d = newof[t](p); return 2 if anynew(p) < 2.5 or d < 8 else 1 if n != "N" or d < 40 else 0
g = C.defaultdict(list); out = C.Counter(); now = C.Counter()
for r in GISP:
    if r["METER_NONMETER"] == "M": continue
    t = {"Motor Cycles": "M", "Any Vehicles": "A", "Goods Vehicles": "G", "Coaches/Buses": "C"}.get(r["VEHICLE_TYPE_DESCRIPTION_1"])
    if not t or r["IRNP_REMARKS_ENG"] not in (None, "Private cars only", "Coach Parking Only") or t != "C" and r["IRNP_REMARKS_ENG"] == "Coach Parking Only": out[r["VEHICLE_TYPE_DESCRIPTION_1"]] += 1; continue
    hrs = sp(r["OPERATIVE_HOUR_ENG"] or r["OT_OPER_HR_DESC"]); p = hk80(r["X_COOR"], r["Y_COOR"]); w = meter_now(t, p, r["METER_NONMETER"]); now[(t, w)] += r["CAPACITY"] or 1
    if w < 2: g[(sp(r["STREET_NAME_ENG"]).upper(), sp(r["STREET_NAME_CHI"]), t, hrs, w)].append((*p, r["CAPACITY"] or 1))
def m24(x): h, m, p = re.fullmatch(r"(\d+)(?::(\d+))?(am|pm)", x).groups(); return (int(h) % 12 + (12 if p == "pm" else 0))*60 + int(m or 0)
def sign(h):   # the hours on a sign -> hours as above, or None
    h = h.lower().replace("&", "and"); W = r"(\d+(?::\d+)?(?:am|pm)) ?(?:to|-) ?(\d+(?::\d+)?(?:am|pm))"; s = lambda d, m: f"{d}:{m24(m[1])}-{m24(m[2])}"
    h = h.replace("midnight", "12am")
    if not h: return ""
    if re.fullmatch(r"at any time on (?:general|sundays? and public) holidays", h): return "h:0-1440"
    if m := re.fullmatch(W, h): return s("wfsh", m)
    if m := re.fullmatch(r"monday to saturday " + W + " general holidays", h): return s("wfs", m) + ";h:0-1440"
    if m := re.fullmatch(r"monday to friday " + W, h): return s("wf", m)
    if m := re.fullmatch(W + r"(?: except general holidays)?,? " + W + " on general holidays", h): return s("wfs", m) + f";h:{m24(m[3])}-{m24(m[4])}"
    return None
ns = []
for (s, z, t, h, w), rs in g.items():
    for q in split(rs, lambda r: r[:2], .06): a = mid(q["p"]); c = sign(h); ns.append([fix(s), z, round(a[0], 5), round(a[1], 5), t, sum(r[2] for r in q["r"]), c or "", h if c is None else "", w])
named = [(m[2], m[3], m[0], m[1]) for m in ns if m[0]]
for m in ns:
    if not m[0]: n = min(named, key=lambda x: km(x[:2], m[2:4])); m[0], m[1] = (n[2], n[3]) if km(n[:2], m[2:4]) < .15 else ("", "")
hol = sorted(e["dtstart"][0] for e in J("hol.json")["vcalendar"][0]["vevent"] if e["dtstart"][0] >= str(datetime.date.today() - datetime.timedelta(40)).replace("-", ""))
assert all(q[5] or q[2] and q[3] for c in cp for t in c[9].values() for _, qs in t for q in qs) and all(q[1] for c in cp for t in c[10].values() for q in t) and all(m[9] and m[10] for m in mt), "a price of 0 would say Free"
def trim(r):
    while r and r[-1] in ("", 0, {}): r = r[:-1]
    return r
E = lambda x: json.dumps(x, ensure_ascii=False, separators=(",", ":"))
MADE = str(datetime.date.fromtimestamp(os.path.getmtime(f"{D}/basic.json")))   # the day the prices were downloaded
if OUT.endswith(".json"): open(OUT, "w", encoding="utf-8").write(E({"v": 1, "id": "hk-park", "made": MADE, "hol": " ".join(hol), "cp": [trim(c) for c in cp], "mt": mt, "ns": [trim(n) for n in ns]}))   # the list people download, for the job on GitHub
else: open(OUT, "w", encoding="utf-8").write("// Hong Kong's parking: made by tools/parking/build_data.py from official open data (see there). Don't edit by hand.\nwindow.PARK_HK={made:" + E(MADE)\
    + ",hol:" + E(" ".join(hol)) + ",cp:" + E([trim(c) for c in cp]) + ",mt:" + E(mt) + ",ns:" + E([trim(n) for n in ns]) + "};\n")
print("meter groups", len(mt), "spaces", sum(len(re.findall("[A-Z]", m[11])) for m in mt), "hours", dict(C.Counter(m[8] for m in mt)), "for", dict(C.Counter(m[6] for m in mt)))
print("street spaces by meter (0 none: free, 1 perhaps: no price, 2 there is one now: left out)", dict(sorted(now.items())))
print("without a meter", {t: (sum(m[4] == t for m in ns), sum(m[5] for m in ns if m[4] == t)) for t in "MAGC"}, "| hours", dict(C.Counter(m[6] for m in ns if m[6])), "| not read", [m[7] for m in ns if m[7]], "| no street name", sum(not m[0] for m in ns), "| left out (not for everybody)", dict(out))
print("public holidays", len(hol), hol[0], "to", hol[-1], "|", os.path.getsize(OUT)//1024, "KB")
