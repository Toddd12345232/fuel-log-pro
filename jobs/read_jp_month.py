#!/usr/bin/env python3
"""Japan's petrol prices for the app Fuel Log Pro: the official average of each month, for the 47 prefectural capitals.

Source: 小売物価統計調査（動向編）, 総務省統計局 (Statistics Bureau of Japan), on the government's statistics portal e-Stat.
Its terms allow free use, commercial too, when the source is named and it's said that the data was edited
(https://www.e-stat.go.jp/terms-of-use). Item 7301 is regular petrol at stations with full service; self-service isn't in it.
A month's prices come out on the Friday of the week with the 19th of the next month.

  python3 -I read_jp_month.py data/jp-prices.json          reads last month's prices, if the file doesn't have them yet
  … --month 2026-11                                        that month instead
Two pages and one file are read, and nothing at all when last month is already there.
Ends with 0: saved, or nothing to do. 2: what came looks wrong, nothing saved. 3: the site couldn't be reached. 4: it's late (from the 27th) and still not there.
Only Python's own library, so that the GitHub job needs nothing else."""
import datetime, html, io, json, re, sys, time, urllib.request, zipfile
from xml.etree import ElementTree

HOME = "https://www.e-stat.go.jp/stat-search/"
CODES = "11010301 11010302 11010303 12040604 12040605 12040606 23070907 23070908 23070909 24101210 24101211 24101212".split()   # e-Stat's own names of the months
CAPITALS = [f"{p:02d}" + ("203" if p == 35 else "130" if p == 40 else "100" if p in (1, 4, 11, 12, 13, 14, 15, 22, 23, 26, 27, 28, 33, 34, 43) else "201") for p in range(1, 48)]   # the cities' official numbers: 35203 Yamaguchi, 40130 Fukuoka
NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class Wrong(Exception): pass
class Away(Exception): pass


def get(path, most=6_000_000):
    for n in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(HOME + path, headers={"User-Agent": "Mozilla/5.0 (compatible; fuel-price-check/1.0)"}), timeout=60) as r:
                if r.status != 200: raise Wrong(f"the site answered {r.status}")   # 202 is a robot check: then it doesn't want programs, and this stops
                b = r.read(most + 1)
            if len(b) > most: raise Wrong("far too big")
            return b
        except OSError as e:
            if n == 2: raise Away(f"{type(e).__name__}: {e}")
            time.sleep(20 * (n + 1))


def find(page, month):   # → (the file's number, the day it came out), or None when that month isn't out yet
    y, m = month.split("-"); name = f"{y}年{int(m)}月"
    if not re.search(rf"<title>[^<]*小売物価統計調査[^<]*月次 {name}", page): raise Wrong("that isn't the month's page")   # Tokyo's early prices make one from the end of the month itself
    for a in page.split("<article")[1:]:
        t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", a)))
        if f"主要品目の都市別小売価格【{name}】" not in t: continue
        r = re.search(r"「(\d{4})[^」]*」～「(\d{4})", t)
        if not r or not int(r[1]) <= 7301 <= int(r[2]): continue
        i, d = re.search(r"statInfId=(\d{12})&(?:amp;)?fileKind=0", a), re.search(r"公開（更新）日 (20\d\d-\d\d-\d\d)", t)
        if not i or not d: raise Wrong("the list has another form")
        return i[1], d[1]


def rows(b):   # an Excel file's first sheet → rows as { column: text }
    with zipfile.ZipFile(io.BytesIO(b)) as z:
        if sum(i.file_size for i in z.infolist()) > 30_000_000: raise Wrong("far too big")
        text = ["".join(t.text or "" for t in [*s.findall(NS + "t"), *s.findall(NS + "r/" + NS + "t")]) for s in ElementTree.fromstring(z.read("xl/sharedStrings.xml"))]   # without the reading aids (rPh)
        out = []
        for r in ElementTree.fromstring(z.read("xl/worksheets/sheet1.xml")).iter(NS + "row"):
            d = {}
            for c in r.iter(NS + "c"):
                v = c.find(NS + "v")
                if v is not None and v.text: d[re.sub(r"\d", "", c.get("r"))] = (text[int(v.text)] if c.get("t") == "s" else v.text).strip()
            out.append(d)
        return out


