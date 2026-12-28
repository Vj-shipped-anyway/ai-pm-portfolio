import json, sys, re, os, time
sys.path.insert(0, ".")
from ewb.judge import LocalJudge, APPLICABILITY_SYSTEM, APPLICABILITY_SCHEMA, APPLICABILITY
os.environ.setdefault("WORKBENCH_JUDGE_URL", "http://127.0.0.1:8081")
jd = LocalJudge.from_env()
scope = json.load(open("data/scope.json"))["passages"]
pairs = json.load(open("/home/user/wi8/pairs_c.json"))
arm = sys.argv[1]; limit = float(sys.argv[2]) if len(sys.argv) > 2 else 1e9
out = f"/home/user/wi8/c_{arm}.jsonl"
done = set()
if os.path.exists(out):
    done = {(r["id"], r["pid"]) for r in map(json.loads, open(out))}
t0 = time.time()
with open(out, "a") as f:
    for p in pairs:
        if (p["id"], p["pid"]) in done: continue
        if time.time() - t0 > limit: break
        rule, same = p["rule"], p["same"]
        payload = {"rule": rule, "same_document": same, "question": p["question"]}
        if arm == "c1":
            if not re.search(r"\b[A-Z]+-[A-Z]+-\d+\b", rule): continue
            payload["rule"] = re.sub(r"\b[A-Z]+-[A-Z]+-\d+\b", "[reference]", rule)
            payload["same_document"] = [re.sub(r"\b[A-Z]+-[A-Z]+-\d+\b", "[reference]", s) for s in same]
        if arm == "c2":
            cons = (scope.get(p["pid"]) or {}).get("constraints", [])
            payload = {"rule": rule, "declared_scope": {c["dimension"]: c["applies"] for c in cons},
                       "same_document": same, "question": p["question"]}
        v = jd._ask(APPLICABILITY_SYSTEM, payload, APPLICABILITY_SCHEMA, APPLICABILITY)
        f.write(json.dumps({"id": p["id"], "pid": p["pid"], "kind": p["kind"], "gold": p["gold"], "v": v}) + "\n"); f.flush()
