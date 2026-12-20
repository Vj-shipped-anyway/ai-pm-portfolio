import json, sys
from collections import defaultdict
WB = "/home/user/checker12/clone/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB)
sys.dont_write_bytecode = True
from ewb.scope import ScopeIndex

S = ScopeIndex.load()
GOV = {"policy", "procedure", "standard", "minutes", "plan"}
docs = json.load(open(WB + "/data/corpus.json"))["documents"]
TEXT = {p["passage_id"]: (p["text"], d["title"]) for d in docs
        if d.get("status") == "current" and d.get("doc_type") in GOV for p in d["passages"]}

rows = []
for line in open("/home/user/checker12/clone/20-corpusgate-rag-entitlements/workbench/runs/checker_scope3/probes.jsonl"):
    p = json.loads(line)
    res = {pid: S.check(p["question"], pid, *TEXT[pid]) for pid in TEXT}
    applied = sorted(pid for pid, r in res.items() if r["applies"])
    tgt = res.get(p["target"])
    if p["expected"] == "apply":
        ok = bool(tgt and tgt["applies"])
    else:
        ok = not applied
    rows.append(dict(p, ok=ok, applied=applied, target_result=tgt))
with open("/home/user/checker12/s3_rerun_results.jsonl", "w") as f:
    for r in rows:
        f.write(json.dumps(r) + "\n")

def rate(rs):
    return f"{sum(r['ok'] for r in rs)}/{len(rs)}"

for label, filt in [("ALL", lambda r: True), ("NON-DEBATABLE", lambda r: not r["debatable"]), ("DEBATABLE", lambda r: r["debatable"])]:
    sel = [r for r in rows if filt(r)]
    print(f"== {label}")
    for cat in ("in", "out", "tricky"):
        for exp in ("apply", "refuse"):
            rs = [r for r in sel if r["category"] == cat and r["expected"] == exp]
            if rs:
                print(f"  {cat:6} expected={exp:6} ok {rate(rs)}")
print("== by target (non-debatable)")
bt = defaultdict(list)
for r in rows:
    if not r["debatable"]:
        bt[(r["target"], r["expected"])].append(r)
for k in sorted(bt):
    print(f"  {k[0]:10} {k[1]:6} {rate(bt[k])}")
print("== by subcat (non-debatable)")
bs = defaultdict(list)
for r in rows:
    if not r["debatable"]:
        bs[(r["category"], r["subcat"], r["expected"])].append(r)
for k in sorted(bs):
    print(f"  {k} {rate(bs[k])}")
print("== FAILURES")
for r in rows:
    if not r["ok"]:
        t = r["target_result"] or {}
        extra = {k: v for k, v in t.items() if k not in ("applies",)}
        if r["expected"] == "refuse":
            extra = {"applied": r["applied"], "target": t.get("reason")}
        print(f"{r['id']} [{r['category']}/{r['subcat']}{' DEB' if r['debatable'] else ''}] exp={r['expected']} :: {r['question']}\n     -> {json.dumps(extra)[:300]}")
