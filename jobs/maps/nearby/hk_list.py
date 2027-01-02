"""Hong Kong's petrol stations, chargers and pump prices, for build_nearby.py and for the weekly job on GitHub.

  python3 -I hk_list.py <folder> <hk-fuel.json>      the job: writes the app's list again from the three files in the folder (read_hk.py gets them):
    stations.json  OpenStreetMap (ODbL), amenity=fuel in Hong Kong      chargers.json  Environmental Protection Department, places, plugs and prices
    prices.json    Consumer Council, pump prices, open data on DATA.GOV.HK (the app downloads the newest itself; these are for when it can't)"""
import datetime, json, os, re, sys
CO = {"Sinopec": "sinopec", "PetroChina": "petrochina", "Caltex": "caltex", "Esso": "esso", "Shell": "shell"}; KIND = {"Standard Petrol": "s", "Premium Petrol": "p", "Diesel": "d"}
CODES = {(22.2684,114.1629): "pk", (22.2739,114.2426): "cw", (22.2671,114.2451): "cw", (22.2755,114.1673): "kr", (22.276,114.1559): "mr"}   # Sinopec's Peak Road, Chai Wan (two), Kennedy Road and MacDonnell Road: some days' discounts leave them out ("no" in discounts.json)
NAMES = {1275356141: ("Tung Chung 1", "東涌1"), 1517652126: ("Tung Chung 2", "東涌2"), 143199672: ("Ping Shan", "屏山"), 1510207437: ("Fui Sha Wai", "灰沙圍")}   # no address, but OpenStreetMap says which station it is
def stations(elements):   # OpenStreetMap's petrol stations → [company, lat, lng, address, Chinese address, code]
    out = []
    for x in elements:
        t = x["tags"]; la = x.get("lat") or x["center"]["lat"]; lo = x.get("lon") or x["center"]["lon"]
        b = " ".join(str(t.get(k, "")) for k in ("brand:en","brand","operator:en","operator","name:en","name")).lower()
        c = next((k for k in ("sinopec","petrochina","caltex","esso","shell") if k in b), None)
        if not c or t.get("fuel:lpg") == "only": continue
        a = t.get("addr:street:en") or t.get("addr:street") or ""
        zh = t.get("addr:street:zh") or "".join(re.findall(r"[\u4e00-\u9fff]+", t.get("addr:street") or ""))
        en = " ".join(re.findall(r"[A-Za-z][A-Za-z' .\-]*", a)).strip(); no = t.get("addr:housenumber") or ""
        if en and no: en = no + " " + en
        if zh and re.fullmatch(r"[\dA-Za-z\-–, ]+", no): zh = zh + no + "號"
        if not en and not zh: en, zh = NAMES.get(x["id"], ("", ""))
        twin = next((o for o in out if o[0] == c and abs(o[1]-la) < .00014 and abs(o[2]-lo) < .00014), None)   # drawn twice in OpenStreetMap (within about 15 m): one station
        if twin:
            if not twin[3] and not twin[4]: twin[3:5] = [en, zh]
            print("the same station twice:", c, round(la,5), round(lo,5)); continue
        out.append([c, round(la,5), round(lo,5), en, zh, next((v for (p,q),v in CODES.items() if c == "sinopec" and abs(la-p) < .0006 and abs(lo-q) < .0006), 0)])
    return out
# the same reading as readChargers in index.html
def chargers(raw):   # the Environmental Protection Department's file → {"at", "list"}
    def short(o):   # whole numbers without .0, nothing at the end that is 0
        o = [int(v) if v == int(v) else v for v in o]
        while o[-1] == 0: o.pop()
        return o
    T = {"Standard": 0, "Medium": 1, "Quick": 2, "Fast": 3}; c = lambda v: str(v or "").strip(); ev = []
    for r in raw["data"]:
        l = r.get("location") or {}; k = {}
        if not (22 < (l.get("lat") or 0) < 23 and 113 < (l.get("lng") or 0) < 115): continue
        for x in r.get("chargerTotalByCombinations") or []:
            ty = T.get(str(x.get("typeEName") or "").split(" ")[0])
            if ty is None or not (x.get("numOfCharger") or 0) > 0: continue
            pl = int(x.get("chargingStandardID") or 0); o = k.setdefault((ty, pl), [ty, 0, 0, pl, 0, 0, 0, 0, 0]); o[1] += x["numOfCharger"]   # power, chargers, $/kWh, plug, $ by time, its seconds, idle $, its seconds, several prices?
            if x.get("chargingFeeByEnergy") and x.get("chargingFeeByEnergyUnit") == 1000:
                ns = [n for n in map(float, re.findall(r"\d+(?:\.\d+)?", str(x["chargingFeeByEnergy"]))) if .5 < n < 20]
                if ns:
                    if len(set(ns)) > 1 or (o[2] and o[2] != min(ns)): o[8] = 1
                    o[2] = min(o[2] or 99, *ns)
            def fee(v, s, pick=min):   # "4-20" is a range
                n = [n for n in map(float, re.findall(r"\d+(?:\.\d+)?", str(v if v is not None else ""))) if n < 1000]
                return (pick(n), s, len(set(n)) > 1) if n and (s or 0) > 0 else None
            tm = fee(x.get("chargingFeeByTime"), x.get("chargingFeeByTimeUnit")); idle = fee(x.get("idleChargingFee"), x.get("idleChargingFeeUnit"), max)
            if tm:
                if tm[2]: o[8] = 1
                if o[5] and o[4] / o[5] != tm[0] / tm[1]: o[8] = 1
                if not o[5] or tm[0] / tm[1] < o[4] / o[5]: o[4], o[5] = tm[:2]
            if idle and idle[0] > 0 and (not o[7] or idle[0] / idle[1] > o[6] / o[7]): o[6], o[7] = idle[:2]
        if k: ev.append([r["id"], c(r.get("carParkEName")), c(r.get("carParkCName")), c(r.get("carParkScName")), c(r.get("openingHoursEn")), c(r.get("openingHoursCh")), c(r.get("openingHoursSc")), round(l["lat"], 6), round(l["lng"], 6), [short(k[i]) for i in sorted(k, reverse=True)]])
    return {"at": raw["lastUpdateDate"], "list": ev}
def prices(l):   # {"s": {company: HK$ a litre}, "p", "d"}; stops when anything is missing or odd
    out = {KIND[x["type"]["en"]]: {CO[v["vendor"]["en"]]: float(v["price"]) for v in x["prices"]} for x in l}
    assert sorted(out) == ["d", "p", "s"] and all(len(v) == 5 and all(15 < n < 60 for n in v.values()) for v in out.values()), "pump prices: not as expected"
    return out
if __name__ == "__main__":
    D, OUT = sys.argv[1:3]; J = lambda f: json.load(open(f"{D}/{f}", encoding="utf-8")); today = str(datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date())
    st = stations(J("stations.json")["elements"]); ev = chargers(J("chargers.json")); json.dump(ev, open(D + "/chargers-epd.json", "w", encoding="utf-8"), ensure_ascii=False)   # build_data.py reads this one
    d = {"v": 1, "id": "hk-fuel", "made": today, "deals": 1, "postAt": today, "post": prices(J("prices.json")), "st": st, "evAt": ev["at"], "ev": ev["list"]}
    open(OUT, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, separators=(",", ":"))); print(len(st), "stations,", len(ev["list"]), "charging places", d["post"])
