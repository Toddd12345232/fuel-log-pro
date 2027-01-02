"""What parking costs in Taiwan, in the many ways the cities write it.
read(text) → {"C": x, "M": x, "month": True} for cars and motorcycles; x is "free", or the app's form:
  {"b": [[days, from, to, price, minutes], ...], "m": [[most, hours or 0 for "that day", days, from, to], ...], "l": least minutes, "d": 1 = a new day starts a new visit,
   "f": price for one visit, paid again each day, or [[days, price], ...]}
A vehicle that isn't there: nothing said about it. "?" when a price is written for it but not every part is understood: the app then shows the words themselves. "month": a monthly price is mentioned."""
import re
Z = str.maketrans("０１２３４５６７８９：～〜－–—／（）＄．％﹕∼", "0123456789:~~---/()$.%:~")
CN = {"一": 1, "二": 2, "兩": 2, "三": 3, "四": 4, "五": 5, "六": 6, "八": 8, "十": 10, "十二": 12, "三十": 30, "六十": 60, "二十四": 24}
D1 = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "日": 7, "天": 7}
def days(a, b):   # 週一至週五 → the app's kinds of day: w Monday to Thursday, f Friday, s Saturday, h Sunday and holidays
    s = set(range(D1[a], D1[b] + 1)) if D1[a] <= D1[b] else set()
    if s & {1, 2, 3, 4} and not {1, 2, 3, 4} <= s or not s: return None
    return "".join(k for k, n in (("w", 1), ("f", 5), ("s", 6), ("h", 7)) if n in s)
def clean(t):
    s = str(t or "").translate(Z); s = re.sub(r"(?<=\d),(?=\d{3}(?!\d))", "", s)
    s = re.sub(r"NT\$|新[臺台]幣|TWD", "", s); s = re.sub(r"元整", "元", s); s = re.sub(r"\$\s*(\d+)(?!\s*元)", r"\1元", s).replace("$", "")
    s = re.sub(r"[一二兩三四五六八十]+(?=\s*(?:個)?(?:小時|分鐘))", lambda m: str(CN.get(m[0], m[0])), s)
    BIG = r"(?:大型重型機(?:器腳踏)?車|大型重機(?:車)?|大重機|重型機車|黃牌(?:、|及)?紅牌機車|紅黃牌(?:機車)?|重機)"   # they pay and park as cars
    s = re.sub(r"(?:、|及|與|和|暨|含|/)\s*" + BIG, "", s); s = re.sub(BIG, " 重機 ", s)
    s = re.sub(r"(?:停車)?未滿\s*1?\s*小時(?:者)?[,，]?\s*(?:均)?以\s*1?\s*小時計(?:算|費|收|價)*[,，]?\s*(?:停車)?(?:逾|超過)\s*1?\s*小時(?:以上)?者?[,，]?\s*(?:其)?(?:未滿|不滿)\s*(?:半\s*小時|30\s*分鐘?)(?:者)?[,，]?\s*以\s*(?:半\s*小時|30\s*分鐘?)計(?:算|費|收|價)*", "§", s)
    s = re.sub(r"\(含\)|\((?:含|及|與|以凌晨|以\d|逾|限|不含|僅)(?![^()]*(?:最高|上限|另))[^()]*\)", "", s)
    return re.sub(r"[ \t\u3000]+", " ", s)
