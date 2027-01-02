"""Reads the prices Hong Kong car parks write as free text (Transport Department open data, remark_en) into hourly rates.

rates(text, day, t0, t1) -> {vehicle: [per hour for the first 2 hours, per hour after, minimum hours, flat price]}
vehicle: P car or small van, M motorcycle, L light goods, H medium/heavy goods, C coach.
day: "w" Monday to Thursday, "f" Friday, "s" Saturday, "h" Sunday and public holidays. t0, t1: the hours to look at, in minutes.
table(text) -> {vehicle: [[days, [[from, to, first, after, minimum, flat], ...]], ...]}: the same for the whole week, from and to in half hours (0-48).
Strict on purpose: when it isn't sure, the vehicle is left out, and the app should say "price not given" and show the text itself.
"""
import re, html
V = [("M", r"motor\s?-?cycles?|motor(?=\s*:)"), ("H", r"(?:medium\s*(?:/|&|and)?\s*)?heavy\s*goods?\s*vehicles?|medium\s*goods?\s*vehicles?|medium/heavy goods vehicles?|HGVs?|trucks?"),
     ("L", r"light\s*goods?\s*vehicles?|LGVs?"), ("C", r"coach(?:es)?|(?<!mini )(?<!mini)(?<!light )bus(?:es)?"), ("X", r"mini\s?bus(?:es)?|light\s?bus(?:es)?|taxis?|container vehicles?|tractors?|bicycles?"),
     ("P", r"private\s*(?:cars?|vehicles?)|general parking|\(general\)|\bvans?\b|\bcars?\b(?!\s*park)")]
VR = re.compile("|".join(f"(?P<{k}>{r})" for k, r in V), re.I)
MONEY = r"(?:HK)?\$\s*(\d+(?:\.\d+)?)(?![\d.]*\d)"
HOUR = re.compile(MONEY + r"\s*(?:/|per|\(per|an|each)?\s*(half[\s-]*(?:an[\s-]*)?hour|1/2\s*hour|30\s*min\w*|hours?(?!ly)|hrs?\b)|per\s*(half[\s-]*hour|hours?)\s*[:/]?\s*" + MONEY + r"|(?:hourly)(?![^$\n]{0,40}(?:limited|spaces))(?:(?!day|night|month|\d\s*/)[^$\n]){0,45}?" + MONEY + r"(?!\s*(?:/|per)\s*(?:half|day|month|hour|hr|30|1/2))", re.I)
WIN = re.compile(r"(\d{1,2}):?(\d{2})\s*(?:-|to|–)\s*:?(\d{1,2}):?(\d{2})")
DAY = re.compile(r"(?P<all>mon\w*\s*(?:-|to|–)\s*(?:to\s*)?(?:sun\w*)|mon\w*\s*(?:-|to|–)\s*fri\w*\s*,\s*sat|mon\w*\s*(?:-|to|–)\s*sat\w*\s*(?:,|&|and)+\s*sun|daily(?!\s*:)|everyday)|(?P<fs>fri\w*\s*(?:-|to|–)\s*(?:sun|sat\w*\s*,\s*sun)|fri\w*\s*,\s*sat\w*\s*(?:,|&|and)+\s*sun)"
    r"|(?P<ms>mon\w*\s*(?:-|to|–)\s*sat\w*)|(?P<mt>mon\w*\s*(?:-|to|–)\s*thu\w*)|(?P<wd>mon\w*\s*(?:-|to|–)\s*fri\w*)|(?P<we>sat\w*\s*(?:,|to|-|–|&|and|\s)\s*sun\w*)|(?P<su>sun\w*\s*(?:,|&|and|/|to)\s*(?:public )?holidays?)|(?P<sa>\bsat(?:urday)?s?\b(?=\s*[:(\d]))|(?P<fr>\bfri(?:day)?s?\b(?=\s*[:(\d]))", re.I)
WANT = {"w": ("mt", "wd", "ms", "all"), "f": ("fr", "fs", "wd", "ms", "all"), "s": ("sa", "we", "fs", "ms", "all"), "h": ("su", "we", "fs", "all")}

HEAD = re.compile(r"^(?:day|night|hourly)?\s*park\w*\s*(\(?\d{1,2}:?\d{2}\s*-\s*\d{1,2}:?\d{2}\)?)\s*:?$(?!\n\s*\$)", re.I | re.M)   # a heading; "Night Park (18:00-08:00):" with its own price on the next line isn't one

def clean(t):
    t = html.unescape(re.sub(r"<br\s*/?>", "\n", t or "", flags=re.I)); t = re.sub(r"<[^>]+>", " ", t)
    for a, b in zip("：，；（）／－＄　", ":,;()/-$ "): t = t.replace(a, b)
    t = re.sub(r"(\d{4}):-(\d)", r"\1-\2", t)
    t = re.sub(r"(\$ ?[\d.]+ ?/ ?half)(?= *(?:$|[\n/;]))", r"\1 hour", t)   # some texts are cut off after "$2/half"
    t = re.sub(r"[ \t]+", " ", t); return re.sub(r"\s*\n\s*", "\n", t).strip()

