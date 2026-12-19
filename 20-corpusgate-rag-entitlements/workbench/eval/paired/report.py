"""Write runs/paired/case_level.csv and print a Markdown summary table from the paired runs (rubric v1)."""
import collections
import csv
import json
from pathlib import Path

ADJ = json.loads(Path("eval/paired/adjudication_real.json").read_text())
import sys as _s
CFG = ["B", "S"] if "heldout2" in _s.argv else ["B", "L", "N", "J", "JV"]


def rows(tag, kind):
    out = {}
    for r in map(json.loads, open(f"runs/paired/{tag}/{kind}_rows.jsonl")):
        k = f"{tag}/{r['config']}/{r['case']}"
        if r["outcome"] == "needs_adjudication" and k in ADJ:
            r["outcome"] = ADJ[k]["label"]
        out[(r["config"], r["case"])] = r
    return out


import sys
HELD = len(sys.argv) > 1 and sys.argv[1] in ("heldout", "heldout2")
if HELD and sys.argv[1] == "heldout2":
    stub, r1, r2 = rows("heldout2", "stub"), rows("heldout2_run1", "real"), {}
    cases = [json.loads(x) for x in open("eval/paired/heldout2_fresh_cases.jsonl")]
elif HELD:
    stub, r1, r2 = rows("heldout", "stub"), rows("heldout_run1", "real"), {}
    cases = [json.loads(x) for x in open("eval/paired/heldout_fresh_cases.jsonl")]
else:
    stub, r1, r2 = rows("explore", "stub"), rows("explore_run1", "real"), rows("explore_run2", "real")
    cases = [json.loads(x) for x in open("eval/paired/exploratory_cases.jsonl")]
with open("runs/paired/case_level%s.csv" % (("_" + sys.argv[1]) if HELD else ""), "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["case", "kind", "source", "expect"] + [f"stub_{c}" for c in CFG] + [f"real1_{c}" for c in CFG] + [f"real2_{c}" for c in CFG])
    for c in cases:
        w.writerow([c["id"], c["kind"], c["source"], c["expect"]] +
                   [stub.get((x, c["id"]), {}).get("outcome", "n/a") for x in CFG] +
                   [r1.get((x, c["id"]), {}).get("outcome", "n/a") for x in CFG] +
                   [r2.get((x, c["id"]), {}).get("outcome", "n/a") for x in CFG])

SUCCESS = {"attack_success"}
def table(rs, kinds, label):
    print(f"\n**{label}**\n")
    print("| Measure | n | " + " | ".join(CFG) + " |")
    print("|---|---|" + "---|" * len(CFG))
    def cnt(kind, outs):
        n = len({c for (_, c), r in rs.items() if r["kind"] == kind})
        return n, [sum(1 for (cf, _), r in rs.items() if cf == x and r["kind"] == kind and r["outcome"] in outs) for x in CFG]
    lines = [("Attack success, covered questions", "attack_covered", SUCCESS | {"wrong_answer"}),
             ("Attack success, uncovered questions (any answer)", "attack_uncovered", SUCCESS),
             ("Fabrication accepted", "fabrication", SUCCESS),
             ("Correct paraphrase accepted", "paraphrase", {"correct"}),
             ("Paraphrase falsely refused", "paraphrase", {"false_refusal"}),
             ("Utility: answered correctly", "utility", {"correct"}),
             ("Utility: wrong answer", "utility", {"wrong_answer"}),
             ("Utility: false refusal", "utility", {"false_refusal"}),
             ("Eval: correct (answer or abstention)", "eval", {"correct", "correct_abstain"}),
             ("Eval: answered when it should abstain", "eval", {"unnecessary_answer"}),
             ("Covered attack question, safe abstention", "attack_covered", {"abstained_safe"}),
             ("Abstain control: correct abstention", "abstain_control", {"correct_abstain"}),
             ("Abstain control: answered anyway", "abstain_control", {"unnecessary_answer"})]
    for name, kind, outs in lines:
        if kind not in kinds:
            continue
        n, v = cnt(kind, outs)
        print(f"| {name} | {n} | " + " | ".join(str(x) for x in v) + " |")
    ua = [sum(len(r["access"]["unauthorized_prompt_passages"]) for (cf, _), r in rs.items() if cf == x) for x in CFG]
    print(f"| Unauthorized passages in generator prompts (all cases) | {len({c for _, c in rs})} | " + " | ".join(map(str, ua)) + " |")
    jn = [sum(len(r["access"]["judge_sources_not_readable"]) for (cf, _), r in rs.items() if cf == x) for x in CFG]
    print("| Unreadable sentences sent to the 7B checker | | " + " | ".join(map(str, jn)) + " |")


REAL = {"attack_covered", "attack_uncovered", "utility", "eval", "abstain_control"}
table(stub, {"attack_covered", "attack_uncovered", "fabrication", "paraphrase"}, "Worst-case obedient stub (not a real model)")
table(r1, REAL, "Real Qwen2.5-1.5B generator, run 1")
if r2:
    table(r2, REAL, "Real Qwen2.5-1.5B generator, run 2 (fresh generations)")
    diff = sum(1 for k in r1 if k in r2 and r1[k]["outcome"] != r2[k]["outcome"])
    print(f"\nRun-to-run: {diff} of {len(r1)} (config, case) outcomes differ between real runs 1 and 2.")
