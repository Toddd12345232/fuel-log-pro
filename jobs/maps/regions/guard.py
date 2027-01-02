#!/usr/bin/env python3
"""Is a newly made list good enough to replace the one people have? Used by the jobs on GitHub, and before uploading by hand.

  python3 -I guard.py old.json new.json [big]          0: yes, or nothing but the date changed (then it says "same")     1: no, with the reasons     big: a large change is right this time

Sources break in many ways: a city sends half its list, a column moves, a price is written in a new way. A list that is suddenly much shorter, or whose prices changed
in many places at once, is kept back until somebody has looked at it; the old one is still right about nearly everything."""
import json, re, sys
def price(c, hk):   # the first hourly price of a place, or None
    if hk:
        t = (c[9] if len(c) > 9 else None) or {}; r = t.get("P") or t.get("M") or next(iter(t.values()), None); return json.dumps(r).replace(".0,", ",") if r else None
    return json.dumps(c[7]) if len(c) > 7 and c[7] else None
def amount(p): return max(map(float, re.findall(r"\d+(?:\.\d+)?", p)), default=0)
def check(a, b):
    bad, note = [], []; hk = a["id"].startswith("hk-")
    if a["id"] != b["id"] or b["v"] != 1 or not re.fullmatch(r"20\d\d-\d\d-\d\d", b["made"]) or b["made"] < a["made"]: return ["not the same list, or older than what's there"], note
    for k in sorted(a.keys() | b.keys()):
        if isinstance(a.get(k), list) or isinstance(b.get(k), list):
            n, m = len(a.get(k) or []), len(b.get(k) or []); note.append(f"{k} {n} → {m}")
            if k not in b or k not in a or n >= 20 and not .94 <= m / n <= 1.12 or n < 20 and abs(n - m) > 3: bad.append(f"{k}: {n} before, {m} now")
    at = (lambda s: (round(s[1], 3), round(s[2], 3))) if a["id"] == "hk-fuel" else (lambda s: (round(s[1] / 100), round(s[2] / 100)))
    if "st" in a and a["id"].endswith("-fuel"):
        o, n = {(s[0], *at(s)) for s in a["st"]}, {(s[0], *at(s)) for s in b["st"]}; gone = len(o - n) / max(1, len(o)); note.append(f"stations that moved or went {gone:.1%}")
        if gone > .08: bad.append(f"{gone:.0%} of the stations are elsewhere or another brand")
    if "cp" in a:
        key = (lambda c: (c[0], round(c[2], 3), round(c[3], 3))) if hk else (lambda c: (c[0][0], round(c[1] / 50), round(c[2] / 50), c[3] if len(c) > 3 else ""))
        O, N = {key(c): c for c in a["cp"]}, {key(c): c for c in b["cp"]}; both = O.keys() & N.keys(); gone = 1 - len(both) / max(1, len(O)); note.append(f"car parks gone {gone:.1%}")
        if gone > .1: bad.append(f"{gone:.0%} of the car parks are gone")
        po, pn = sum(price(c, hk) is not None for c in a["cp"]), sum(price(c, hk) is not None for c in b["cp"]); ch = [k for k in both if price(O[k], hk) != price(N[k], hk)]; note.append(f"with a price {po} → {pn}, changed {len(ch)}")
        if not .92 <= pn / max(1, po) <= 1.15: bad.append(f"prices: {po} before, {pn} now")
        if len(ch) > max(12, .08 * po): bad.append(f"{len(ch)} prices changed at once")
        wild = [(k, price(O[k], hk), price(N[k], hk)) for k in ch if price(O[k], hk) and price(N[k], hk) and not 1 / 3 <= (json_first(O[k], hk) + .01) / (json_first(N[k], hk) + .01) <= 3]
        if len(wild) > 3: bad.append(f"{len(wild)} prices three times as high or low: {wild[:2]}")
        for k in ch[:12]: note.append(f"   {k[-1] or k[0]}: {str(price(O[k], hk))[:110]} → {str(price(N[k], hk))[:110]}")
        if not hk:
            fo, fn = (sum(len(c) > 6 and c[6] == "n" for c in l["cp"]) for l in (a, b)); note.append(f"free {fo} → {fn}")
            if not .9 <= fn / max(1, fo) <= 1.1: bad.append(f"free of charge: {fo} before, {fn} now")
    if "ns" in a and a["id"] == "hk-park":
        fo, fn = (sum(len(c) < 9 or not c[8] for c in l["ns"]) for l in (a, b)); note.append(f"street places without a meter {fo} → {fn}")
        if not .9 <= fn / max(1, fo) <= 1.1: bad.append(f"street places without a meter: {fo} before, {fn} now")
    if "post" in a and any(abs(b["post"][k][c] - v) > 4 for k, d in a["post"].items() for c, v in d.items()): bad.append("a pump price moved more than HK$4 a litre")
    return bad, note
def json_first(c, hk):   # the first amount of the price, to see a price that is far off
    r = json.loads(price(c, hk))
    if hk: return float(r[0][1][0][2] or 0)
    f = r.get("f"); return float(f if isinstance(f, (int, float)) else f[0][1] if f else r["b"][0][3] if r.get("b") else r["m"][0][0])
if __name__ == "__main__":
    a, b = (json.load(open(f, encoding="utf-8")) for f in sys.argv[1:3]); bad, note = check(a, b); print("\n".join(note))
    if {**a, "made": ""} == {**b, "made": ""}: print("same")
    if bad and sys.argv[3:] != ["big"]: print("KEPT BACK:", "; ".join(bad)); sys.exit(1)
    print("good" + (" (a large change, allowed: " + "; ".join(bad) + ")" if bad else ""))
