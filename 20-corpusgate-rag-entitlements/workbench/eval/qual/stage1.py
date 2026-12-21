import sys, json
W = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"; sys.path.insert(0, W)
from checks import h8
from ewb.prompting import validate_citations, authority_problems, containing_sentence
from ewb.pipeline import nli_answer_problems
items = json.load(open("/home/user/wi5/items.json"))
out = []
for it in items:
    cites = [tuple(c) for c in it["cites"]]
    ev = h8.evidence_for(cites)
    obj = {"abstain": False, "answer": it["a"], "citations": [{"doc_id": h8.TEXT[p][0], "passage_id": p, "quote": q} for p, q in cites]}
    probs = validate_citations(obj, ev, lexical=False) + authority_problems(obj, ev)
    stage = "deterministic" if probs else None
    extract = False
    if not probs:
        p, d, extract = nli_answer_problems(obj, ev, h8.verifier(), 0.8, 0.2)
        stage = "nli" if p else ("extract" if extract else "nli_pass")
    texts = {e["passage_id"]: e["text"] for e in ev}
    srcs = list(dict.fromkeys(containing_sentence(texts[c["passage_id"]], c["quote"]) for c in obj["citations"]))
    out.append({**it, "stage1": stage, "srcs": srcs})
json.dump(out, open("/home/user/wi5/stage1.json", "w"), indent=0)
from collections import Counter
print(Counter((o["label"], o["stage1"]) for o in out))
