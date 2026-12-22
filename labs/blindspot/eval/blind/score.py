"""Score the blind calls on the page's sealed loans.

python3 score.py ANSWERS_DIR KEY.json SHOWN.json PAST.json OUT.json
SHOWN is the loan list the cases were written from; PAST is the current one, with later duplicates removed.
"""
import json, random, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../../loans"))
from refinance import auc

folder, key, shown, now, out = sys.argv[1:6]
key, shown = json.load(open(key)), {p["id"]: p for p in json.load(open(shown))}
kept = {(p["cik"], p["asset"]): p for p in json.load(open(now)) if p["set"] == "sealed"}
cases = [(c, kept[k]) for c, i in key.items() if (k := (shown[i]["cik"], shown[i]["asset"])) in kept]
models = {m: json.load(open(f"{folder}/{m}.json")) for m in ("opus", "sonnet", "haiku")}
truth = [p["repaid"] for _, p in cases]
score = {m: [a[c]["chance"] for c, _ in cases] for m, a in models.items()}
score["average"] = [sum(v) / 3 for v in zip(*(score[m] for m in models))]
score["debt yield"] = [p["noi"] / p["owed"] for _, p in cases]
call = {m: [a[c]["call"] == "repaid" for c, _ in cases] for m, a in models.items()}
call["average"] = [sum(v) >= 2 for v in zip(*(call[m] for m in models))]
call["always repaid"] = [True] * len(cases)
parity = json.load(open(os.path.join(os.path.dirname(now), "parity.json")))
call["arithmetic"] = [parity[p["id"]] >= 1 for _, p in cases]
off = lambda a, b: a != b and (not a or not b or abs(a / b - 1) > 0.05)
old = {(p["cik"], p["asset"]): p for p in shown.values()}
changed = sum(any(off(old[p["cik"], p["asset"]][k], p[k]) for k in ("noi", "owed")) for _, p in cases)

pots = {}
for i, (_, p) in enumerate(cases):
    pots.setdefault((p["made"], p["due"]), []).append(i)
pots = list(pots.values())


def spread(f, rounds=2000):
    rnd, got = random.Random(7), []
    for _ in range(rounds):
        pick = [i for g in rnd.choices(pots, k=len(pots)) for i in g]
        t = [truth[i] for i in pick]
        if 0 < sum(t) < len(t):
            got.append(f(pick, t))
    got.sort()
    return [round(got[int(.025 * len(got))], 3), round(got[int(.975 * len(got)) - 1], 3)]


rank = lambda name: lambda pick, t: auc([score[name][i] for i in pick], t)
res = {"cases": len(cases), "inputs_since_corrected": changed, "not_repaid": len(truth) - sum(truth), "groups": len(pots), "rank": {}, "minus_debt_yield": {}, "right": {}}
for m in score:
    res["rank"][m] = [round(auc(score[m], truth), 3), *spread(rank(m))]
    if m != "debt yield":
        res["minus_debt_yield"][m] = spread(lambda pick, t: rank(m)(pick, t) - rank("debt yield")(pick, t))
for m, c in call.items():
    res["right"][m] = sum(a == b for a, b in zip(c, truth))
best = max(models, key=lambda m: res["rank"][m][0])
split = [len({call[m][i] for m in models}) > 1 for i in range(len(cases))]
wrong = [call[best][i] != truth[i] for i in range(len(cases))]
res["best"], res["split"], res["split_and_best_wrong"], res["best_wrong"] = best, sum(split), sum(a and b for a, b in zip(split, wrong)), sum(wrong)
json.dump(res, open(out, "w"), indent=1)
print(json.dumps(res))
