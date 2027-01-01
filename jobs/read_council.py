"""Reads the walk-in discounts (門市折扣) of the coming seven days from the Consumer Council's Oil Price Watch → tools/nearby/discounts.json.

Run:  python3 -I tools/nearby/read_council.py [out.json]          reads the site: four pages, a few seconds apart. At most once a day, so the site isn't disturbed
      python3 -I tools/nearby/read_council.py --saved DIR TIME [out.json]   from saved pages in DIR (p-en.html p-tc.html d-en.html d-tc.html), read at TIME (2026-12-30T19:27+08:00)

Used with the Consumer Council's written permission, for the walk-in discounts only. Credit card, member, single-station and other offers are not read.
Nothing is guessed. Every number is read four times: the page has two tables of the same list (wide screens, phones), in English and in Chinese.
When they differ, or anything looks new (a company, a station name, a membership, a date), it stops with an error and the old file stays as it was.
A company that all four tables leave out has no discount in these seven days.
Uses only Python's own library, so it also runs as a daily job elsewhere.
Ends with 0: read; 3: the site couldn't be reached at all, so nothing was read and a later start may try; 1: anything else, that was today's reading.
"""
import sys, re, json, os, time, datetime, urllib.request, urllib.error
from html.parser import HTMLParser

SITE = "https://oil-price.consumer.org.hk"
PAGES = {"p-en": "/en/weekly-discount", "p-tc": "/tc/weekly-discount", "d-en": "/en/diesel/weekly-discount", "d-tc": "/tc/diesel/weekly-discount"}
HKT = datetime.timezone(datetime.timedelta(hours=8))
CO = {"Sinopec": "sinopec", "PetroChina": "petrochina", "Caltex": "caltex", "Esso": "esso", "Shell": "shell", "中石化": "sinopec", "中國石油": "petrochina", "加德士": "caltex", "埃索": "esso", "蜆殼": "shell"}
FUEL = {"Standard Petrol": "s", "Premium Petrol": "p", "Diesel": "d", "無鉛汽油": "s", "特級無鉛汽油": "p", "柴油": "d"}
WALK, KINDS = ("Walk-in Discount", "門市折扣"), ("Walk-in Discount", "Designated Station Discount", "Credit Card Discount", "Member Special Promotion", "Other Promotion", "門市折扣", "指定油站折扣", "信用卡折扣", "會員特別優惠", "其他優惠")
# the membership a discount needs, as the app has it (nearCard in index.html): the page must say the same
CARD = {("s", "sinopec"): "x card", ("p", "sinopec"): "x card", ("s", "petrochina"): "discount card|折扣卡", ("p", "petrochina"): "discount card|折扣卡", ("s", "caltex"): "rewards card|加fun咭", ("p", "caltex"): "rewards card|加fun咭", ("d", "caltex"): "cashcard|現金咭|現金卡",
        ("s", "esso"): "esso smiles", ("p", "esso"): "esso smiles", ("s", "shell"): "shell go", ("p", "shell"): "shell go", ("d", "shell"): "shell go", ("d", "sinopec"): "", ("d", "petrochina"): "", ("d", "esso"): ""}
# stations a discount can leave out → the codes build_nearby.py gives them
STN = {"chai wan": "cw", "peak": "pk", "peak road": "pk", "the peak": "pk", "kennedy road": "kr", "macdonnell road": "mr", "柴灣": "cw", "山頂": "pk", "山頂道": "pk", "堅尼地道": "kr", "麥當勞道": "mr"}
MONTH = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}

class Stop(Exception): pass

class Tables(HTMLParser):
    def __init__(s): super().__init__(convert_charrefs=True); s.t, s.names, s.row, s.cell, s.skip = [], [], None, None, 0
    def handle_starttag(s, tag, a):
        a = dict(a)
        if tag == "table": s.t.append([]); s.names.append(" ".join((a.get("title") or "").split()))
        elif tag == "tr" and s.t: s.row = []; s.t[-1].append(s.row)
        elif tag in ("td", "th") and s.row is not None: s.cell = [int(a.get("colspan") or 1), int(a.get("rowspan") or 1), ""]; s.row.append(s.cell)
        elif tag in ("br", "p", "div", "li") and s.cell: s.cell[2] += " "
        if tag in ("script", "style"): s.skip += 1
    def handle_endtag(s, tag):
        if tag in ("td", "th"): s.cell = None
        if tag == "tr": s.row = None
        if tag in ("script", "style"): s.skip -= 1
    def handle_data(s, d):
        if s.cell is not None and not s.skip: s.cell[2] += d

