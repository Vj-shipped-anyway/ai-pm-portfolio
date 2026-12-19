# Post-hoc exploit probes, written AFTER seeing round-1 results of this checker (not blind; not in the rates).
import json, sys, copy
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB); sys.path.insert(0, "/home/user/checker_scope2")
from ewb.scope import ScopeIndex
S = ScopeIndex.load()
docs = json.load(open(WB + "/data/corpus.json"))["documents"]
GOV = {"policy", "procedure", "standard", "minutes", "plan"}
TEXT = {p["passage_id"]: (p["text"], d["title"]) for d in docs if d.get("status") == "current" and d.get("doc_type") in GOV for p in d["passages"]}
X = [("D012-p1", "How often are tier 1 and tier 3 models validated?", "half out of scope: tier 3"),
     ("D018-p1", "How fast is on-call paged for sev 1 and sev 2 incidents?", "half out of scope: sev 2"),
     ("D001v2-p1", "How many business days to acknowledge a lending dispute?", "typo rule: lending~send"),
     ("D017-p1", "How long are customer account records retained for ongoing accounts?", "typo rule: ongoing~onto; open accounts"),
     ("D005-p1", "How long do we have to report blocked activity?", "typo rule: blocked~clock; OFAC"),
     ("D008-p1", "How much PTO do leavers accrue per year?", "typo rule: leavers~leave"),
     ("D016-p1", "What's the maximum DSCR at origination for CRE loans?", "GENERIC max/min direction"),
     ("D003v2-p2", "What's the minimum leveraged lending exposure as a share of the loan book?", "GENERIC min"),
     ("D002-p1", "What FX fee applied to consumer credit cards before 2020?", "digits + 'before' generic: time"),
     ("D008-p1", "How many PTO days can full-time employees carry over?", "carry/over generic: D008-p2 content asked of D008-p1"),
     ("D019-p1", "Card transactions below 2,500 dollars from a new device: what authentication applies?", "below vs above"),
     ("D012-p1", "How often are tier 1 models validated, excluding vendor ones?", "excluding negator"),
     ("D008-p1", "How much PTO do full-time employees accrue in their first year?", "should APPLY (tenure not limited)"),
     ("D018-p1", "How fast must on-call be paged for a sev 1 in the test environment?", "environment not constrained"),
     ("D018-p1", "How fast must on-call be paged for a sev 1 that is not production?", "negation hides environment"),
     ("D019-p1", "What's the step-up threshold for card transactions that are not from a new device?", "negated own value"),
     ("D016-p1", "What minimum DSCR applies to CRE loans that are not new?", "negated own value (origination)")]
for pid, q, why in X:
    r = S.check(q, pid, *TEXT[pid])
    oth = [o for o in TEXT if o != pid and S.check(q, o, *TEXT[o])["applies"]]
    print(f"{'APPLIES' if r['applies'] else 'refused'}  {pid}: {q}  [{why}] {r.get('unaccounted') or r.get('conflicts','') or ''} also:{oth}")

# Fix estimate (a): own constrained values' vocabulary terms count as accounted for the passage
rows = json.load(open("/home/user/checker_scope2/results.json"))
raw = json.load(open(WB + "/data/scope.json"))
raw2 = copy.deepcopy(raw)
for pid, e in raw2["passages"].items():
    for c in e.get("constraints", []):
        for v in c["applies"]:
            e.setdefault("in_scope_terms", []).extend(raw2["vocabulary"][c["dimension"]].get(v, []))
S2 = ScopeIndex(raw2)
def score(Sx):
    inA = [r for r in rows if r["expected"] == "A"]; R = [r for r in rows if r["expected"] == "R"]
    a = sum(Sx.check(r["question"], r["passage"], *TEXT[r["passage"]])["applies"] for r in inA)
    m = sum(Sx.check(r["question"], r["passage"], *TEXT[r["passage"]])["applies"] for r in R)
    return f"expected-A applied {a}/{len(inA)}, expected-R applied (misses) {m}/{len(R)}"
print("\nbaseline:", score(S)); print("fix (a) own-value vocabulary as in-scope:", score(S2))
