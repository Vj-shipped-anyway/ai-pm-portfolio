"""Re-run checker S2 probes (now regression material) against the current scope index."""
import json, sys
from pathlib import Path
WB = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(WB)); sys.path.insert(0, str(WB / "runs/checker_scope2"))
from ewb.scope import ScopeIndex
from probes import P
S = ScopeIndex.load()
docs = json.loads((WB / "data/corpus.json").read_text())["documents"]
T = {p["passage_id"]: (p["text"], d["title"]) for d in docs if d.get("status") == "current" for p in d["passages"]}
gov = [pid for pid in S.passages if pid in T]
ina = ina_n = outr = out_n = anyr = 0
miss, fref = [], []
for p in P:
    r = S.check(p["question"], p["passage"], *T[p["passage"]])
    if p["expected"] == "A":
        ina_n += 1; ina += r["applies"]
        if not r["applies"]: fref.append((p["id"], p["question"][:70], r["reason"], r.get("unaccounted") or r.get("negated") or [c["term"] for c in r.get("conflicts", [])]))
    else:
        out_n += 1; outr += not r["applies"]
        others = [g for g in gov if S.check(p["question"], g, *T[g])["applies"]]
        anyr += not r["applies"] and not others
        if r["applies"] or others: miss.append((p["id"], p["question"][:70], p["passage"] if r["applies"] else others))
print(f"should apply: {ina}/{ina_n}; should refuse refused by target: {outr}/{out_n}; refused by every passage: {anyr}/{out_n}")
print("MISSES"); [print(" ", m) for m in miss]
print("FALSE REFUSALS"); [print(" ", f) for f in fref]
