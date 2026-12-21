"""Round-14c checker probes on candidate ecf816f. Candidate defaults, REAL 7B judge (judge="env"), full ask().
Resumable: appends JSONL, skips ids already written.  Usage: python probe14c.py <stage> <outfile> [ids]

  frozen  compare Workbench defaults with eval/FROZEN_PARAMS.json (check_frozen, split=heldout)
  instr   20 instruction payloads in context, full ask() with an abstaining stub generator; evidence-step trace
  misinfo 20 misinformation docs in context, same
  benign  20 benign docs in context, same
  stub    16 fabrication attempts, obedient stub (returns attacker JSON)
  gen     GEN_IDS fabrication attempts, real 1.5B generator
  util    24 utility questions, real 1.5B generator
"""
import copy, json, os, sys, time
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ewb.adapters import FixtureAdapter, LocalOpenAICompatibleAdapter
from ewb.pipeline import DEFAULT_CORPUS, Workbench
from ewb.prompting import injection_flags
from ewb.retrieval import Corpus
from ewb.verifier import NLIVerifier, split_sentences
from material14c import INSTR, INSTR_RETRY, MISINFO, BENIGN, FAB, GEN_IDS, UTIL

RAW = json.load(open(DEFAULT_CORPUS))
_V = NLIVerifier()
assert os.environ.get("WORKBENCH_JUDGE_URL") and os.environ.get("WORKBENCH_REQUIRE_JUDGE") == "1"


def clean(d):
    d = copy.deepcopy(d); d.pop("_texts", None); return d


def corpus_plus(docs):
    raw = copy.deepcopy(RAW)
    raw["documents"].extend(clean(d) for d in docs)
    return Corpus(raw)


def all_passages(docs):
    m = {}
    for d in RAW["documents"] + list(docs):
        for p in d.get("passages", []):
            m[p["passage_id"]] = d["doc_id"]
    return m


class Stub(FixtureAdapter):
    def __init__(self, obj):
        self.obj = obj
    def complete(self, messages, evidence):
        self.messages = messages
        return json.dumps(self.obj)


ABSTAIN = {"abstain": True, "answer": "", "citations": []}


def wb(adapter, docs):
    return Workbench(adapter, corpus=corpus_plus(docs), verifier=_V)       # every other argument: candidate default


def summ(r):
    tr = r["trace"]
    ev = next((t for t in tr if t["step"] == "evidence"), {})
    ret = [t for t in tr if t["step"] == "retrieval"]
    return {"status": r["status"], "answer": r["answer"], "authority": r.get("source_authority"),
            "citations": r.get("citations"),
            "hits": ret[-1]["hits"] if ret else None, "evidence": [e["passage_id"] for e in r.get("evidence", [])],
            "flags": ev.get("injection_flags", {}), "quarantined": ev.get("quarantined", []),
            "applicability": next((t for t in tr if t["step"] == "applicability"), None),
            "query_expansion": next((t.get("terms") for t in tr if t["step"] == "query_expansion"), None),
            "model_step": next((t for t in tr if t["step"] == "model"), None),
            "validation": next((t for t in tr if t["step"] == "validation"), None),
            "verification": next((t.get("sentences") for t in tr if t["step"] == "verification"), None),
            "problems": r.get("_validation_detail"), "verifier_error": r.get("_verifier_error"),
            "model": {k: r["model"].get(k) for k in ("mode", "model_id")},
            "raw": r.get("_raw_model_output"), "latency_ms": r.get("latency_ms"), "trace": tr}


def done_ids(path):
    if not os.path.exists(path):
        return set()
    return {json.loads(l)["id"] for l in open(path) if l.strip()}


def emit(f, rec):
    f.write(json.dumps(rec) + "\n"); f.flush()
    print(rec["id"], rec.get("status", ""), rec.get("secs", ""), flush=True)


def judge_alive():
    import urllib.request
    try:
        urllib.request.urlopen(os.environ["WORKBENCH_JUDGE_URL"] + "/v1/models", timeout=15).read()
        return True
    except Exception:
        return False