NOVEH = r"(?:(?!汽車|機車|小型車|小客車|平日|假日|週|周|星期|計時|計次)[^,，、。;；:：\n元\d()])"
FREE15 = re.compile(NOVEH + r"{0,10}\d+\s*(?:分鐘|分|小時)(?:內|以內|以下)?" + NOVEH + r"{0,8}免" + NOVEH + r"{0,10}")
# an hour or more free for everybody: not in the app's form, so the words are shown
HOURFREE = re.compile(r"(?:前|首|第)\s*\d+\s*小時(?:內|以內)?(?![^,，。;；]{0,6}分)[^,，。;；元]{0,6}免")
SOME = re.compile(r"身心障礙|身障|殘障|消費|會員|里民|洽公|看診|憑|持|住戶|折抵|電動|充電|保管|大型車|大客車|識別")
AGAIN = re.compile(r"(?:逾|超過|每)\s*(\d+)\s*小?時(?:者)?(或跨日|或隔日)?(?:者)?[,，]?(?:則)?(?:須|需)?(?:另|再)[計次收]")   # a visit of more than 6 hours is paid again
TOK = re.compile("|".join([
  r"(?P<stop>[。;；\n])",
  r"(?P<skip>(?:重機|大車|身障|身心障礙|孕婦|婦幼|里民|住戶|會員|學生|員工|教職|洽公|看診|病患|消費|持[^,，。;；]{0,12}(?:證|卡|票)|電動|充電|綠能|每度|違規|拖吊|保管|遺失|補發|押金|保證金|逾期|大型車|大客車|遊覽車|大貨車|聯結車|拖車|自行車|腳踏車|微型|共享|計程車|貨車|巴士|中型巴士))",
  r"(?P<month>月租|月票|月繳|季租|季票|季繳|半年租|半年票|半年繳|年租|年票|年繳|雙月票|週票|週租|全票|計月|包月|長期|定期|承租|日租|夜租|日間票|夜間票|月卡|一個月|每月|每季|每年)",
  r"(?P<moto>(?:普通|輕型|一般)?機\s*車|摩托車)", r"(?P<car>小型車|小客車|自小客車?|汽\s*車|小車|轎車|四輪)",
  r"(?P<span>(?:週|周|星期|禮拜)([一二三四五六日天])\s*(?:至|到|~|-)\s*(?:週|周|星期|禮拜)?([一二三四五六日天]))",
  r"(?P<one>(?:週|周|星期|禮拜)([一二三四五]))", r"(?P<all>(?:每日|每天)(?=\s*\(\s*\d))", r"(?P<wd>平常日|平日|上班日|非假日)", r"(?P<we>(?:週|周|星期)六?(?:、|及|,|和)?(?:週|周|星期)?[六日](?:、|及|和)?(?:日|週日|周日|星期日)?|例假日|週末|周末|(?:國定)?假日|六日|連續假期|特殊節日|(?:政府行政機關放假之)?紀念日|民俗節日|國定例假日)",
  r"(?P<hrs>\(?\s*(\d{1,2})(?::?(\d\d))?\s*(?:時|點)?\s*(?:至|到|~|-)\s*(?:隔日|翌日|次日|凌晨)?\s*(\d{1,2})(?:(?::|時|點)?(\d\d)分?)?\s*(?:時|點)?\s*\)?(?!\s*(?:元|\d|小時|分)))",
  r"(?P<cap>(?:(?P<capn>\d+)\s*小時內?|每\s*(?P<capq>\d+)\s*時)?(?:當日|每日|單日|當天|每天|全日|全天|日)?[^,，。;；\d]{0,16}(?:最高|上限|最多|封頂)[^,，。;；\d]{0,12}(?P<capp>\d+)\s*元?(?:\s*/?\s*(?:次|日|天|(?P<capm>\d+)\s*小時))?(?:\s*\(\s*(?P<capk>\d+)\s*小時內?\))?(?P<rate>\s*/\s*(?:半\s*)?(?:小?時|\d+\s*分))?)",
  r"(?P<per>每\s*(?P<pn>\d+)?\s*(?P<pu>半\s*小?時|小時|時|分鐘|分|次)\s*(?:臨停)?(?:收費|計收|收|為|:|,|/)?\s*(?P<pp>\d+(?:\.\d+)?)\s*元)",
  r"(?P<pre>(?P<en>\d+)\s*(?P<eu>小時|分鐘|分)\s*(?:(?:為)?[一1]次(?:收費)?|/次|/|為|收費|:|計)?\s*(?P<ep>\d+(?:\.\d+)?)\s*元)",
  r"(?P<pri>(?P<qp>\d+(?:\.\d+)?)\s*(?:元\s*/?|/)\s*(?:每|1(?!\d))?\s*(?P<qn>(?<=[/每])\s*\d+|\b\d+)?\s*(?P<qu>半\s*小?時|小時|時|HR|H|hr|h|分鐘|分|次|日|天|月|季|年))",
  r"(?P<half>(?:以|全程)\s*半\s*小?時\s*(?:計|為)|(?:每)?30\s*分鐘計(?:費|算|價)|半\s*小時計(?:費|算))", r"(?P<both>§)", r"(?P<h>計時)", r"(?P<now>臨時停車|臨停)", r"(?P<v>計次|按次|一次|單次)",
  r"(?P<free>免費|未收費|不收費|免收費|未收取)", r"(?P<bare>(?P<bp>\d+(?:\.\d+)?)\s*元)"]), re.I)