def shown(t):   # the text to show people: without the empty "Height limit" line
    t = clean(t); t = re.sub(r"^(?:Height Limit:\s*)+", "", t, flags=re.I); return re.sub(r"^\d(?:\.\d+)?[ ]*(?:\(?M\)?(?![a-z])[ ]*)?(?:\n|$)", "", t, flags=re.I).strip()

def covers(a, b, t0, t1):   # does the window a-b (minutes) cover t0-t1?
    if b <= a: return t0 >= a or t1 <= b
    return a <= t0 and t1 <= b

def pick(txt, day, t0, t1):
    """one vehicle's text -> [first, after, minimum, flat] or None"""
    if re.search(r"3rd 30 min|(?<!& )(?<!and )(?:2nd|second) hour:|(?:first|1st) hour\b", txt, re.I): return None   # steps this table can't hold
    ms = list(DAY.finditer(txt)); parts = []
    if ms:
        if re.search(r"\$", txt[:ms[0].start()]) : parts.append(("any", txt[:ms[0].start()]))
        for i, m in enumerate(ms):
            k = m.lastgroup; end = ms[i+1].start() if i+1 < len(ms) else len(txt); head = [h for h in HEAD.finditer(txt[:m.start()])]
            parts.append((k, (head[-1].group(1) + "\n" if head else "") + txt[m.start():end]))
        # "Sat, Sun & public holidays" right after "Mon to Fri" without a price of its own shares the next price
        want = WANT[day]; mine = []
        for i, (k, p) in enumerate(parts):
            if k in want:
                j = i
                while "$" not in parts[j][1] and j+1 < len(parts): j += 1
                mine.append(parts[j][1])
        if not mine: mine = [p for k, p in parts if k == "any"]
        if not mine: return None
    else: mine = [txt]
    # "$26 per hour ... Day Park Monday to Saturday $210": the days belong to the pass, the price per hour stands before them
    if not any(HOUR.search(p) for p in mine) and any(k == "any" and HOUR.search(p) for k, p in parts): mine = [p for k, p in parts if k == "any"]
    got = []
    for p in mine:
        for m in HOUR.finditer(p):
            amt = float(m.group(1) or m.group(4) or m.group(5)); unit = (m.group(2) or m.group(3) or "hour").lower(); r = amt * (2 if re.search("half|30|1/2", unit) else 1)
            before = p[:m.start()]; w = list(WIN.finditer(before)); win = None
            aft = WIN.search(m.group(0)) or re.match(r" *\(" + WIN.pattern + r"\)", p[m.end():m.end()+24])   # "Hourly Fee (07:00 - 23:00): $21", "$40/hr (08:00-23:00)"
            if aft: win = (int(aft[1])*60+int(aft[2]), int(aft[3])*60+int(aft[4]))
            elif w: q = w[-1]; win = (int(q[1])*60+int(q[2]), int(q[3])*60+int(q[4]))
            else:
                a = WIN.match(re.sub(r"^[^\d\n]{0,3}", "", p[m.end():m.end()+20]))
                if a: win = (int(a[1])*60+int(a[2]), int(a[3])*60+int(a[4]))
            line = before.rsplit("\n", 1)[-1] + p[m.start():m.end()]
            if re.search(r"concession|electric|loading|discount|promotion|member|up to (?:HK)?\$", line, re.I): continue
            if win and not covers(win[0], win[1], t0, t1): continue
            got.append((r, bool(re.search(r"thereafter|after that|after (?:the )?first|onwards|subsequent", before[-40:].rsplit("$", 1)[-1], re.I) or re.match(r" *\((?:after the|3rd hour)", p[m.end():m.end()+14], re.I)), bool(re.search(r"(first|1st)[^\n$]{0,14}(two|2|2nd)?[^\n$]{0,10}(hours?)?[^$\n]{0,12}$", before[-40:], re.I))))
    if got:
        first = [g for g in got if not g[1]]; after = [g for g in got if g[1]]
        if not first: return None
        vals = {g[0] for g in first}
        if len(vals) > 1: return None   # two different prices for the same hours: not sure
        r1 = first[0][0]; r2 = after[0][0] if after else r1
        if after and len({g[0] for g in after}) > 1: return None
        mn = re.search(r"min\w*\s*(?:charge|parking)?[^\d\n]{0,14}(\d)\s*hours?", txt, re.I)
        return [r1, r2, int(mn[1]) if mn else 0, 0]
    if re.search(r"hourly|per\s*(?:half|hour)|/\s*(?:half|hour|hr)", txt, re.I): return None   # it has an hourly price we could not read: a pass would be too high
    if re.search(r"\d{1,2}:\d{2}\) *\$", txt): return None   # "(07:00-23:00) $21, (23:00-07:00) $17": prices without saying per what
    flat = []   # only a pass that covers the whole stay
    for p in mine:
        for m in re.finditer(r"day\s*park[^$]{0,40}?" + MONEY + r"|(\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2})\s*" + MONEY, p, re.I):
            w = WIN.search(m.group(0)); amt = m.group(1) or m.group(3)
            if w and covers(int(w[1])*60+int(w[2]), int(w[3])*60+int(w[4]), t0, t1): flat.append(float(amt))
    return [0, 0, 0, flat[0]] if len(set(flat)) == 1 else None