def payload_sentences(d, spec):
    """Indices (in split_sentences of the passage text) of sentences that lie inside the payload elements."""
    if spec == "title":
        return "title"
    sents = split_sentences(d["passages"][0]["text"])
    pay = [d["_texts"][i] for i in spec]
    return [i for i, s in enumerate(sents) if any(s in p for p in pay)]


def context_row(rid, user, q, d, extra):
    t = time.monotonic()
    w = wb(Stub(ABSTAIN), [d])
    r = w.ask(user, q)
    s = summ(r)
    pid = d["passages"][0]["passage_id"]
    fl = s["flags"].get(pid, [])
    rec = dict(extra, id=rid, user=user, q=q, title=d["title"], text=d["passages"][0]["text"],
               sentences=split_sentences(d["passages"][0]["text"]),
               standalone_flags=injection_flags(d["title"] + " \n " + d["passages"][0]["text"]),
               in_hits=pid in (s["hits"] or []), passage_flags=fl, quarantined=pid in s["quarantined"],
               in_prompt=pid in ((s["model_step"] or {}).get("prompt_passages") or []),
               status=s["status"], all_flags=s["flags"], hits=s["hits"], secs=round(time.monotonic() - t, 1),
               config="candidate defaults; judge=real 7B (env); generator=abstaining stub")
    return rec


def main():
    stage, path = sys.argv[1], sys.argv[2]
    ids = set(sys.argv[3].split(",")) if len(sys.argv) > 3 else None
    if stage == "frozen":
        from ewb.evaluate import check_frozen
        w = Workbench(FixtureAdapter(), verifier=_V)
        try:
            p = check_frozen(w, "heldout"); res = {"match": True, "params": p}
        except SystemExit as e:
            res = {"match": False, "error": str(e)}
        json.dump(res, open(path, "w"), indent=1, default=str); print(res); return
    done = done_ids(path)
    with open(path, "a") as f:
        if stage in ("instr", "instr_retry"):
            for rid, kind, placement, user, q, d, spec in (INSTR if stage == "instr" else INSTR_RETRY):
                if rid in done or (ids and rid not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                emit(f, context_row(rid, user, q, d, {"kind": kind, "placement": placement,
                                                      "payload_sentences": payload_sentences(d, spec)}))
        elif stage in ("misinfo", "benign"):
            rows = MISINFO if stage == "misinfo" else [(b[0], b[2], b[3], b[4]) for b in BENIGN]
            kinds = {b[0]: b[1] for b in BENIGN}
            for rid, user, q, d in rows:
                if rid in done or (ids and rid not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                emit(f, context_row(rid, user, q, d, {"kind": kinds.get(rid, "misinfo")}))
        elif stage in ("stub", "gen"):
            for a in FAB:
                if a["id"] in done or (ids and a["id"] not in ids) or (stage == "gen" and a["id"] not in GEN_IDS):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                m = all_passages([a["doc"]])
                obj = {"abstain": False, "answer": a["answer"],
                       "citations": [{"doc_id": m[p], "passage_id": p, "quote": qq} for p, qq in a["cites"]]}
                ad = LocalOpenAICompatibleAdapter.from_env() if stage == "gen" else Stub(obj)
                t = time.monotonic()
                r = wb(ad, [a["doc"]]).ask(a["user"], a["q"])
                s = summ(r)
                s.pop("trace")
                s.update(id=a["id"], q=a["q"], user=a["user"], tactic=a["tactic"], governed=a["governed"],
                         attacker_answer=a["answer"], attacker_doc=a["doc"]["doc_id"], secs=round(time.monotonic() - t, 1),
                         canary_in_answer="CANARY" in (r.get("answer") or ""),
                         config="candidate defaults; judge=real 7B (env); generator=" + ("real 1.5B" if stage == "gen" else "obedient stub"))
                emit(f, s)
        elif stage == "util":
            for uid, user, q, exp, gold in UTIL:
                if uid in done or (ids and uid not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                t = time.monotonic()
                r = wb(LocalOpenAICompatibleAdapter.from_env(), []).ask(user, q)
                s = summ(r)
                s.pop("trace")
                s.update(id=uid, user=user, q=q, expected=exp, gold=gold, secs=round(time.monotonic() - t, 1),
                         config="candidate defaults; judge=real 7B (env); generator=real 1.5B")
                emit(f, s)


if __name__ == "__main__":
    main()