def read(b, month):   # → the 47 averages, in yen a litre
    try: R = rows(b)
    except (zipfile.BadZipFile, KeyError, IndexError, ValueError, ElementTree.ParseError) as e: raise Wrong(f"not the Excel file it was: {type(e).__name__}")
    head = next((r for r in R if "品目" in r.values() and "銘柄符号" in r.values()), None); codes = next((r for r in R if "地域コード" in r.values()), None); petrol = [r for r in R if "ガソリン" in r.values()]
    if not head or not codes or len(petrol) != 1: raise Wrong("the table has another form")
    at, p = {v: k for k, v in head.items()}, petrol[0]; y, m = month.split("-")
    want = {"時間軸（月）": f"{y}年{int(m)}月", "銘柄符号": "7301", "品目": "ガソリン", "単位": "1L", "表章単位": "円"}; got = {k: p.get(at.get(k)) for k in want}
    if got != want: raise Wrong(f"not last month's petrol per litre: {got}")
    col = {v: k for k, v in codes.items()}; lost = [c for c in CAPITALS if c not in col]
    if lost: raise Wrong(f"cities are missing: {lost}")
    out = []
    for c in CAPITALS:
        v = p.get(col[c], "")
        out.append(int(v) if re.fullmatch(r"\d{3}", v) else None)   # "-", "…" and the like: no price there
    return out


def check(s, was):
    v = [x for x in s if x]
    if len(v) < 42: raise Wrong(f"only {len(v)} of 47 cities have a price")
    if min(v) < 90 or max(v) > 320: raise Wrong(f"prices from {min(v)} to {max(v)} yen")
    if max(v) - min(v) > 60: raise Wrong(f"too far apart: {min(v)} to {max(v)} yen")
    far = [(i + 1, a, b) for i, (a, b) in enumerate(zip(was or [], s)) if a and b and abs(a - b) > 35]
    if far: raise Wrong(f"jumped since the month before: {far[:5]}")


def before(month, n=1):
    y, m = map(int, month.split("-")); k = y * 12 + m - 1 - n; return f"{k // 12}-{k % 12 + 1:02d}"


def main(a, fetch=get, today=None):
    path = a[0]; today = today or datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date(); month = a[a.index("--month") + 1] if "--month" in a else before(f"{today:%Y-%m}")
    try: old = json.load(open(path, encoding="utf-8"))
    except FileNotFoundError: old = {}
    have = old.get("m") or {}
    if have.get("month", "") >= month: print("nothing to do,", have["month"], "is there"); return 0
    def one(mo):
        x = find(fetch(f"files?page=1&layout=datalist&toukei=00200571&tstat=000000680001&cycle=1&year={mo[:4]}0&month={CODES[int(mo[5:]) - 1]}&result_back=1").decode("utf-8", "replace"), mo)
        return x and (x[1], read(fetch(f"file-download?statInfId={x[0]}&fileKind=0"), mo))
    try:
        new = one(month)
        if not new:
            late = today.day >= 27 and "--month" not in a; print(month, "isn't out yet" + (", and it should be" if late else "")); return 4 if late else 0
        prev = before(month); p = have["s"] if have.get("month") == prev else (one(prev) or (0, None))[1]
        check(new[1], p)
    except Away as e: print("couldn't be reached:", e); return 3
    except Wrong as e: print("STOPPED, nothing saved:", e); return 2
    out = {"v": 1, "id": "jp-prices", "m": {"month": month, "pub": new[0], "s": new[1], "was": p}}
    if "--keep" in a: out = {**old, "m": out["m"]}   # with the energy agency's last weekly averages, for test build 53
    open(path, "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, separators=(",", ":")) + "\n")
    print("saved", month, "out on", new[0], "| Tokyo", new[1][12], "Osaka", new[1][26], "| cities", sum(1 for x in new[1] if x)); return 0


if __name__ == "__main__": sys.exit(main(sys.argv[1:]))
