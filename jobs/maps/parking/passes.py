"""Reads day, night and 24-hour parking prices out of a Hong Kong car park's own text (see rates.py for the hourly ones).

passes(text) -> {vehicle: [[kind, price, "HH:MM" from or "", "HH:MM" to or "", days]]}   kind: d day, n night, a whole day (24 hours)
days: "" every day or not told, "wd" Monday to Friday, "we" Saturday, Sunday and public holidays, "ms" Monday to Saturday, "su" Sunday and public holidays,
"mt" Monday to Thursday, "fr" Friday, "fs" Friday to Sunday and public holidays, "?" the text doesn't say clearly which days.
Strict: "Day Park ... $9 / half hour" is an hourly price, not a pass, and is left out; so is anything in between.
"""
import re
from rates import clean, VR, WIN
TOK = re.compile(r"(?P<mt>mon\w*\s*(?:-|to)\s*thu\w*)|(?P<fs>fri\w*\s*(?:-|to)\s*(?:sun\w*|sat\w*\s*,\s*sun\w*)(?:[^$\n:]{0,14}(?:public holidays?|\bPH\b))?)|(?P<ms>mon\w*\s*(?:-|to)\s*sat\w*(?!\s*,?\s*(?:&|and|,)?\s*sun))|(?P<wd>mon\w*\s*(?:-|to)\s*fri\w*(?!\s*,\s*sat))|(?P<all>mon\w*\s*(?:-|to)\s*(?:to\s*)?sun\w*(?:[^$\n]{0,6}public holidays?)?|everyday|daily\s*(?=\())"
    r"|(?P<we>sat\w*\.?\s*(?:,|to|-|&|and|\s)\s*sun\w*(?:[^$\n:]{0,14}(?:public holidays?|\bPH\b))?)|(?P<su>sun\w*\s*(?:,|&|and|/|to)\s*public holidays?)|(?P<fr>\bfri(?:day)?\s*(?=\())"
    r"|(?P<full>(?:24[\s-]*(?:hours?|hrs?|h)\s*(?:park\w*|pass|ticket)|all day park\w*|daily\s*:))|(?P<night>(?:over)?night\s*(?:park\w*|pass|rate)|overnight)|(?P<day>(?:day\s*(?:park\w*|pass)|daily park\w*))"
    r"|(?P<off>hourly|month\w*|quarter\w*|per hours?|long-term|annual|yearly|early bird|concession|discount|reserved)"
    r"|(?P<win>\(?\d{1,2}:?\d{2}\s*(?:-|to|–)\s*:?\d{1,2}:?\d{2}\)?)|(?P<money>(?:HK)?\$\s*(?P<amt>\d[\d,]*(?:\.\d+)?)(?P<unit>[ ]*(?:/|per|each|an)?[ ]*(?:/|\()?[ ]*(?:half|hour|hr|h\b|30|15|month|quarter|1/2|per month)\w*)?)|(?P<nl>\n)", re.I)

def passes(text):
    t = clean(text); out = {}
    if "$" not in t: return out
    # vehicles named after the price in brackets ("$32 (motorcycles)") belong to that price; otherwise the last heading counts
    tail = {}
    for m in re.finditer(r"\$[^\n$]*?\(([^()\d]*)\)[ ]*(?=\n|$)", t):
        ks = {v.lastgroup for v in VR.finditer(m.group(1))}
        if ks: tail[m.start()] = ks
    ev = sorted([(m.start(), m.end(), "veh", m) for m in VR.finditer(t)] + [(m.start(), m.end(), "other", m) for m in re.finditer(r"(?<!light )(?<!medium )(?<!heavy )(?<!medium/heavy )\bgoods vehicles?|\blorry|\blorries", t, re.I)] + [(m.start(), m.end(), m.lastgroup if m.lastgroup not in ("amt", "unit") else "money", m) for m in TOK.finditer(t)], key=lambda e: (e[0], -e[1]))
    veh = set(); end = -9; days = ""; kind = ""; win = None; dayat = kindat = -1; last = 0; done = 0; named = False
    for a, b, k, m in ev:
        if a < done: continue
        done = b
        if k == "veh":
            if re.search(r"height|limit", t[max(0, a-30):a].split("\n")[-1], re.I): continue
            if veh and re.fullmatch(r"[ /,&*()\-]*(?:and|or)?[ /,&*()\-]*", t[end:a], re.I): veh.add(m.lastgroup)
            elif not re.match(r"[^\n$]*\)", t[b:b+30]) or not re.search(r"\$[^\n]*\($", t[:a].split("\n")[-1][-30:]):
                same = "\n" not in t[last:a] or kind and "$" in t[last:a+90].split("\n")[0]   # one price line per vehicle under "Day Parking"
                veh = {m.lastgroup}; named = True
                if not re.match(r"[\w\s/&,*]*?:?\s*\$", t[b:b+40]): kind = ""; days = "" if "\n" in t[last:a] else days
            end = b
        elif k == "other": veh = veh | {"X"} if veh and re.fullmatch(r"[ /,&]*(?:and|or)?[ /,&]*", t[end:a], re.I) else {"X"}; end = b
        elif k in ("ms", "wd", "all", "we", "su", "mt", "fr", "fs"): days = "" if k == "all" else k; dayat = a; win = win if win and kind and win[2] > kindat else None
        elif k in ("night", "day", "full"): kind = {"night": "n", "day": "d", "full": "a"}[k]; win = win if win and win[2] >= last and "\n" not in t[win[2]:a] else None; kindat = a
        elif k == "nl":
            if tail: days = ""   # the Transport Department's own car parks: every line stands alone
        elif k == "off": kind = ""
        elif k == "win": w = WIN.search(m.group(0)); win = (f"{int(w[1]):02}:{w[2]}", f"{int(w[3]):02}:{w[4]}", b)
        elif k == "money" or m.group("money"):
            if kind and not m.group("unit"):
                p = float(m.group("amt").replace(",", "")); w = win; q = re.match(r"[ ]*\(?[ ]*" + WIN.pattern, t[b:b+20])
                if q: w = (f"{int(q[1]):02}:{q[2]}", f"{int(q[3]):02}:{q[4]}", b)
                for v in tail.get(a, veh or {"P"}):
                    if v != "X" and 3 <= p <= 900: out.setdefault(v, []).append([kind, p, w[0] if w else "", w[1] if w else "", days, dayat > kindat])
            last = b
    for v in out:
        only = all(y[4] in ("we", "su", "fs") for y in out[v])
        for x in out[v]:   # "Sat, Sun $26 an hour, Night Park $80", and nothing for the other days: every day, or only then?
            if x[4] in ("we", "su", "fs") and not x[5] and only: x[4] = "?"
        out[v] = [x[:5] for x in out[v]]; u = []; [u.append(x) for x in out[v] if x not in u]
        # the same kind, days and hours with two prices: can't tell which
        out[v] = [x for x in u if sum(y[0] == x[0] and y[2:] == x[2:] for y in u) == 1]
    return {v: x for v, x in out.items() if x}