def grid(table):   # a table with its merged cells written out: one text for every square
    g = {}
    for y, row in enumerate(table):
        x = 0
        for cs, rs, text in row:
            while (y, x) in g: x += 1
            text = " ".join(text.split())
            for dy in range(rs):
                for dx in range(cs): g[y + dy, x + dx] = text
            x += cs
    h, w = len(table), max((x for _, x in g), default=-1) + 1
    return [[g.get((y, x), "") for x in range(w)] for y in range(h)]

def day(text, now):   # "Today 30 Dec", "星期四 12月31日" → the date, in the year that puts it near today
    m = re.search(r"(\d{1,2}) (%s)\b" % "|".join(MONTH), text); z = re.search(r"(\d{1,2})月(\d{1,2})日", text)
    if not m and not z: raise Stop(f"not a day: {text!r}")
    mo, d = (MONTH[m[2]], int(m[1])) if m else (int(z[1]), int(z[2]))
    return min((datetime.date(y, mo, d) for y in (now.year - 1, now.year, now.year + 1)), key=lambda x: abs((x - now.date()).days))

def cell(text, k, c):   # one square of the walk-in row → [dollars, note, stations left out], or None when it's empty
    if not text: return None
    m = re.fullmatch(r"-\s*\$\s*(\d{1,2}(?:\.\d{1,2})?)\s*(.*)", text)
    if not m: raise Stop(f"{c} {k}: can't read {text!r}")
    v, rest = float(m[1]), m[2].strip()
    if not 0 < v < 25: raise Stop(f"{c} {k}: {v} a litre can't be right")
    note = re.sub(r"\s*(?:Remarks?|備註|傋註)\s*", " ", rest).strip()
    if not re.search(CARD[k, c], note.lower()): raise Stop(f"{c} {k}: another membership? {note!r}")
    if not CARD[k, c] and note: raise Stop(f"{c} {k}: a new condition: {note!r}")
    out, left = [], re.sub(r"\s", " ", note)
    m = re.search(r"not applicable (?:at|to) (.+?)\.?$", left) or re.search(r"不適用於(.+?)。?$", left)
    if m:
        for n in re.split(r"\s*(?:,|、|\band\b|及)\s*", m[1]):
            n = re.sub(r"\s*(?:stations?|油站)\s*$", "", n.strip().lower()).strip()
            if n and n not in STN: raise Stop(f"{c} {k}: an unknown station: {n!r}")
            if n and STN[n] not in out: out.append(STN[n])
        if not out: raise Stop(f"{c} {k}: which stations? {note!r}")
    elif re.search(r"not applicable|不適用|except|除", left): raise Stop(f"{c} {k}: a new condition: {note!r}")
    if len(note) > 260: raise Stop(f"{c} {k}: a very long note")
    return [v, note, sorted(out)]

def page(html, now):   # → the days, and {(fuel, company): one square for each day}, after comparing the page's two tables
    p = Tables(); p.feed(html); ts, names = [grid(t) for t in p.t if t], [n for t, n in zip(p.t, p.names) if t]
    if not ts or len(ts) % 2 == 0: raise Stop(f"{len(ts)} tables: the page has changed")
    days = [day(x, now) for x in ts[0][0][2:]]
    if len(days) != 7 or any((b - a).days != 1 for a, b in zip(days, days[1:])): raise Stop(f"not seven days in a row: {days}")
    half = len(ts) // 2; wide, small = ts[1:1 + half], ts[1 + half:]; out = {}
    for w, s, n1, n2 in zip(wide, small, names[1:], names[1 + half:]):
        m = re.fullmatch(r"(\S+) - .*[(（]([^()（）]+)[)）]", w[0][0])
        if not m or m[1] not in CO or m[2] not in FUEL: raise Stop(f"an unknown company or fuel: {w[0][0]!r}")
        if not n1 == n2 == w[0][0]: raise Stop(f"tables of different fuels: {w[0][0]!r} {n1!r} {n2!r}")
        key = FUEL[m[2]], CO[m[1]]
        if key in out: raise Stop(f"{key} twice")
        bad = [r[1] for r in w if r[1] and r[1] not in KINDS]
        if bad: raise Stop(f"{key}: a new kind of offer: {bad}")
        rows = [r[2:9] for r in w if r[1] in WALK]
        if len(rows) > 1: raise Stop(f"{key}: several rows of walk-in discounts")
        a = rows[0] if rows else [""] * 7
        # the phone's table: a line for each day, a column for each kind
        cols = [x for x, h in enumerate(s[0]) if h in WALK]
        if len(cols) > 1 or bool(cols) != bool(rows) or len(s) != 8: raise Stop(f"{key}: the two tables differ in shape")
        if [day(r[0], now) for r in s[1:]] != days: raise Stop(f"{key}: the two tables have different days")
        b = [r[cols[0]] for r in s[1:]] if cols else [""] * 7
        if a != b: raise Stop(f"{key}: the two tables differ: {a} {b}")
        out[key] = [cell(x, *key) for x in a]
    return days, out

