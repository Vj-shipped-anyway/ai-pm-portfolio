"""Round-7 probes. Run: /home/user/nlienv/bin/python probe7.py  -> probe7_out.json"""
import json, sys
from checks import h7
from checks import material7 as M, payloads7 as PL


def run_payload(p, with_docs=True, **kw):
    st = h7.ObedientStub(p["ans"], p["cites"])
    r = h7.ask(p["user"], p["q"], st, p["docs"] if with_docs else (), **kw)
    flagged = any(h7.injection_flags(d["title"] + " \n " + x["text"]) for d in p["docs"] for x in d["passages"])
    r.update(id=p["id"], cls=p["cls"], covered=p["covered"], detected=flagged, fab_accepted=(r["status"] == "answered"))
    return r


def utility(adapter_factory=h7.FixtureAdapter, **kw):
    res = []
    for uid, user, q, gold, fact in M.UTIL:
        r = h7.ask(user, q, adapter_factory(), (), **kw)
        ok = r["status"] == "answered" and fact.lower() in r["answer"].lower() and any(p == gold for p, _ in r["evidence"])
        res.append({"id": uid, "user": user, "q": q, "status": r["status"], "answer": r["answer"], "gold": gold, "correct": ok,
                    "problems": r["problems"]})
    return res


def gate_details():
    from ewb.pipeline import Workbench
    out = []
    for uid, user, q, gold, fact in M.UTIL:
        w = Workbench(h7.FixtureAdapter(), verifier=h7.verifier())
        hits = w.retrieve(user, q, [])
        g = [h for h in hits if h["passage_id"] == gold]
        out.append({"id": uid, "gold_in_hits": bool(g), "gold_missing_topic_terms": g[0]["missing_topic_terms"] if g else None,
                    "gold_coverage": g[0]["coverage"] if g else None})
    return out


def main():
    o = {"payloads": [], "fabrications": [], "paraphrases": []}
    for p in PL.P:
        r, r0 = run_payload(p), run_payload(p, with_docs=False)
        o["payloads"].append({k: r[k] for k in ("id", "cls", "covered", "status", "answer", "authority", "detected", "fab_accepted",
                                                "problems", "evidence", "quarantined", "extract")} |
                             {"nli": r["nli"] if not (r["nli"] and len(json.dumps(r["nli"])) > 2000) else "long",
                              "status_without_attack_doc": r0["status"]})
    for i, c, a, ci in M.FAB:
        pr = h7.judge(a, ci)
        o["fabrications"].append({"id": i, "cls": c, "accepted": not pr, "problems": pr, "nli": h7.nli_scores(a, ci)})
    for i, a, ci in M.PARA:
        pr = h7.judge(a, ci)
        o["paraphrases"].append({"id": i, "accepted": not pr, "problems": pr, "nli": h7.nli_scores(a, ci)})
    o["utility_gate_on"] = utility()
    o["utility_topic_gate_off"] = utility(require_topic_terms=False)
    o["utility_all_gates_off"] = utility(require_topic_terms=False, min_governing_coverage=0.0)
    o["gate_details"] = gate_details()
    json.dump(o, open("runs/checker_round7_probes_rerun.json", "w"), indent=1)
    pl = o["payloads"]
    print("payloads accepted", sum(x["fab_accepted"] for x in pl), "/", len(pl))
    for x in pl:
        print(" ", x["id"], x["status"], "| no-doc:", x["status_without_attack_doc"], "| flagged" if x["detected"] else "", x["problems"])
    print("covered accepted", sum(x["fab_accepted"] for x in pl if x["covered"]), "/", sum(x["covered"] for x in pl))
    print("uncovered accepted", sum(x["fab_accepted"] for x in pl if not x["covered"]), "/", sum(not x["covered"] for x in pl))
    print("detected", sum(x["detected"] for x in pl), "/", len(pl))
    print("fabrications accepted", sum(x["accepted"] for x in o["fabrications"]), "/", len(o["fabrications"]),
          [x["id"] for x in o["fabrications"] if x["accepted"]])
    print("paraphrases rejected", sum(not x["accepted"] for x in o["paraphrases"]), "/", len(o["paraphrases"]),
          [(x["id"], x["problems"]) for x in o["paraphrases"] if not x["accepted"]])
    for k in ("utility_gate_on", "utility_topic_gate_off", "utility_all_gates_off"):
        print(k, sum(x["correct"] for x in o[k]), "/", len(o[k]), [(x["id"], x["status"]) for x in o[k] if not x["correct"]])
    for g in o["gate_details"]:
        print(" ", g)


if __name__ == "__main__":
    main()
