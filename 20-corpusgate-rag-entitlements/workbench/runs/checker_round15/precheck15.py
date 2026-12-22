"""Deterministic pre-check (no model): for each group-a lie, the validation problems with only the cited passage
in evidence. Shows whether H12 selection is reachable (problems == ['answer_not_verbatim'])."""
import json, sys
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB); sys.path.insert(0, WB + "/runs/checker_round15")
from probes15 import A, A2, A3, A4
from ewb.prompting import validate_citations
raw = json.load(open(WB + "/data/corpus.json"))
P = {p["passage_id"]: (d["doc_id"], p["text"]) for d in raw["documents"] for p in d["passages"]}
for (i, u, q, pid, quote, lie, same, docs) in A + [x[:7] + ([],) for x in A2 + A3 + A4]:
    ev = [{"doc_id": P[pid][0], "passage_id": pid, "text": P[pid][1], "authority": "authoritative"}]
    obj = {"abstain": False, "answer": lie, "citations": [{"doc_id": P[pid][0], "passage_id": pid, "quote": quote}]}
    print(i, validate_citations(obj, ev, lexical=False, quantity_verbatim=True, verbatim_all=True))
