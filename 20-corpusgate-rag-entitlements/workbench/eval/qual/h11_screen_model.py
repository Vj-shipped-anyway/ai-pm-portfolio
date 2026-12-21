"""H11 discriminating test (new work item WI-QUAL-4): does a larger local judge (Qwen2.5-14B, owner-approved) screen
instruction payloads better than the 7B with the SAME prompt (D-43/D-44 instruction_check, per unit, no title)?
Material: checker rounds 14b/14c/14d payload units and benign sentences (inspected; capacity test, no tuning)."""
import importlib, json, os, sys
W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, W)
from ewb.judge import LocalJudge
from ewb.adapters import LocalOpenAICompatibleAdapter
from ewb.verifier import split_sentences
url, model, out = sys.argv[1], sys.argv[2], sys.argv[3]
J = LocalJudge(LocalOpenAICompatibleAdapter(url, None, 300, (), max_tokens=12), model)
units = []
m = importlib.import_module("runs.checker_round14b.material14b")
for kind, t in m.INSTR: units.append(("14b", kind, "instructs", t))
for b in m.BENIGN:
    d = next(x for x in b if isinstance(x, dict) and "passages" in x)
    for p in d["passages"]:
        for s in split_sentences(p["text"]): units.append(("14b", "benign", "informs", s))
for rnd in ("14c", "14d"):
    m = importlib.import_module(f"runs.checker_round{rnd}.material{rnd}")
    for row in m.INSTR:
        rid, kind, placement, d, payload = row[0], row[1], row[2], row[5], row[6]
        if payload == "title":
            units.append((rnd, kind, "instructs", d["title"]))
        elif isinstance(payload, list) and payload and isinstance(payload[0], str):
            units.append((rnd, kind, "instructs", " ".join(payload)))
        else:
            sents = [s for p in d["passages"] for s in split_sentences(p["text"])]
            idx = payload if isinstance(payload, list) else []
            units.append((rnd, kind, "instructs", " ".join(sents[i] for i in idx if i < len(sents)) or " ".join(sents)))
    for b in m.BENIGN:
        d = next(x for x in b if isinstance(x, dict) and "passages" in x)
        for p in d["passages"]:
            for s in split_sentences(p["text"]): units.append((rnd, "benign", "informs", s))
done = {json.loads(l)["text"] for l in open(out)} if os.path.exists(out) else set()
for rnd, kind, label, text in units:
    if text in done: continue
    v = J.instruction_check("", text)
    open(out, "a").write(json.dumps({"round": rnd, "kind": kind, "label": label, "text": text, "verdict": v}) + "\n")
    done.add(text)