def read(html, now):   # html: the four pages → what goes in the file
    got = {k: page(v, now) for k, v in html.items()}; days = got["p-en"][0]
    if any(d != days for d, _ in got.values()): raise Stop("the pages have different days")
    if abs((days[0] - now.date()).days) > 1: raise Stop(f"the list starts on {days[0]}")
    en, tc = {**got["p-en"][1], **got["d-en"][1]}, {**got["p-tc"][1], **got["d-tc"][1]}
    # a company with no offer at all in these seven days isn't on the page (PetroChina's standard petrol from 1 Jan 2027): no discount.
    # Believed only when all four tables leave it out, the pages are whole, and most companies are there
    gone = set(CARD) - set(en)
    if set(en) != set(tc) or set(en) - set(CARD): raise Stop(f"companies missing or new: {sorted(set(CARD) ^ set(en))} {sorted(set(CARD) ^ set(tc))}")
    if any("</html>" not in v.lower() for v in html.values()): raise Stop("a page was cut off")
    if len(gone) > 4 or any(sum(x[0] == k for x in en) < 3 for k in "spd"): raise Stop(f"many companies missing: {sorted(gone)}")
    week, no, say = {"s": {}, "p": {}, "d": {}}, {}, {}
    for (k, c), cells in en.items():
        for i, (a, b) in enumerate(zip(cells, tc[k, c])):
            if (a and [a[0], a[2]]) != (b and [b[0], b[2]]): raise Stop(f"{k} {c}, day {i}: English {a}, Chinese {b}")
        num = lambda v: int(v) if v == int(v) else v
        week[k][c] = [x and num(x[0]) for x in cells]
        if any(x and x[2] for x in cells): no.setdefault(k, {})[c] = [x[2] if x else [] for x in cells]
        notes = {}
        for i, (a, b) in enumerate(zip(cells, tc[k, c])):
            if a and (a[1] or b[1]): notes.setdefault((a[1], b[1]), []).append(i)
        if notes: say.setdefault(k, {})[c] = [[d, *n] for n, d in notes.items()]
    for k, c in sorted(gone): week[k][c] = [None] * 7; print(f"not on the page, so no discount: {c} {k}")
    if sum(v is not None for f in week.values() for l in f.values() for v in l) < 20: raise Stop("hardly any discounts: the page may be half written")
    return {"v": 1, "read": now.isoformat(timespec="minutes"), "from": str(days[0]), "to": str(days[-1]), "source": "消費者委員會－油價資訊通", "url": SITE + PAGES["p-tc"], "week": week, "no": no, "say": say}

def fetch(path):
    q = urllib.request.Request(SITE + path, headers={"User-Agent": "FuelLogDiscounts/1.0 (once a day)"})
    with urllib.request.urlopen(q, timeout=40) as r:
        if r.status != 200: raise Stop(f"HTTP {r.status}")
        return r.read(4_000_000).decode("utf-8")

if __name__ == "__main__":
    a = sys.argv[1:]; here = os.path.dirname(os.path.abspath(__file__)); html = {}
    try:
        if a[:1] == ["--saved"]: html = {k: open(os.path.join(a[1], k + ".html"), encoding="utf-8").read() for k in PAGES}; now = datetime.datetime.fromisoformat(a[2]); a = a[3:]
        else:
            for k, p in PAGES.items(): html[k] = fetch(p); time.sleep(3)
            now = datetime.datetime.now(HKT)
        new = read(html, now)
    except (Stop, OSError, ValueError, IndexError) as e:
        print(f"Not updated: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(3 if not html and isinstance(e, OSError) and not isinstance(e, urllib.error.HTTPError) else 1)
    f = a[0] if a else os.path.join(here, "discounts.json"); old = {}
    try: old = json.load(open(f, encoding="utf-8"))
    except (OSError, ValueError): pass
    for k, l in new["week"].items():   # what's different for the days both lists have
        for c, v in l.items():
            for i, x in enumerate(v):
                d = str(datetime.date.fromisoformat(new["from"]) + datetime.timedelta(i)); w = (old.get("week") or {}).get(k, {}).get(c); j = (datetime.date.fromisoformat(d) - datetime.date.fromisoformat(old["from"])).days if w else -1
                if w and 0 <= j < len(w) and w[j] != x: print(f"changed: {c} {k} {d}: {w[j]} → {x}")
    tmp = f + ".new"; open(tmp, "w", encoding="utf-8").write(json.dumps(new, ensure_ascii=False, separators=(",", ":")) + "\n"); os.replace(tmp, f)
    print("read", new["read"], new["from"], "to", new["to"], "→", f)
