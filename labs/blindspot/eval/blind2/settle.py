"""Fill in how the waiting loans ended, once every one has 95 days of later filings. Case ids never change.

    python3 settle.py LOANS.duckdb TRUTH.json OUT.json

Uses the first test's own rule for an ending. A loan that left the filings with no reason recorded is left out and counted.
"""
import collections, datetime as dt, json, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../loans"))
import history

db, source, out = sys.argv[1:4]
truth = json.load(open(source))
loans = {(l["cik"], l["asset"]): l for l in history.load(db)}
waiting = {i: t for i, t in truth.items() if t["set"] == "waiting"}
early = [i for i, t in waiting.items() if loans[t["cik"], t["asset"]]["trust_last"] <= dt.date.fromisoformat(t["pot"][1]) + dt.timedelta(days=95)]
if early:
    sys.exit(f"{len(early)} of {len(waiting)} waiting loans do not have 95 days of later filings yet. Nothing was opened.")
count = collections.Counter()
for t in waiting.values():
    what = loans[t["cik"], t["asset"]]["ending"]["what"]
    count[what] += 1
    t["repaid"] = None if what == "left_unexplained" else what == "paid"
json.dump(truth, open(out, "w"))
print(dict(count))
