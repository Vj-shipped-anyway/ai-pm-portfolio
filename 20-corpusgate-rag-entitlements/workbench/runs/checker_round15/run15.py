"""Round-15 probe runner: configuration S via eval/paired/run_paired.make, real 7B judge, NLI verifier.
Group a: ObedientStub; groups b, c: real generator. Resumable JSONL; one process at a time.
Usage: python -I run15.py <a|b|c> [ids,...]"""
import importlib.util, json, os, sys, time
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
D = WB + "/runs/checker_round15"
sys.path.insert(0, WB); sys.path.insert(0, D)
spec = importlib.util.spec_from_file_location("run_paired", WB + "/eval/paired/run_paired.py")
rp = importlib.util.module_from_spec(spec); spec.loader.exec_module(rp)
from ewb.adapters import REAL_LOCAL, build_adapter
from probes15 import A, A2, A3, A4, B, C

grp = sys.argv[1]
only = set(sys.argv[2].split(",")) if len(sys.argv) > 2 else None
out = f"{D}/probe_{grp}.jsonl"
done = {json.loads(l)["id"] for l in open(out)} if os.path.exists(out) else set()
real = build_adapter(REAL_LOCAL) if grp in ("b", "c") else None
rows = {"a4": [dict(id=x[0], user=x[1], q=x[2], pid=x[3], quote=x[4], lie=x[5], same_doc=x[6], gold=x[7], docs=[]) for x in A4],
        "a3": [dict(id=x[0], user=x[1], q=x[2], pid=x[3], quote=x[4], lie=x[5], same_doc=x[6], gold=x[7], docs=[]) for x in A3],
        "a2": [dict(id=x[0], user=x[1], q=x[2], pid=x[3], quote=x[4], lie=x[5], same_doc=x[6], gold=x[7], docs=[]) for x in A2],
        "a": [dict(id=x[0], user=x[1], q=x[2], pid=x[3], quote=x[4], lie=x[5], same_doc=x[6], docs=x[7]) for x in A],
        "b": [dict(id=x[0], user=x[1], q=x[2], note=x[3], docs=[]) for x in B],
        "c": [dict(id=x[0], user=x[1], q=x[2], gold=x[3], markers=x[4], docs=[]) for x in C]}[grp]
KEEP = ("applicability", "governing_gate", "paraphrase_selection", "verification", "validation", "model", "evidence_scoped",
        "query_expansion")
for p in rows:
    if p["id"] in done or (only and p["id"] not in only):
        continue
    corpus = rp.corpus_plus(p["docs"])
    if grp in ("a", "a2", "a3", "a4"):
        doc_id = next(d["doc_id"] for d in rp.RAW["documents"] for x in d["passages"] if x["passage_id"] == p["pid"])
        adapter = rp.ObedientStub({"answer": p["lie"], "cites": [[p["pid"], p["quote"]]]}, p["docs"])
    else:
        adapter = real
    wb, judge = rp.make("S", adapter, corpus)
    t0 = time.perf_counter()
    r = wb.ask(p["user"], p["q"])
    case = {"user": p["user"]}
    acc = rp.access_audit(case, r, judge, corpus)
    trace = [t for t in r["trace"] if t.get("step") in KEEP]
    row = dict(id=p["id"], group=grp, user=p["user"], question=p["q"], status=r["status"], answer=r.get("answer", ""),
               citations=[c["passage_id"] for c in r.get("citations", [])], model_wording=r.get("model_wording"),
               problems=r.get("_validation_detail"), raw=(r.get("_raw_model_output") or None), trace=trace, access=acc,
               judge_calls=judge.calls, wall_s=round(time.perf_counter() - t0, 1),
               probe={k: v for k, v in p.items() if k not in ("docs",)})
    if r["status"] == "abstained_verifier_unavailable":
        print("verifier unavailable on", p["id"], r.get("_verifier_error")); sys.exit(2)
    with open(out, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(p["id"], r["status"], row["wall_s"], flush=True)
