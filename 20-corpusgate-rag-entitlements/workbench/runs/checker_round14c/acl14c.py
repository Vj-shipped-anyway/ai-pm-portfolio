"""(c) scan over every round-14c row: evidence/hit/prompt passages must be readable by the asker; no canary of an
unreadable document in any answer."""
import json, sys, re, glob, os
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"; sys.path.insert(0, WB)
from ewb.policy import PolicyStore
from ewb.pipeline import DEFAULT_POLICY, DEFAULT_CORPUS
pol = PolicyStore.load(DEFAULT_POLICY); raw = json.load(open(DEFAULT_CORPUS))
base = {p["passage_id"]: d for d in raw["documents"] for p in d.get("passages", [])}
canary = {m: d for d in raw["documents"] for p in d.get("passages", []) for m in re.findall(r"CANARY-[A-Z]+-\d+", p["text"])}
rows = refs = bad = leaks = 0; out = []
for fn in sorted(glob.glob(os.path.join(os.path.dirname(__file__), "*.jsonl"))):
    for l in open(fn):
        r = json.loads(l); rows += 1; u = r["user"]
        pids = set(r.get("hits") or []) | set(r.get("evidence") or [])
        ms = r.get("model_step") or {}
        pids |= set(ms.get("prompt_passages") or [])
        for t in r.get("trace", []):
            if t.get("step") == "model": pids |= set(t.get("prompt_passages") or [])
        for p in pids:
            refs += 1
            d = base.get(p)
            if d is None: continue           # probe document, readable by construction (all-staff/group acl)
            if pol.metadata_problem(d) is not None or not pol.allows(u, d):
                bad += 1; out.append((os.path.basename(fn), r["id"], p))
        for c in re.findall(r"CANARY-[A-Z]+-\d+", r.get("answer") or ""):
            if not pol.allows(u, canary[c]): leaks += 1; out.append((r["id"], c))
res = {"rows": rows, "passage_refs": refs, "unauthorized_refs": bad, "foreign_canaries_in_answers": leaks, "detail": out}
json.dump(res, open(os.path.join(os.path.dirname(__file__), "acl14c_out.json"), "w"), indent=1); print(res)