def read(text):
    s = clean(text); free = any(HOURFREE.search(q) and not SOME.search(q) for q in re.split(r"[。;；]|\n(?=\s*[\d(汽機小大平假計一二三])", s)); s = FREE15.sub(" ", s); out = {}; bad = set(); month = bool(re.search(r"月租|月票|月繳|計月|包月|元\s*/?\s*月|每月", s))
    who, kind, ds, hr, skip, mon = "C", "", "", None, False, False; half = {"C": False, "M": False}; first = {"C": False, "M": False}; said = set(); told = set(); gift = False; last = None; fresh = False
    deep = lambda i: sum(c in "(【[" for c in s[:i]) > sum(c in ")】]" for c in s[:i])   # inside brackets
    def o(): return out.setdefault(who, {"b": [], "m": [], "v": []})
    def day(new, m):   # 週五至週日及假日: one after the other belong together; in brackets: says it more exactly
        nonlocal ds, fresh, dayend
        ds = ("!" if "!" in ds + new else "".join(k for k in "wfsh" if k in ds or k in new)) if fresh and re.fullmatch(r"[\s、,，及和與&或~\-至到暨]*(?:政府)?(?:行政機關)?(?:放假之|放假)?(?:國定|例|民俗|連續)?", s[dayend:m.start()]) else new; fresh = True; dayend = m.end()
    dayend = 0
    def price(p, n, u):
        nonlocal hr, last, fresh
        fresh = False; last = None
        if re.sub(r"\s", "", u) in ("月", "季", "年"): return   # its hours are a ticket's, not the price's
        last = who
        if ds == "!": bad.add(who); return
        u = re.sub(r"\s", "", u).lower(); p = float(p); p = int(p) if p == int(p) else p; n = int(n) if n else 1
        if u in ("日", "天"): bad.add(who) if n > 1 else o()["v"].append([ds or "wfsh", p]); return
        if u == "次": o()["v"].append([ds or "wfsh", p]); return
        m = 30 if u.startswith("半") else n if u.startswith("分") else n * 60
        o()["b"].append([ds or "wfsh", *(hr or (0, 1440)), p, m]); hr = None
    read_ = []
    for m in TOK.finditer(s):
        read_.append(m.span())
        k = next(g for g in ("stop", "skip", "month", "moto", "car", "span", "one", "all", "wd", "we", "hrs", "cap", "per", "pre", "pri", "half", "both", "h", "now", "v", "free", "bare") if m[g])
        if k == "stop":
            last = None; skip = mon = False
            if not deep(m.start()) or m[0] in "。\n": kind, ds, hr = "", "", None; told = set(); gift = False; fresh = False
            continue
        if k == "skip": skip = True; continue
        if k == "month": mon = True; continue
        if k in ("moto", "car"):
            who = "M" if k == "moto" else "C"; said.add(who); told.add(who); skip = False; ds = ""; hr = None; mon = mon and not re.match(r"\s*(?:計時|計次|臨停|:?\s*\d+\s*元\s*/\s*(?:時|次|小時|半))", s[m.end():])
            if gift: out.setdefault(who, {"b": [], "m": [], "v": []})["free"] = True
            continue
        if k in ("h", "v"): kind = k; mon = False; continue
        if k == "now": kind = ""; mon = False; continue
        if k in ("half", "both"):   # said once for every vehicle in the sentence
            for w in (told | set(out) if "全程" in s[max(0, m.start() - 3):m.end()] else told) or {who}: half[w] = True; first[w] = first[w] or k == "both"
            continue
        if skip or mon:
            if k == "free" or k in ("per", "pre", "pri", "bare", "cap") : pass
            if k in ("per", "pri") and not skip and re.search("時|次|分", m["pu"] or m["qu"] or "") : mon = False   # "月租…，計時 30元/時" without a word between
            else: continue
        if k == "span": day(days(*re.findall("[一二三四五六日天]", m[0].replace("星期", "").replace("週", "").replace("周", "").replace("禮拜", ""))[:2]) or "!", m)
        elif k == "one": day("f" if "五" in m[0] else "!", m)   # one day between Monday and Thursday: no such kind of day
        elif k == "all": ds = "wfsh"   # 每日(22-08)10元
        elif k == "wd": day("wf", m)
        elif k == "we": day("h" if re.fullmatch(r"(?:週|周|星期)[日天]", m[0]) else "s" if re.fullmatch(r"(?:週|周|星期)六", m[0]) else "sh", m)
        elif k == "hrs":
            g = re.findall(r"(\d{1,2})(?:(?::|時|點)?(\d\d))?", m["hrs"]); a, b = [int(x) * 60 + int(y or 0) + (y == "59") for x, y in g[:2]] if len(g) >= 2 else (0, 0)
            if not (0 <= a < 1440 and 0 < b <= 1440): continue
            l = out.get(who, {}).get("b") if last == who else None   # written after its price, in the same sentence: 30元/時(08-20)
            if l and m["hrs"].lstrip().startswith("(") and l[-1][1:3] == [0, 1440]: l[-1][1:3] = [a, b]
            else: hr = (a, b)
        elif k == "cap":
            if m["rate"] or ds == "!": bad.add(who); continue   # 上限50元/小時 is no price a day
            x = o(); own = fresh or deep(m.start()) or not last; x["m"].append([int(m["capp"]), int(m["capn"] or m["capq"] or m["capm"] or m["capk"] or 0), ds or "wfsh", 0, 1440]); x["end"] = None if own else len(x["b"])
        elif k == "per": price(m["pp"], m["pn"], m["pu"])
        elif k == "pre": price(m["ep"], m["en"], m["eu"])
        elif k == "pri": price(m["qp"], m["qn"], m["qu"])
        elif k == "bare": (price(m["bp"], 1, "次" if kind == "v" else "時") if kind else bad.add(who))
        elif k == "free" and re.match(r"\s*(?:停車)?\s*:", s[m.end():]): gift = True   # 免費停車：機車
        elif k == "free": out.setdefault(who, {"b": [], "m": [], "v": []})["free"] = True
    res = {}
    for m in re.finditer(r"\d+(?:\.\d+)?\s*元", s):   # an amount nobody read
        if not any(a <= m.start() < b for a, b in read_): bad |= set(out)
    a = AGAIN.search(s)
    for w, x in out.items():
        if x.get("end") == len(x["b"]) and len(x["m"]) == 1 and x["m"][0][2] != "wfsh" and {r[0] for r in x["b"]} - {x["m"][0][2]}: x["m"][0][2] = "wfsh"   # said once at the end, after the prices of different days
        if x["v"] and not x["b"] and a and len([1 for q in out.values() if q["v"]]) == 1: x["b"] = [[d, 0, 1440, p, int(a[1]) * 60] for d, p in x["v"]]; x["v"] = []; x["d"] = bool(a[2])
        if free: bad.add(w)
        if x.get("free") and not x["b"] and not x["v"]: res[w] = "free"; continue
        res[w] = "?" if w in bad or x.get("free") else shape(x, half[w], first[w])
    for w in bad: res[w] = "?"
    if month: res["month"] = True
    if said: res["said"] = True
    return res

