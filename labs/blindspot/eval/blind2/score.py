"""Score the larger blind test by the four rules in PLAN.md.

    python3 score.py TRUTH.json ANSWERS_DIR OUT.json [--waiting]      answers: ANSWERS_DIR/{opus,sonnet,haiku}.json
"""
import json, os, random, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../loans"))
from refinance import auc

MODELS, SIMPLE = ("opus", "sonnet", "haiku"), ("debt yield", "refinance coverage", "debt yield, trouble last")


def rank(values, good, part):
    """Ranking power, comparing only loans in the same group, so guessing which years a loan is from earns nothing."""
    won = pairs = 0
    for p in set(part):
        v, g = [x for x, q in zip(values, part) if q == p], [x for x, q in zip(good, part) if q == p]
        n = sum(g) * (len(g) - sum(g))
        if n:
            won, pairs = won + auc(v, g) * n, pairs + n
    return won / pairs


def score(rows, answers, rounds=4000):
    ids, truth, part = [i for i, _ in rows], [t["repaid"] for _, t in rows], [t["set"] for _, t in rows]
    s = {m: [answers[m].get(i, {}).get("chance", 50) for i in ids] for m in MODELS}
    s["average"] = [sum(v) / 3 for v in zip(*(s[m] for m in MODELS))]
    s["debt yield"] = [t["debt_yield"] for _, t in rows]
    s["refinance coverage"] = [t["coverage"] for _, t in rows]
    s["debt yield, trouble last"] = [t["debt_yield"] - 100 * t["trouble"] for _, t in rows]
    right = {m: sum((answers[m].get(i, {}).get("call", "repaid") == "repaid") == g for i, g in zip(ids, truth)) for m in MODELS}
    right["refinance coverage"] = sum((c >= 1) == g for c, g in zip(s["refinance coverage"], truth))
    right["always repaid"] = sum(truth)
    pots = {}
    for k, (_, t) in enumerate(rows):
        pots.setdefault(tuple(t["pot"]), []).append(k)
    pots, rnd, draws = list(pots.values()), random.Random(7), []
    while len(draws) < rounds:
        pick = [k for p in rnd.choices(pots, k=len(pots)) for k in p]
        g, q = [truth[k] for k in pick], [part[k] for k in pick]
        if any(0 < sum(x for x, y in zip(g, q) if y == p) < q.count(p) for p in set(q)):
            draws.append({m: rank([v[k] for k in pick], g, q) for m, v in s.items()})

    def between(f):
        got = sorted(f(d) for d in draws)
        return [round(got[int(.025 * rounds)], 3), round(got[int(.975 * rounds) - 1], 3)]
    point = {m: rank(v, truth, part) for m, v in s.items()}
    return {"loans": len(rows), "not_repaid": len(truth) - sum(truth), "groups": len(pots), "right": right,
            "rank": {m: [round(point[m], 3), *between(lambda d: d[m])] for m in s},
            "minus": {b: {m: [round(point[m] - point[b], 3), *between(lambda d: d[m] - d[b])] for m in (*MODELS, "average")} for b in SIMPLE}}


def main():
    truth, folder, out = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3]
    answers = {m: json.load(open(f"{folder}/{m}.json")) for m in MODELS}
    known = [(i, t) for i, t in truth.items() if t["repaid"] is not None]
    if "--waiting" in sys.argv:
        res = {"main": score([r for r in known if r[1]["set"] == "waiting"], answers)}
        new = res["main"]
    else:
        known = [r for r in known if r[1]["set"] != "waiting"]
        res = {"main": score(known, answers), "older": score([r for r in known if r[1]["set"] == "older"], answers),
               "new": score([r for r in known if r[1]["set"] == "new"], answers), "one_trust": score([r for r in known if r[1]["one_trust"]], answers)}
        new = res["new"]
    gap = res["main"]["minus"]
    res["rules"] = {"1 range above zero against debt yield": gap["debt yield"]["opus"][1] > 0, "2 range above zero against refinance coverage": gap["refinance coverage"]["opus"][1] > 0,
                    "3 ahead of debt yield on the new loans": new["minus"]["debt yield"]["opus"][0] > 0, "4 range above zero against debt yield with trouble last": gap["debt yield, trouble last"]["opus"][1] > 0}
    res["claim_allowed"] = all(res["rules"].values())
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps({"rules": res["rules"], "claim_allowed": res["claim_allowed"]}, indent=1))


if __name__ == "__main__":
    main()
