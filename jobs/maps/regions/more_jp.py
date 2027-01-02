"""Joins the places from read_overture.py with OpenStreetMap's for build_jp.py: the companies' own lists first, nothing twice, closed ones out."""
import collections, re, unicodedata
C = collections.Counter
PREF = "北海道 青森県 岩手県 宮城県 秋田県 山形県 福島県 茨城県 栃木県 群馬県 埼玉県 千葉県 東京都 神奈川県 新潟県 富山県 石川県 福井県 山梨県 長野県 岐阜県 静岡県 愛知県 三重県 滋賀県 京都府 大阪府 兵庫県 奈良県 和歌山県 鳥取県 島根県 岡山県 広島県 山口県 徳島県 香川県 愛媛県 高知県 福岡県 佐賀県 長崎県 熊本県 大分県 宮崎県 鹿児島県 沖縄県".split()
def prefecture(a): return next((i + 1 for i, p in enumerate(PREF) if p in (a or "")[:12]), 0)
def nfkc(s): return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", s or "")).strip()
def close(grid, p, d, ok=lambda x: True):   # all of them within d km, the nearest first
    a, b = int(p[0] * 200), int(p[1] * 200)
    return sorted(((grid.km(p, q), x) for i in (-1, 0, 1) for j in (-1, 0, 1) for q, x in grid.g[(a + i, b + j)] if grid.km(p, q) <= d and ok(x)), key=lambda z: z[0])
def pairs(A, B, d, same, grid):   # one to one, the nearest pair first
    l = sorted((k, i, j) for i, a in enumerate(A) for k, j in close(grid, a["at"], d, lambda j: same(a, B[j]))); ua, ub = {}, {}
    for k, i, j in l:
        if i not in ua and j not in ub: ua[i] = j; ub[j] = i
    return ua, ub

FUEL = re.compile(r"石油|\bss\b|ss$|ＳＳ|給油|ガソリン|サービスステーション|service station|油店|油業|オイル|\boil\b|gas station|スタンド", re.I)
NOFUEL = re.compile(r"車検|タイヤ|オートガス|lpg|lpガス|プロパン|ガス$|ガス\(|水素|灯油配|本社|本部|営業所|事務所|オートバックス|イエローハット|レンタ|コーティング|洗車|カーウォッシュ|ローソン|セブン|イレブン|ファミリーマート|ミニストップ|配送|油槽所|製油所|充電|自工|自動車|モータース|整備|板金|板橋交通|エコスタンド|天然ガス|駐屯地|基地|運送|漁協|漁業|マリーナ|跡|閉店|休業|廃業|工場|倉庫|販売\(?株|グループ|ガスステーション|cng|給油機|トイレ|iqos|ドコモ|サロン|クリーニング|駐車場", re.I)