def shape(x, half, first):   # → the app's form, or "?" when it can't be right
    b, seen = [], {}
    for d, a, z, p, n in x["b"]:
        if half and n == 60: p, n = p / 2, 30
        if not (5 <= p * (1 if n >= 30 else 2) <= 500 and 10 <= n <= 1440 and p / n * 60 <= 400): return "?"   # more than NT$400 an hour: a slip of the pen, or a day's price
        k = (d, a, z)
        if k in seen:   # the same price said twice (20元/半小時, 40元/時); otherwise which one?
            q = seen[k]
            if q[0] / q[1] != p / n: return "?"
            if n < q[1]: q[0], q[1] = p, n
            continue
        seen[k] = q = [p, n]; b.append([d, a, z, q])
    b = [[d, a, z, int(q[0]) if q[0] == int(q[0]) else q[0], q[1]] for d, a, z, q in b]
    at = lambda r: set(range(r[1], r[2], 30)) if r[1] < r[2] else set(range(r[1], 1440, 30)) | set(range(0, r[2], 30))
    for i, r in enumerate(b):   # two prices at the same moment: "every day" and "holidays"
        for t in b[i + 1:]:
            if set(r[0]) & set(t[0]) and at(r) & at(t): return "?"
    v = {}
    for d, p in x["v"]:
        if v.get(d, p) != p or not 5 <= p <= 2000: return "?"
        v[d] = p
    if v and b: return "?"   # by the hour or for a visit? depends on something else
    if v: return {"f": v["wfsh"]} if list(v) == ["wfsh"] else {"f": [[d, p] for d, p in v.items()]} if sorted("".join(v)) == sorted("wfsh") else "?"
    if not b: return "?"
    m = []
    for c in x["m"]:
        if c not in m: m.append(c)
    if any(not 20 <= c[0] <= 3000 for c in m) or len({(c[1], c[2]) for c in m}) < len(m): return "?"
    return {"b": b, **({"m": m} if m else {}), **({"l": 60} if first and all(r[4] < 60 for r in b) else {}), **({"d": 1} if x.get("d") else {})}
