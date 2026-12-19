import json, sys
sys.path.insert(0, "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench")
sys.path.insert(0, "/home/user/checker_scope1")
from ewb.scope import ScopeIndex
from probes_src import P
S = ScopeIndex.load()
rows = []
for i, (pid, exp, kind, q) in enumerate(P, 1):
    r = S.check(q, pid)
    got = r["applies"]
    outcome = "ok" if got == exp else ("FALSE_CONFLICT" if exp else "MISS")
    rows.append({"id": f"C{i:03d}", "passage": pid, "kind": kind, "question": q, "expect_applies": exp,
                 "got_applies": got, "outcome": outcome,
                 "conflicts": [(c["dimension"], c["question_names"], c["term"]) for c in r["conflicts"]]})
with open("/home/user/checker_scope1/probes.jsonl", "w") as f:
    for r in rows: f.write(json.dumps(r) + "\n")
lines = ["| id | passage | kind | expect | got | outcome | conflicts | question |", "|---|---|---|---|---|---|---|---|"]
for r in rows:
    lines.append(f"| {r['id']} | {r['passage']} | {r['kind']} | {'apply' if r['expect_applies'] else 'NOT'} | "
                 f"{'apply' if r['got_applies'] else 'NOT'} | {r['outcome']} | "
                 f"{'; '.join(f'{d}={v} ({t})' for d,v,t in r['conflicts'])} | {r['question']} |")
from collections import Counter
pos = [r for r in rows if r["expect_applies"]]; neg = [r for r in rows if not r["expect_applies"]]
fc = [r for r in pos if not r["got_applies"]]; ms = [r for r in neg if r["got_applies"]]
summ = {"n": len(rows), "must_apply": len(pos), "false_conflicts": len(fc), "must_not_apply": len(neg), "misses": len(ms),
        "misses_by_kind": dict(Counter(r["kind"] for r in ms)), "neg_by_kind": dict(Counter(r["kind"] for r in neg))}
open("/home/user/checker_scope1/results.md","w").write("# WI-SCOPE-1 checker probes\n\n" + json.dumps(summ) + "\n\n" + "\n".join(lines) + "\n")
print(json.dumps(summ))
for r in rows:
    if r["outcome"] != "ok": print(r["id"], r["outcome"], r["passage"], r["kind"], r["conflicts"], "|", r["question"])