def fuel(st, rows, B):   # st: the builder's stations, changed in place. B: the builder (its names and its distance)
    n0 = len(st); left = C(); at = lambda s: (s[1] / 1e5, s[2] / 1e5); BR = {"ENEOS": 0, "apollostation": 1, "コスモ": 2}
    off = []; seen = B.Near()
    for k, s, n, br, la, lo, c, up, ad in rows:
        if k != "fuel" or s != "AllThePlaces": continue
        b = BR.get(br, 11 if "コストコ" in (br or "") or "Costco" in (br or "") else B.brand({"brand": br, "name": n}))
        if close(seen, (la, lo), .03, lambda x: x == b): left["a company's list has it twice"] += 1; continue
        seen.add((la, lo), b); off.append({"b": b, "at": (la, lo), "p": prefecture(nfkc(ad))})
    grid = B.Near(); [grid.add(at(s), i) for i, s in enumerate(st)]
    ua, ub = pairs(off, st, .3, lambda a, s: s[0] == a["b"], grid); moved = 0; new = []
    for i, a in enumerate(off):
        if i in ua: continue
        x = next((j for d, j in close(grid, a["at"], .08) if j not in ub and (d <= .04 or st[j][0] == B.OTHER)), None)
        if x is not None:   # the same place: another company's sign now, or nobody had written which
            ub[x] = i
            if st[x][0] in (0, 1, 2, B.OTHER): moved += 1; st[x][0] = a["b"]
            continue
        new.append([a["b"], round(a["at"][0] * 1e5), round(a["at"][1] * 1e5), a["p"], "", "", 0, ""])
    st += new; grid = B.Near(); [grid.add(at(s), i) for i, s in enumerate(st)]; names = collections.defaultdict(list); named = added = 0; by = C()
    key = lambda n: re.sub(r"[\s・()（）「」\-_/.,]|株式会社|有限会社|合同会社|合資会社|㈱|㈲|給油所|サービスステーション|ss|セルフ|self", "", nfkc(n).lower())
    for s in st:
        if s[4]: names[key(s[4])].append(at(s))
    order = {"Foursquare": 0, "meta": 1, "Microsoft": 2, "Uberall": 3}
    for k, s, n, br, la, lo, c, up, ad in sorted((r for r in rows if r[0] == "fuel" and r[1] != "AllThePlaces"), key=lambda r: (order.get(r[1], 9), [-ord(x) for x in r[7]])):
        n = nfkc(n); b = B.brand({"name": n}); p = (la, lo)
        if NOFUEL.search(n) or b == B.OTHER and not FUEL.search(n): left["not a petrol station, or can't tell"] += 1; continue
        nm = re.sub(r"^(株式会社|有限会社|\(株\)|\(有\)|合資会社|合同会社)\s*|\s*(株式会社|有限会社|\(株\)|\(有\))$|\(ENEOSモビリニア\)", "", n).strip(); ja = B.extra(nm); ja = "" if not B.JAP.search(ja) else ja
        x = close(grid, p, .15) or (b != B.OTHER and close(grid, p, .45, lambda j: st[j][0] == b)) or []
        if x:
            j = x[0][1]; t = st[j]
            if not t[4] and ja and (t[0] == b or b == B.OTHER and x[0][0] < .06): t[4] = B.cut(ja, 40); named += 1; names[key(ja)].append(at(t))
            left["already there"] += 1; continue
        if key(nm) and any(B.km(p, q) < 3 for q in names[key(nm)] + names[key(ja)]): left["already there"] += 1; continue
        if b in (1, 2): left["not in the company's own list any more"] += 1; continue
        if up < ("2026-01" if s != "Microsoft" else "2025-09"): left["not updated for a year"] += 1; continue
        if b == B.OTHER and not ja: ja = nm if B.JAP.search(nm) else ""
        t = [b, round(la * 1e5), round(lo * 1e5), 0, B.cut(ja, 40), "" if B.JAP.search(nm) else B.cut(nm, 48), 1 if re.search("セルフ|self", nm, re.I) else 0, ""]
        grid.add(p, len(st)); st.append(t); names[key(nm)].append(p); added += 1; by[s] += 1
    print("  OpenStreetMap", n0, "+ the companies' own lists", len(new), "+ others", added, dict(by), "=", len(st), "| another sign now", moved, "names filled in", named); print("  not added", dict(left))

OPS = {"三井のリパーク": "三井のリパーク", "Navi Park": "ナビパーク", "スペース24": "スペース24", "TOBU PARK": "TOBU PARK", "NTTル・パルク": "NTTル・パルク", "西武スマイルパーク": "西武スマイルパーク", "サイカパーキング": "サイカパーキング"}
OPRX = {"三井のリパーク": r"リパーク|repark|三井不動産リアルティ", "ナビパーク": r"ナビパーク|navi\s?park|スターツアメニティー", "スペース24": r"スペース24|チケパ|ショウワパーク", "TOBU PARK": r"tobu|東武", "NTTル・パルク": r"ル・?パルク|le\s?parc", "西武スマイルパーク": r"スマイルパーク", "サイカパーキング": r"サイカ"}
def park(cp, rows, B):   # cp: the builder's car parks [kind, lat, lng, name, English, who runs it, fee, rate, text, spaces, hours, height, public], changed in place
    n0 = len(cp); left = C(); at = lambda c: (c[1] / 1e5, c[2] / 1e5); off = collections.defaultdict(list); new = []
    for k, s, n, br, la, lo, c, up, ad in rows:
        if k not in ("park", "moto") or s != "AllThePlaces" or br not in OPS: continue
        o = OPS[br]; n = nfkc(n); n = re.sub(r"^(TOBU ?PARK|ナビパーク|三井のリパーク|サイカパーク|ル・パルク|スマイルパーク)\s*|【[^】]*】|\((?:バイク|[^)]*自動二輪[^)]*)\)", "", n).strip(); off[o].append({"at": (la, lo), "n": n, "ty": "M" if k == "moto" else "PL"})
    dead = set(); grid = B.Near(); [grid.add(at(c), i) for i, c in enumerate(cp)]; used = set(); by = C()
    for o, L in off.items():
        rx = re.compile(OPRX[o], re.I); ours = lambda a, c: (c[0] == "M") == (a["ty"] == "M") and bool(rx.search(c[5] + " " + c[3])); ua, ub = pairs(L, cp, .12, ours, grid); used |= set(ub)
        for i, a in enumerate(L):
            j = ua.get(i)
            if j is None: j = next((j for d, j in close(grid, a["at"], .015, lambda j: (cp[j][0] == "M") == (a["ty"] == "M") and j not in used)), None)
            if j is not None:
                used.add(j); c = cp[j]; c[3] = c[3] or B.cut(a["n"], 40); c[5] = c[5] or o; c[6] = c[6] or "y"; left["already there"] += 1; continue
            new.append([a["ty"], round(a["at"][0] * 1e5), round(a["at"][1] * 1e5), B.cut(a["n"], 40), "", o, "y", 0, "", 0, "?", 0, 0]); by[o] += 1
        if o == "三井のリパーク":   # the company's list is complete: what it doesn't have has closed, or is someone else's now
            g = B.Near(); [g.add(a["at"], 1) for a in L]; dead = {i for i, c in enumerate(cp) if i not in ub and rx.search(c[5] + " " + c[3]) and not close(g, at(c), .2)}
    cp[:] = [c for i, c in enumerate(cp) if i not in dead]; cp += new; grid = B.Near(); [grid.add(at(c), i) for i, c in enumerate(cp)]; pub = 0
    for k, s, n, br, la, lo, c, up, ad in rows:
        if k not in ("public", "moto") or s == "AllThePlaces": continue
        n = nfkc(n); ty = "M" if k == "moto" else "PL"
        if close(grid, (la, lo), .07, lambda j: (cp[j][0] == "M") == (ty == "M")) or any(nfkc(cp[j][3]) == n for d, j in close(grid, (la, lo), .45)): left["already there"] += 1; continue
        grid.add((la, lo), len(cp)); cp.append([ty, round(la * 1e5), round(lo * 1e5), B.cut(n, 40), "", "", "", 0, "", 0, "?", 0, 1 if B.PUBLIC.search(n) else 0]); pub += 1
    print("  OpenStreetMap and the cities", n0, "- closed", len(dead), "+ the companies' own lists", len(new), dict(by), "+ other public ones", pub, "=", len(cp), "| not added", dict(left))

