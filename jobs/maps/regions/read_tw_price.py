#!/usr/bin/env python3
"""CPC's posted prices for the whole of Taiwan → tw-prices.json, next to the map data (the app reads it from there).

  python3 -I read_tw_price.py "Privacy page/data/tw-prices.json"        once a day is plenty: CPC sets them for a week, from Monday 00:00

Source: the price service of CPC's own website (www.cpc.com.tw). Its open data statement (https://www.cpc.com.tw/CP/446, read 2 Jan 2027) lets anyone use and change the
site's data, free, also in products, as long as the source is named; its robots.txt lets programs in. One small answer a day, no more.
Only CPC's. Formosa's site can't be reached from outside Taiwan, and the energy agency's turns programs away: no price is shown for other companies' stations.
Stops without changing the file when anything looks wrong: an old price with its date is better than a wrong one. Exit 0 = written or unchanged, 1 = not read."""
import datetime, json, os, re, subprocess, sys
URL = "https://www-siteapi.cpc.com.tw/1/CommonOilPriceAPI?handler=TodayOilPriceString"
KEYS = {"92": "sPrice1", "95": "sPrice2", "98": "sPrice3", "e3": "sPrice4", "d": "sPrice5"}   # the order on CPC's page: 92, 95, 98, 95E3, super diesel
def fetch():
    r = subprocess.run(["curl", "-sf", "-m", "40", "--retry", "2", "-A", "fuel-map-builder/1.0", URL], capture_output=True); return r.stdout.decode("utf-8", "replace") if not r.returncode else ""
def parse(text, today):   # → {"from": "2026-12-28", "p": {...}} or a reason
    try: x = json.loads(text)
    except ValueError: return "not JSON"
    m = re.fullmatch(r"\s*(\d{1,2})月(\d{1,2})日\s*", str(x.get("PriceUpdate", "")))
    if not m: return "no date"
    ds = []
    for y in (today.year - 1, today.year, today.year + 1):   # the year isn't there: the nearest one
        try: ds.append(datetime.date(y, int(m[1]), int(m[2])))
        except ValueError: pass
    if not ds: return "no such day"
    d = min(ds, key=lambda d: abs((d - today).days))
    if not -2 <= (today - d).days <= 20: return f"the date is {d}"
    p = {}
    for k, f in KEYS.items():
        v = str(x.get(f, ""))
        if not re.fullmatch(r"\d{2}(?:\.\d{1,2})?", v): return f"{k}: {v[:20]!r}"
        p[k] = float(v)
        if not 15 <= p[k] <= 70: return f"{k} is {v}"
    if not p["92"] < p["95"] < p["98"] or not p["d"] < p["98"]: return "the prices aren't in their usual order"
    return {"from": d.isoformat(), "p": p}
def main(path, text=None, today=None):
    today = today or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).date(); n = parse(fetch() if text is None else text, today)
    if isinstance(n, str): print("not read:", n); return 1
    old = json.load(open(path, encoding="utf-8")) if os.path.exists(path) else {}
    if old.get("from") == n["from"] and old.get("p") == n["p"]: print("the same as before, from", n["from"]); return 0
    if old.get("from", "") > n["from"]: print("not read: older than what's there"); return 1
    if old.get("p") and any(abs(n["p"][k] - v) > 4 for k, v in old["p"].items() if k in n["p"]): print("not read: more than NT$4 different from last week"); return 1   # has never happened in a week
    was = old.get("was") if old.get("from") == n["from"] else old.get("p")
    json.dump({"v": 1, "id": "tw-prices", **n, **({"was": was} if was else {})}, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=0); print("written:", n); return 0
if __name__ == "__main__": sys.exit(main(sys.argv[1]))
