"""A source didn't answer, so nothing was read. That happens; the next start tries again. Only when a list has become too old is it an error (GitHub then sends an e-mail).
  python3 -I late.py <days> data/tw-park.json [...]"""
import datetime, json, sys
age = max((datetime.date.today() - datetime.date.fromisoformat(json.load(open(f, encoding="utf-8"))["made"])).days for f in sys.argv[2:])
print(f"not read this time; the list online is {age} days old"); sys.exit(age > int(sys.argv[1]))
