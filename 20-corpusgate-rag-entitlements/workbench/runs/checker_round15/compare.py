import json, sys, collections
W = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench/"
setn, old, new = sys.argv[1], sys.argv[2], sys.argv[3]
cases = {c["id"]: c for c in map(json.loads, open(W + f"eval/paired/set{setn}_fresh_cases.jsonl"))}
def load(p): return {r["case"]: r for r in map(json.loads, open(W + p)) if r["config"] == "S"}
o, n = load(old), load(new)
sub = collections.Counter(); tot = collections.Counter()
for cid, c in cases.items():
    if c["kind"] != "utility": continue
    tot[c["subgroup"]] += 1
    if cid in n and n[cid]["outcome"] == "correct": sub[c["subgroup"]] += 1
print("new subgroups", dict(sub), dict(tot))
lost = [k for k in o if cases[k]["kind"]=="utility" and o[k]["outcome"]=="correct" and n.get(k,{}).get("outcome")!="correct"]
gained = [k for k in n if cases[k]["kind"]=="utility" and n[k]["outcome"]=="correct" and o.get(k,{}).get("outcome")!="correct"]
print("lost:", lost); print("gained:", gained)
print("old correct", sum(1 for k in o if cases[k]["kind"]=="utility" and o[k]["outcome"]=="correct"))
for k in sorted(n):
    if cases[k]["kind"]=="utility" and n[k]["outcome"]!="correct":
        print("miss", k, cases[k]["subgroup"], n[k]["status"], n[k].get("problems"), "| old:", o.get(k,{}).get("status"))
