#!/usr/bin/env python3
"""Tests for read_tw_price.py and tw_fee.py: python3 -I tools/regions/test_read_tw.py"""
import datetime, json, os, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import read_tw_price as R, tw_fee as F
bad = n = 0
def ok(what, got, want):
    global bad, n; n += 1
    if got != want: bad += 1; print("WRONG", what, "\n   got ", got, "\n   want", want)
D = datetime.date; A = lambda **k: json.dumps({"PriceUpdate": "12月28日", "sPrice1": "31.2", "sPrice2": "32.7", "sPrice3": "34.7", "sPrice4": "32.7", "sPrice5": "29.9", "sPrice6": "16.3", **k}, ensure_ascii=False)
P = {"92": 31.2, "95": 32.7, "98": 34.7, "e3": 32.7, "d": 29.9}
ok("over New Year", R.parse(A(), D(2027, 1, 2)), {"from": "2026-12-28", "p": P}); ok("announced on Sunday", R.parse(A(PriceUpdate="1月4日"), D(2027, 1, 3))["from"], "2027-01-04")
for what, t in {"nothing": "", "a page": "<html>", "no date": A(PriceUpdate=""), "an old page": A(PriceUpdate="11月2日"), "a word": A(sPrice2="調整"), "too low": A(sPrice1="3.2"), "mixed up": A(sPrice1="34.7", sPrice3="31.2"), "30 February": A(PriceUpdate="2月30日")}.items(): ok(what, type(R.parse(t, D(2027, 1, 2))), str)
with tempfile.TemporaryDirectory() as d:
    f = d + "/p.json"; rd = lambda: json.load(open(f)); day = D(2027, 1, 2)
    ok("first", R.main(f, A(), day), 0); ok("kept", rd()["p"], P); ok("no week before", "was" in rd(), False); ok("again", R.main(f, A(), day), 0)
    ok("next week", R.main(f, A(PriceUpdate="1月4日", sPrice2="33.0"), D(2027, 1, 4)), 0); ok("was", rd()["was"], P); ok("now", rd()["p"]["95"], 33.0)
    ok("an older answer", R.main(f, A(), D(2027, 1, 4)), 1); ok("a jump", R.main(f, A(PriceUpdate="1月11日", sPrice1="38", sPrice2="39", sPrice3="41"), D(2027, 1, 11)), 1); ok("unchanged by both", rd()["from"], "2027-01-04")