def daysfirst(l):   # "Per half hour: $15 (Mon - Fri)" -> "Mon - Fri: Per half hour: $15": everywhere else the days stand before their price
    m = DAY.search(l)
    if not m or not 0 <= l.find("$") < m.start() or "$" in l[m.start():]: return l
    return l[m.start():].strip(" )") + ": " + l[:m.start()].rstrip(" (")

def rates(t, day="h", t0=1170, t1=1350):
    t = "\n".join(daysfirst(l) for l in shown(t).split("\n")); out = {}
    if "$" not in t: return out
    t = "\n".join(l for l in t.split("\n") if not re.search(r"share-use|sharing-use|spaces are limited", l, re.I))   # notes, not prices
    # style 1: "$20 per hour (private car)", one line each
    tail = [(m, l) for l in t.split("\n") for m in [re.search(r"\$[^\n]*?\(((?:[^()]|\([^()]*\))+)\)\s*$", l)] if m and VR.search(m.group(1)) and not re.search("quarterly|monthly|^\\$\\s*\\d{3,}\\s*\\(", l, re.I)]
    if len(tail) >= 2:
        by = {}
        for m, l in tail:
            for v in VR.finditer(m.group(1)): by.setdefault(v.lastgroup, []).append(l[:m.start(1)-1])
        for k, ls in by.items():
            r = pick("\n".join(ls), day, t0, t1)
            if r and k != "X": out[k] = r
        return out
    # style 2: a line "Hourly Parking", then one line per vehicle with its price
    m = re.search(r"^Hourly Parking\n((?:[^\n$]+\$\s*\d+(?:\.\d+)?\s*(?:\n|$))+)", t, re.I)
    if m:
        for l in m.group(1).strip().split("\n"):
            for v in VR.finditer(l):
                if v.lastgroup != "X": a = float(re.search(MONEY, l)[1]); out[v.lastgroup] = [a, a, 0, 0]
        return out
    # style 2b: "Hourly - PC $16 MC $5 LGV $23"
    m = re.search(r"\bHourly\s*[-:]\s*((?:(?:PC|MC|LGV|HGV)\s*\$\s*\d+(?:\.\d+)?[\s,]*)+)", t)
    if m:
        for k, a in re.findall(r"(PC|MC|LGV|HGV)\s*\$\s*(\d+(?:\.\d+)?)", m.group(1)): out[{"PC": "P", "MC": "M", "LGV": "L", "HGV": "H"}[k]] = [float(a), float(a), 0, 0]
        return out
    # style 3: headings; a run of vehicles with only / , & and between them is one heading
    hs = []
    for m in VR.finditer(t):
        if re.search(r"height|limit|applicable", t[max(0, m.start()-30):m.start()].split("\n")[-1], re.I): continue
        if hs and re.fullmatch(r"[\s/,&*()\-]*(?:and|or)?[\s/,&*()\-]*", t[hs[-1][1]:m.start()], re.I): hs[-1][1] = m.end(); hs[-1][2].add(m.lastgroup)
        else: hs.append([m.start(), m.end(), {m.lastgroup}])
    if not hs: r = pick(t, day, t0, t1); return {"P": r} if r else {}
    # "Mon to Fri 07:00-23:00: Private Car $14 ... Motorcycle $5": the day comes before the vehicles, so each one takes the last day (and hours) named above it
    lead = t[:hs[0][0]]; d = list(DAY.finditer(lead)); dayfirst = bool(d) and "$" not in lead[d[-1].start():]; seg = {}
    if not dayfirst and "$" in lead: seg["P"] = [lead]   # prices before any vehicle is named: the general ones
    for i, (a, b, ks) in enumerate(hs):
        body = t[b:hs[i+1][0] if i+1 < len(hs) else len(t)]
        if dayfirst:
            d = list(DAY.finditer(t[:a]))[-1]; head = t[d.start():a]; w = WIN.search(head)
            body = d.group(0) + (" " + w.group(0) if w else "") + "\n" + body
        for k in ks: seg.setdefault(k, []).append(body)
    for k, bs in seg.items():
        if k == "X": continue
        r = pick("\n".join(bs), day, t0, t1)
        if r: out[k] = r
    return out

def table(t):
    out = {}
    if "$" not in shown(t): return out
    week = {d: [rates(t, d, k*30, k*30+30) for k in range(48)] for d in "wfsh"}
    for v in "PMLHC":
        rows = {}
        for d in "wfsh":
            runs = []
            for k, r in enumerate(week[d]):
                r = r.get(v)
                if r is None: continue
                r = [int(x) if x == int(x) else x for x in r]
                if runs and runs[-1][1] == k and runs[-1][2:] == r: runs[-1][1] = k+1
                else: runs.append([k, k+1, *r])
            if runs: rows.setdefault(repr(runs), [d, runs])[0] += d if d not in rows[repr(runs)][0] else ""
        if rows: out[v] = list(rows.values())
    return out
