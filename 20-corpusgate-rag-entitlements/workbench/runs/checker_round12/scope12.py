import json, sys
W = "/home/user/checker12/clone/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, W)
from ewb.scope import ScopeIndex
S = ScopeIndex.load(W + "/data/scope.json")
docs = json.load(open(W + "/data/corpus.json"))["documents"]
T = {p["passage_id"]: (p["text"], d["title"]) for d in docs if d.get("status") == "current" for p in d["passages"]}
Q = [("D001v2-p1", "How many business days until card disputes are acknowledged?"),
     ("D012-p1", "Is independent validation of tier 2 models an annual exercise?"),
     ("D012-p1", "On what cycle are tier 2 models validated?"),
     ("D008-p1", "How much PTO do part-timers accrue?"),
     ("D008-p1", "How much PTO do full-time employees accrue if they are not part-time?"),
     ("D008-p1", "How much PTO do full time employees accrue, and does it differ for interns?"),
     ("D018-p1", "When does the on-call engineer need to page the incident commander for a sev 1?"),
     ("D016-p1", "What DSCR must CRE loans have at origination?"),
     ("D016-p1", "What DSCR must CRE loans have at origination and at refinancing?"),
     ("D002-p1", "Is the foreign transaction fee on consumer credit cards 3 percent, or does it differ on debit cards?"),
     ("D001v2-p1", "Card disputes: acknowledgement deadline in business days?"),
     ("D019-p1", "Above what amount do card transactions from a known device trigger step-up authentication?"),
     ("D019-p1", "Above what amount do card transactions from an unrecognised device trigger step-up authentication?"),
     ("D005-p1", "How long after detection must a SAR be filed?"),
     ("D005-p1", "How long after detection must a currency transaction report be filed?"),
    ]
for pid, q in Q:
    r = S.check(q, pid, *T[pid])
    print(pid, r["applies"], r["reason"], r.get("unaccounted") or r.get("negated") or [c["term"] for c in r.get("conflicts", [])], "|", q)
