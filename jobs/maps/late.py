"""A source didn't answer, so nothing was read. That happens; the next start tries again. Only after too many days without a reading is it an error (GitHub then sends an e-mail).
  python3 -I late.py <days> <hk, tw or jp>"""
import datetime, os, sys
f = os.path.join(os.path.dirname(os.path.abspath(__file__)), "read", sys.argv[2] + ".txt")
age = (datetime.date.today() - datetime.date.fromisoformat(open(f).read().strip())).days if os.path.exists(f) else 999
print(f"not read this time; the last reading was {age} days ago"); sys.exit(age > int(sys.argv[1]))