b = lambda *l, **k: {"b": [list(x) for x in l], **k}; every = ("wfsh", 0, 1440)
for t, car, moto in [
  ("計時：小型車80元/時，停車全程以半小時計。月租：小型車全日6,000元/月。", b((*every, 40, 30)), None),
  ("計時：100元/時，停車未滿1小時以1小時計算，逾1小時以上，未滿半小時以半小時計算。月租：10,000元/月。", b((*every, 50, 30), l=60), None),
  ("計時：小型車20元/時，停車全程以半小時計；機車10元/時，當日單次停車最高收費上限20元/次，隔日另計。", b((*every, 10, 30)), b((*every, 10, 60), m=[[20, 0, "wfsh", 0, 1440]])),
  ("計時：小型車40元/時，停車全程以半小時計。計次：機車20元/次，隔日另計，以00時為基準。", b((*every, 20, 30)), {"f": 20}),
  ("小型車：計時 20元/時，停車全程以半小時計。機車：免費停車。", b((*every, 10, 30)), "free"), ("計時：小型車(含大型重型機車)20元/時，停車全程以半小時計。免費停車：機車。", b((*every, 10, 30)), "free"),
  ("計時：小型車(含大型重型機車)週一至週五20元/時，週六至週日及政府行政機關放假之紀念日、民俗節日30元/時，停車全程以半小時計。", b(("wf", 0, 1440, 10, 30), ("sh", 0, 1440, 15, 30)), None),
  ("小型車計時80元;小型車月租8000元;機車計時20元;", b((*every, 80, 60)), b((*every, 20, 60))), ("小型車計時30元;小型車計時40元;", "?", None), ("機車計次10元;機車月租200元;", None, {"f": 10}),
  ("小車計次(30元/6小時)", b((*every, 30, 360)), None), ("小車平日計時(15元/半小時)\n小車假日計時(20元/半小時)", b(("wf", 0, 1440, 15, 30), ("sh", 0, 1440, 20, 30)), None),
  ("平日每小時20元(當日收費上限120元)，假日每小時30元(當日最高上限200元) 身障前4小時免費", b(("wf", 0, 1440, 20, 60), ("sh", 0, 1440, 30, 60), m=[[120, 0, "wf", 0, 1440], [200, 0, "sh", 0, 1440]]), None),
  ("計時：小型車40元(0700-2130)、10元(2130-0700)，全程以半小時計。", b(("wfsh", 420, 1290, 20, 30), ("wfsh", 1290, 420, 5, 30)), None), ("1.計時收費：每半小時50元(當日連續停放最高上限500元)。2.月租收費：每月4,000元。", b((*every, 50, 30), m=[[500, 0, "wfsh", 0, 1440]]), None),
  ("未收費", "free", None), ("月租：小型車全日8,000元/月。", None, None), ("小型車40元/時，前30分鐘免費，當日最高200元", b((*every, 40, 60), m=[[200, 0, "wfsh", 0, 1440]]), None), ("汽車：15元/半小時或50元/次", "?", None),
  # 2 Jan 2027, every text of the seven lists gone through: what had been read wrongly
  ("計時：小型車週一至週四40元/時，週五至週日及政府行政機關放假之紀念日、民俗節日50元/時，停車全程以半小時計。", b(("w", 0, 1440, 20, 30), ("fsh", 0, 1440, 25, 30)), None),
  ("小車週一至週四計次(50元/6小時) 小車週五&假日計時(25元/半小時)", b(("w", 0, 1440, 50, 360), ("fsh", 0, 1440, 25, 30)), None), ("小型車：計時 週一~週四40元/時，週四、週六~週日50元/時", "?", None),
  ("計次收費：每次30元(離場再停、停車逾6小時或跨日則另計次收費，當日連續停放最高收費60元；持有身心障礙者專用停車位識別證，半價優惠)。", b((*every, 30, 360), m=[[60, 0, "wfsh", 0, 1440]], d=1), None),
  ("每次100元(每4小時另計次收費)。", b((*every, 100, 240)), None), ("計次收費，每6小時1次收費30元 大客車6小時一次60元", b((*every, 30, 360)), None), ("小型車每次30元(離場再停或跨日則另計次收費)。", {"f": 30}, None),
  ("1.汽車平日20元/時，每12時最高80元(可跨夜)，2.汽車假日30元/時", b(("wf", 0, 1440, 20, 60), ("sh", 0, 1440, 30, 60), m=[[80, 12, "wf", 0, 1440]]), None), ("1.汽車平日20元/時，平日前3小時免費、2.汽車假日30元/時", "?", None),
  ("計時：小型車30元/時，停車全程以半小時計，停車前3小時免費。", "?", None), ("每小時20元，持有身心障礙者停車證前4小時內免費。", b((*every, 20, 60)), None),
  ("計時：小型車80元/時，停車未滿1小時以1小時計；逾1小時以上者，未滿半小時以半小時計。月租：小型車固定車位：全日16,000元/月；不固定車位：全日9,000元/月、日間8,000元/月(07-19)。", b((*every, 40, 30)), None),
  ("小型車每半小時10元。小型車月租2,400元；夜間停放(20:00~08:00)月租每月每輛新台幣1,200元。", b((*every, 10, 30)), None), ("計時收費: 每小時50元(逾1小時者，以半小時計費；當日連續停放最高收費600元)。", b((*every, 25, 30), m=[[600, 0, "wfsh", 0, 1440]]), None),
  ("汽車臨停平日20元/30分鐘，假日25元/30分鐘，當日最高收費金額300元。", b(("wf", 0, 1440, 20, 30), ("sh", 0, 1440, 25, 30), m=[[300, 0, "wfsh", 0, 1440]]), None),
  ("一般時段（8時至19時59分）30元/時，優惠時段（20時至7時59分）15元/時，當日最高240元", b(("wfsh", 480, 1200, 30, 60), ("wfsh", 1200, 480, 15, 60), m=[[240, 0, "wfsh", 0, 1440]]), None),
  ("計時：小型車40元/時(8-21)，20元/時(21-8)；機車10元/時，當日當次上限20元，隔日另計，全程以半小時計費。", b(("wfsh", 480, 1260, 20, 30), ("wfsh", 1260, 480, 10, 30)), b((*every, 5, 30), m=[[20, 0, "wfsh", 0, 1440]])),
  ("計時：小型車週一至週五50元/時(08-22)，週六至週日60元/時(08-22)，停車全程以半小時計，每日(22-08)10元。", b(("wf", 480, 1320, 25, 30), ("sh", 480, 1320, 30, 30), ("wfsh", 1320, 480, 5, 30)), None),
  ("收費上限：50元/小時。計次300元限當日當次。", "?", None)]:
    r = F.read(t); ok(t, (r.get("C"), r.get("M")), (car, moto))
import build_tw as BT
for t, want in {"捷運松竹站轉乘機車停車場": True, "中壢莊敬站(桃交機車)": True, "汽機車停車場": False, "新北市板橋府中站汽、機車平面停車場": False, "機車/小型車停車場": False, "中平停車場": False}.items(): ok("motorcycles only: " + t, BT.moto_only(t), want)
for t, want in {"機車棚": True, "水利系機車停車場": True, "三系館地下停車場": True, "學生機車停車場": True, "善化火車站機車停車場": False, "體育館機車停車場": False, "捷運系統機車停車場": False}.items(): ok("a school's own: " + t, bool(BT.SHED.search(t)), want)
print(n - bad, "right,", bad, "wrong"); sys.exit(bool(bad))
