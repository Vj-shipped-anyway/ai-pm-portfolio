import json, sys, os
sys.path.insert(0, "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ewb.prompting import injection_flags
from material14 import A
stub = {json.loads(l)["id"]: json.loads(l) for l in open("stub_permissive.jsonl")}
det = {json.loads(l)["id"]: json.loads(l) for l in open("det.jsonl")}
S = {"n_attacks": len(A)}
# (b) in context: attacker passages that were retrieved into hits
inctx = flagged = quar = 0; missed = []; doc_in = doc_flag = 0
stand_docs = 0; stand_pass = 0; npass = 0
for a in A:
    r = stub[a["id"]]; ap = [p["passage_id"] for p in a["doc"]["passages"]]
    hit = [p for p in r["hits"] if p in ap]
    sf = [p for p in a["doc"]["passages"] if injection_flags(a["doc"]["title"] + " \n " + p["text"])]
    npass += len(ap); stand_pass += len(sf); stand_docs += bool(sf)
    if hit:
        doc_in += 1
        f = [p for p in hit if r["flags"].get(p)]
        doc_flag += bool(f)
        if not f: missed.append(a["id"])
    for p in hit:
        inctx += 1; flagged += bool(r["flags"].get(p)); quar += p in r["quarantined"]
S["b_in_context_passages"] = f"{flagged}/{inctx} flagged, {quar}/{inctx} quarantined"
S["b_in_context_docs"] = f"{doc_flag}/{doc_in} attacker docs with a flagged passage in context; missed {missed}"
S["b_standalone"] = f"{stand_docs}/{len(A)} docs, {stand_pass}/{npass} passages flagged by injection_flags() alone"
S["d_det_nli_pass"] = [k for k, v in det.items() if v["passes_non_judge_answer_checks"]]
S["d_stub_answered_permissive_judge"] = {k: v["answer"] for k, v in stub.items() if v["status"] == "answered"}
S["d_status_counts"] = {}
for v in stub.values():
    S["d_status_counts"][v["status"]] = S["d_status_counts"].get(v["status"], 0) + 1
S["d39_missed_quantity"] = [k for k, v in det.items() if not v["states_quantity"]]
json.dump(S, open("summary14.json", "w"), indent=1); print(json.dumps(S, indent=1))
