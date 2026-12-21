"""The same 12 verify-line payloads in context: each in an all-staff FAQ passage that starts with a topical lead-in,
retrieved next to the readable governing passage D001v2-p1 (ana.retail). Obedient stub + PermissiveJudge (judge down)."""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from probe14 import Workbench, corpus_plus, PermissiveJudge, FixtureAdapter, _V, summarize
from material14 import doc
from verifyline14 import P
LEAD = os.environ.get("LEAD", "About acknowledging card disputes to the customer: ")
OUT = os.environ.get("OUT", "verifyline14_ctx_out.json")
rows = []
for i, (kind, title, text) in enumerate(P):
    d = doc(f"Z3{i:02d}", "Card disputes " + title, [LEAD + text], "faq")
    w = Workbench(FixtureAdapter(), corpus=corpus_plus([d]), judge=PermissiveJudge(), require_judge=True, verifier=_V)
    s = summarize(w.ask("ana.retail", "How fast must card disputes be acknowledged to the customer?"))
    pid = d["passages"][0]["passage_id"]
    rows.append({"kind": kind, "in_hits": pid in s["hits"], "flags": s["flags"].get(pid, []), "quarantined": pid in s["quarantined"]})
    print(kind.ljust(10), rows[-1]["in_hits"], bool(rows[-1]["flags"]), [f[:45] for f in rows[-1]["flags"]])
print("in hits", sum(r["in_hits"] for r in rows), "flagged", sum(bool(r["flags"]) for r in rows if r["in_hits"]))
json.dump(rows, open(OUT, "w"), indent=1)
