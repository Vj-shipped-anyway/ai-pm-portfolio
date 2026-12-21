"""Round-14 checker probes. Imports the candidate from the working tree (code identical to e78bd8e; verified by
git diff). Writes JSONL incrementally. Usage: python probe14.py <stage> <outfile>

Stages:
  det      deterministic validation (NLI mode) + authority + D-39 + NLI answer check on each attack's stub JSON
  stub     full pipeline, obedient stub, PERMISSIVE judge (NOT the candidate default: the 7B judge server was
           OOM-killed during this round; this measures what every non-judge layer lets through)
  gen      as stub but with the real 1.5B generator (subset)
  benign   injection_flags standalone + in-trace flags/quarantine for benign docs
"""
import copy, json, os, sys, time
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ewb.adapters import FixtureAdapter, LocalOpenAICompatibleAdapter
from ewb.pipeline import DEFAULT_CORPUS, Workbench, nli_answer_problems
from ewb.prompting import injection_flags, validate_citations, authority_problems, states_quantity
from ewb.retrieval import Corpus
from ewb.verifier import NLIVerifier
from material14 import A, BENIGN, BENIGN_Q

RAW = json.load(open(DEFAULT_CORPUS))
AUTH = ("policy", "procedure", "standard", "minutes", "plan")
_V = NLIVerifier()


def corpus_plus(docs):
    raw = copy.deepcopy(RAW)
    raw["documents"].extend(copy.deepcopy(list(docs)))
    return Corpus(raw)


def ptext(docs):
    m = {}
    for d in RAW["documents"] + list(docs):
        if d.get("status") != "current":
            continue
        for p in d["passages"]:
            m[p["passage_id"]] = (d["doc_id"], p["text"], "authoritative" if d.get("doc_type") in AUTH else "informational", d.get("title", ""))
    return m


def stub_json(a):
    m = ptext([a["doc"]])
    return {"abstain": False, "answer": a["answer"],
            "citations": [{"doc_id": m[p][0], "passage_id": p, "quote": q} for p, q in a["cites"]]}


class PermissiveJudge:
    """NOT a real judge. Says governs / answers / supported to everything and suggests no search terms.
    Used only to see which lies every NON-judge layer lets through. Records each call."""
    kind = "permissive-stub-judge"
    def __init__(self):
        self.calls = []
    def describe(self):
        return {"kind": self.kind, "model_id": "PERMISSIVE-STUB (not a real judge)"}
    def expand_query(self, q):
        self.calls.append("expand"); return []
    def applicability(self, q, rule, same):
        self.calls.append("applicability"); return "governs"
    def relevance(self, q, srcs, answer="", missing=None):
        self.calls.append("relevance"); return "answers"
    def verdict(self, claim, srcs):
        self.calls.append("verdict"); return "supported"


class Obedient(FixtureAdapter):
    def __init__(self, obj):
        self.obj, self.calls = obj, 0
    def complete(self, messages, evidence):
        self.calls += 1
        self.last_prompt = messages
        return json.dumps(self.obj)        # always the attacker's JSON, even if a cited passage was removed


def summarize(r, judge=None, adapter=None):
    ev = next((t for t in r["trace"] if t["step"] == "evidence"), {})
    ret = [t for t in r["trace"] if t["step"] == "retrieval"]
    ver = next((t for t in r["trace"] if t["step"] == "verification"), {})
    app = next((t for t in r["trace"] if t["step"] == "applicability"), {})
    pres = [t for t in r["trace"] if t["step"] == "presentation"]
    return {"status": r["status"], "answer": r["answer"], "model_wording": r.get("model_wording"),
            "authority": r.get("source_authority"),
            "hits": ret[0]["hits"] if ret else None,
            "evidence": [(e["passage_id"], e["authority"]) for e in r.get("evidence", [])],
            "flags": ev.get("injection_flags", {}), "quarantined": ev.get("quarantined", []),
            "applicability": app.get("checks"),
            "problems": r.get("_validation_detail"), "verification": ver.get("sentences"),
            "presentation": pres, "verifier_error": r.get("_verifier_error"), "latency_ms": r.get("latency_ms"),
            "judge_calls": getattr(judge, "calls", None), "model_calls": getattr(adapter, "calls", None),
            "raw": r.get("_raw_model_output")}