def michi(cp, M, rows, stations, B):   # the roadside stations: a free car park day and night is what it takes to be one (land ministry)
    key = lambda n: re.sub(r"[\s・･()「」『』〜~\-‐－ー'\"’“”.,、&＆]", "", re.sub(r"\([^)]*\)|駐車場.*$|第.駐車場|パーキング.*$", "", nfkc(n).replace("道の駅", ""))).lower()
    near = B.Near(); [near.add((s[1] / 1e5, s[2] / 1e5), s[3]) for s in stations if s[3]]
    def pref(p):
        v = C(x for d, x in close(near, p, .45)[:3]); 
        if v: return {v.most_common(1)[0][0]}
        best = sorted((B.km(p, (s[1] / 1e5, s[2] / 1e5)), s[3]) for s in stations if s[3] and abs(s[1] / 1e5 - p[0]) < .25 and abs(s[2] / 1e5 - p[1]) < .3)[:6]; return {x for d, x in best}
    rank = lambda k: 0 if "parking" in k else 1 if "services" in k or "rest_area" in k else 2 if k else 3
    where = collections.defaultdict(list)
    for n, k, la, lo, en, fee in M["at"]: where[key(n)].append((rank(k), (la, lo), en, fee))
    for r in rows:
        if r[0] == "michi": where[key(r[2])].append((4, (r[4], r[5]), "", ""))
    keys = [k for k in where if k]; grid = B.Near(); [grid.add((c[1] / 1e5, c[2] / 1e5), i) for i, c in enumerate(cp)]; miss = []; got = merged = 0
    for p, n in M["names"]:
        k = key(n); pi = PREF.index(p) + 1 if p in PREF else 0; l = [x for x in where.get(k, []) if pi in pref(x[1])]
        if not l and len(k) > 2: l = [x for q in keys if len(q) > 2 and (k in q or q in k) for x in where[q] if pi in pref(x[1])]
        if not l and len(k) == 2: l = [x for q in keys if q.startswith(k) for x in where[q] if pi in pref(x[1])]
        if not l and len(k) > 4:   # written a little differently: four letters in a row the same, in the same prefecture
            l = [x for q in keys if any(k[i:i + 4] in q for i in range(len(k) - 3)) for x in where[q] if pi in pref(x[1])]
        if not l: miss.append(p + n); continue
        l.sort(key=lambda x: x[0]); _, q, en, fee = l[0]; got += 1; en = next((x[2] for x in l if x[2] and not B.JAP.search(x[2])), ""); name = "道の駅 " + nfkc(n)
        x = close(grid, q, .12, lambda j: cp[j][0] != "M" and not (cp[j][5] and cp[j][6] == "y"))
        if x: c = cp[x[0][1]]; c[3] = B.cut(name, 40); c[4] = c[4] or B.cut(en, 48); c[6] = c[6] or "n"; c[12] = 1; merged += 1; c[10] = "" if c[6] == "n" and c[10] == "?" else c[10]; continue
        grid.add(q, len(cp)); cp.append(["PL", round(q[0] * 1e5), round(q[1] * 1e5), B.cut(name, 40), B.cut(en, 48), "", "n", 0, "", 0, "", 0, 1])
    print("  roadside stations", got, "of", len(M["names"]), "(" + str(merged), "were there without saying so); not found", len(miss), miss)
