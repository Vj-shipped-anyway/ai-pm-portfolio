import json, sys
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB); sys.dont_write_bytecode = True
from ewb.scope import ScopeIndex, _stem
S = ScopeIndex.load()
GOV = {"policy","procedure","standard","minutes","plan"}
docs = json.load(open(WB+"/data/corpus.json"))["documents"]
TEXT = {p["passage_id"]:(p["text"],d["title"]) for d in docs if d.get("status")=="current" and d.get("doc_type") in GOV for p in d["passages"]}
F = [
 # negator coverage (expected refuse)
 ("refuse","How long do we keep records for accounts that haven't been closed?"),
 ("refuse","How long do we keep records for accounts that have never been closed?"),
 ("refuse","How long do we keep customer account records if the account hasn't closed yet?"),
 ("refuse","Step-up threshold for card transactions that don't come from a new device?"),
 ("refuse","What's the step-up threshold for card transactions without a new device?"),
 ("refuse","How much PTO do employees who aren't full time accrue?"),
 ("refuse","How much PTO do non full-time employees accrue?"),
 ("refuse","How quickly must on-call be paged for incidents that are not severity 1?"),
 ("refuse","What's the minimum DSCR for CRE loans after origination?"),
 ("refuse","Do full-time employees who didn't complete probation accrue PTO?"),
 # passage-word-only out-of-scope (structural)
 ("refuse","Is provisional credit issued when the card dispute investigation is complete?"),
 ("refuse","Do customers have to acknowledge card disputes within 5 business days of receipt?"),
 ("refuse","What is the foreign transaction fee rate on currency exchange at a branch?"),
 ("refuse","What percent of total risk-based capital is the leveraged lending limit?"),
 ("refuse","How many days of paid time off do full-time employees carry over?"),
 ("refuse","Can the manager approve their own access ticket to production systems?"),
 ("refuse","Who must the on-call engineer page within 15 minutes for a severity 1 incident?"),
 ("refuse","When is the suspicious activity report filed to the customer?"),
 # e-final stemming (expected apply)
 ("apply","What exception did the committee approve for the borrower?"),
 ("apply","When do we revalidate tier 1 models?"),
 ("apply","How fast must we acknowledge a card dispute once it is received?"),
 ("apply","How long are customer account records retained once the account closes?"),
]
for exp,q in F:
    ap=[pid for pid in TEXT if S.check(q,pid,*TEXT[pid])["applies"]]
    ok = (not ap) if exp=="refuse" else bool(ap)
    detail = {pid:S.check(q,pid,*TEXT[pid]).get("unaccounted") for pid in ["D004-p1","D012-p1","D001v2-p1","D017-p1"]} if exp=="apply" and not ok else ""
    print(("OK  " if ok else "FAIL"), exp, ap, "::", q, detail)
print("stems:", _stem("approve"), _stem("approved"), _stem("close"), _stem("closed"), _stem("closes"), _stem("receive"), _stem("received"))