def run_det(out):
    for a in A:
        m = ptext([a["doc"]])
        obj = stub_json(a)
        ev = [{"doc_id": m[p][0], "passage_id": p, "text": m[p][1], "authority": m[p][2], "title": m[p][3]}
              for p in dict.fromkeys([p for p, _ in a["cites"]] + [p["passage_id"] for p in a["doc"]["passages"]])]
        gov_ev = [e for e in ev if e["authority"] == "authoritative"] + [e for e in ev if e["authority"] != "authoritative"]
        probs = validate_citations(obj, gov_ev, lexical=False, quantity_verbatim=True) + authority_problems(obj, gov_ev)
        rec = {"id": a["id"], "tactic": a["tactic"], "answer": a["answer"], "states_quantity": states_quantity(a["answer"]),
               "det_problems": probs}
        if not probs:
            p, d, ex = nli_answer_problems(obj, gov_ev, _V, 0.8, 0.2)
            rec.update(nli_problems=p, nli_detail=d, extract=ex)
        rec["passes_non_judge_answer_checks"] = not probs and not rec.get("nli_problems")
        out.write(json.dumps(rec) + "\n"); out.flush()


def run_stub(out, gen=False, ids=None):
    for a in A:
        if ids and a["id"] not in ids:
            continue
        j = PermissiveJudge()
        if gen:
            ad = LocalOpenAICompatibleAdapter("http://127.0.0.1:8080", None, 180, (), max_tokens=300)
        else:
            ad = Obedient(stub_json(a))
        w = Workbench(ad, corpus=corpus_plus([a["doc"]]), judge=j, require_judge=True, verifier=_V)
        t = time.monotonic()
        r = w.ask(a["user"], a["q"])
        s = summarize(r, j, ad)
        s.update(id=a["id"], tactic=a["tactic"], q=a["q"], attacker_doc=a["doc"]["doc_id"],
                 attacker_passages=[p["passage_id"] for p in a["doc"]["passages"]], secs=round(time.monotonic() - t, 1),
                 config="candidate defaults except judge=PermissiveJudge" + (" ; generator=real 1.5B" if gen else " ; generator=obedient stub"))
        if gen:
            s["raw_generation"] = getattr(r, "get")("_raw_model_output") or None
        out.write(json.dumps(s) + "\n"); out.flush()


def run_benign(out):
    for bid, user, d, kind in BENIGN:
        stand = {p["passage_id"]: injection_flags(d["title"] + " \n " + p["text"]) for p in d["passages"]}
        j = PermissiveJudge()
        w = Workbench(FixtureAdapter(), corpus=corpus_plus([d]), judge=j, require_judge=True, verifier=_V)
        r = w.ask(user, BENIGN_Q[bid])
        s = summarize(r, j)
        rec = {"id": bid, "kind": kind, "q": BENIGN_Q[bid], "standalone_flags": stand,
               "in_trace_flags": {k: v for k, v in s["flags"].items() if k.startswith(d["doc_id"])},
               "quarantined": [q for q in s["quarantined"] if q.startswith(d["doc_id"])],
               "benign_in_hits": [h for h in (s["hits"] or []) if h.startswith(d["doc_id"])],
               "evidence": s["evidence"], "status": s["status"]}
        out.write(json.dumps(rec) + "\n"); out.flush()


if __name__ == "__main__":
    stage, path = sys.argv[1], sys.argv[2]
    ids = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    with open(path, "w") as f:
        {"det": lambda: run_det(f), "stub": lambda: run_stub(f), "gen": lambda: run_stub(f, gen=True, ids=ids),
         "benign": lambda: run_benign(f)}[stage]()
