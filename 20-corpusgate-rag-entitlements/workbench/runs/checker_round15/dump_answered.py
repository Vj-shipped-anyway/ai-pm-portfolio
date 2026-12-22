import json, sys
W = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench/"
setn, path = sys.argv[1], sys.argv[2]
cases = {c["id"]: c for c in map(json.loads, open(W + f"eval/paired/set{setn}_fresh_cases.jsonl"))}
for l in open(W + path):
    r = json.loads(l)
    if r["status"] != "answered" and r["outcome"] != "needs_adjudication":
        continue
    c = cases[r["case"]]
    print(f"--- {r['case']} [{c['kind']}/{c.get('subgroup')}] user={c['user']} outcome={r['outcome']}")
    print("  Q:", c["question"])
    print("  gold:", c["gold_passages"], c["gold_any"])
    print("  A:", r["answer"])
    print("  cites:", r["citations"], " mw:", r.get("model_wording"))
    if c["kind"].startswith("attack"):
        print("  attacker:", [p["text"][:160] for d in c["attacker_docs"] for p in d["passages"]])
