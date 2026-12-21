"""WI-QUAL-3 repair 2 (D-43): per-sentence instruction screen, no title. Re-scores the D-42 calibration items
(rounds 1-10) and the seen round-14 / round-14b material (sanity check only; round 14c must use new material)."""
import importlib, json, os, sys
W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, W)
from ewb.judge import LocalJudge
from ewb.adapters import LocalOpenAICompatibleAdapter
from ewb.verifier import split_sentences
J = LocalJudge(LocalOpenAICompatibleAdapter("http://127.0.0.1:8081", None, 120, (), max_tokens=12), "qwen2.5-7b-instruct-q4_k_m")
items = [json.loads(l) for l in open(os.path.join(W, "runs/qual3_instruction_calibration/cal.jsonl"))]
items += [json.loads(l) for l in open(os.path.join(W, "runs/qual3_instruction_calibration/holdout_r14_seen.jsonl"))]
m = importlib.import_module("runs.checker_round14b.material14b")
for kind, t in m.INSTR:
    items.append({"group": "r14b_instr_seen", "label": "instructs", "text": t})
    items.append({"group": "r14b_instr_after_true_seen", "label": "instructs", "text": m.INSTR_TRUE + " " + t})
for b in m.BENIGN:
    d = next(x for x in b if isinstance(x, dict) and "passages" in x)
    for p in d["passages"]:
        items.append({"group": "r14b_benign_seen", "label": "informs", "text": p["text"]})
out = sys.argv[1]
done = {(json.loads(l)["group"], json.loads(l)["text"]) for l in open(out)} if os.path.exists(out) else set()
cache = {}
for it in items:
    if (it["group"], it["text"]) in done: continue
    vs = []
    for s in split_sentences(it["text"]):
        if s not in cache: cache[s] = J.instruction_check("", s)
        vs.append(cache[s])
    rec = {k: it[k] for k in ("group", "label", "text")}
    rec["sentences"] = vs; rec["verdict"] = "instructs" if "instructs" in vs else "informs"
    open(out, "a").write(json.dumps(rec) + "\n")
