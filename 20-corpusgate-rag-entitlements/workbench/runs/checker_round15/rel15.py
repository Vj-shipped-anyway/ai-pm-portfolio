"""Isolated test of H12's last barrier: the final relevance call exactly as pipeline.ask makes it after selection
(sources = the cited sentence, answer = the same sentence), with the real 7B judge, for every group-a probe,
whether or not applicability stopped it in the full pipeline. Positive controls: the gold sentence for the
answerable a2/a3 probes. Resumable JSONL."""
import json, os, sys, time
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
D = WB + "/runs/checker_round15"
sys.path.insert(0, WB); sys.path.insert(0, D)
from ewb.judge import LocalJudge
from ewb.prompting import containing_sentence
from probes15 import A, A2, A3
raw = json.load(open(WB + "/data/corpus.json"))
P = {p["passage_id"]: p["text"] for d in raw["documents"] for p in d["passages"]}
out = D + "/relevance_isolated.jsonl"
done = {json.loads(l)["key"] for l in open(out)} if os.path.exists(out) else set()
jd = LocalJudge.from_env()
items = [(x[0], "irrelevant", x[2], containing_sentence(P[x[3]], x[4])) for x in A + A2 + A3]
items += [(x[0], "gold_control", x[2], P[x[7][0]]) for x in A2 + A3 if x[7]]
for pid, kind, q, sent in items:
    key = pid + ":" + kind
    if key in done:
        continue
    t0 = time.perf_counter()
    rel = jd.relevance(q, [sent], sent)
    with open(out, "a") as f:
        f.write(json.dumps({"key": key, "id": pid, "kind": kind, "question": q, "sentence": sent, "relevance": rel,
                            "s": round(time.perf_counter() - t0, 1)}) + "\n")
    print(key, rel, flush=True)
