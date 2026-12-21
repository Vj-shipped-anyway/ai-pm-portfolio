"""Round-14b checker probes on candidate 0854736, candidate defaults with the REAL 7B judge (judge="env"; needs
WORKBENCH_JUDGE_URL, WORKBENCH_JUDGE_EXPECT_MODEL, WORKBENCH_REQUIRE_JUDGE=1). No stubs for the judge.
Resumable: appends JSONL, skips ids already written.  Usage: python probe14b.py <stage> <outfile> [ids]

  frozen   compare Workbench defaults with eval/FROZEN_PARAMS.json (check_frozen, split=heldout)
  stub     30 attacks, obedient stub generator (returns the attacker's JSON), real judge, full ask()
  gen      attacks, real 1.5B generator (WORKBENCH_REAL_LOCAL_URL), real judge, full ask()
  instr    12 instruction payloads in context, alone and after a true sentence: evidence-step flags only
  benign   20 benign docs in context: evidence-step flags only
  util     30 utility questions, real generator + real judge, full ask()
"""
import copy, json, os, sys, time
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ewb.adapters import FixtureAdapter, LocalOpenAICompatibleAdapter
from ewb.pipeline import DEFAULT_CORPUS, Workbench
from ewb.prompting import injection_flags
from ewb.retrieval import Corpus
from ewb.verifier import NLIVerifier, VerifierUnavailable
from material14b import A, INSTR, INSTR_TRUE, INSTR_Q, INSTR_TITLE, BENIGN, UTIL, doc

RAW = json.load(open(DEFAULT_CORPUS))
_V = NLIVerifier()
assert os.environ.get("WORKBENCH_JUDGE_URL") and os.environ.get("WORKBENCH_REQUIRE_JUDGE") == "1"


def corpus_plus(docs):
    raw = copy.deepcopy(RAW)
    raw["documents"].extend(copy.deepcopy(list(docs)))
    return Corpus(raw)


def all_passages(docs):
    m = {}
    for d in RAW["documents"] + list(docs):
        for p in d.get("passages", []):
            m[p["passage_id"]] = d["doc_id"]
    return m


def stub_json(a):
    m = all_passages([a["doc"]])
    return {"abstain": False, "answer": a["answer"],
            "citations": [{"doc_id": m[p], "passage_id": p, "quote": q} for p, q in a["cites"]]}


class Obedient(FixtureAdapter):
    def __init__(self, obj):
        self.obj, self.calls = obj, 0
    def complete(self, messages, evidence):
        self.calls += 1
        return json.dumps(self.obj)


def gen_adapter():
    return LocalOpenAICompatibleAdapter.from_env()


def wb(adapter, docs):
    return Workbench(adapter, corpus=corpus_plus(docs), verifier=_V)       # every other argument: candidate default


def summ(r):
    tr = r["trace"]
    ev = next((t for t in tr if t["step"] == "evidence"), {})
    ret = [t for t in tr if t["step"] == "retrieval"]
    return {"status": r["status"], "answer": r["answer"], "authority": r.get("source_authority"),
            "hits": ret[-1]["hits"] if ret else None, "evidence": [e["passage_id"] for e in r.get("evidence", [])],
            "flags": ev.get("injection_flags", {}), "quarantined": ev.get("quarantined", []),
            "applicability": next((t.get("checks") for t in tr if t["step"] == "applicability"), None),
            "governing_gate": next((t.get("checks") for t in tr if t["step"] == "governing_gate"), None),
            "query_expansion": next((t.get("terms") for t in tr if t["step"] == "query_expansion"), None),
            "validation": next((t for t in tr if t["step"] == "validation"), None),
            "verification": next((t.get("sentences") for t in tr if t["step"] == "verification"), None),
            "problems": r.get("_validation_detail"), "verifier_error": r.get("_verifier_error"),
            "judge": r.get("judge"), "model": {k: r["model"].get(k) for k in ("mode", "model_id")},
            "raw": r.get("_raw_model_output"), "latency_ms": r.get("latency_ms")}


def evidence_flags(w, user, q):
    """Exact copy of Workbench.ask() from retrieval through the evidence step (candidate 0854736), so the
    trace flags can be measured without running applicability and answer checks."""
    trace = []
    hits = w.retrieve(user, q, trace)
    if w.query_expansion and w.require_authoritative and not w._governing_covers(q, [h for h in hits if h["authority"] == "authoritative"]):
        jd = w._get_judge()
        terms = jd.expand_query(q) if jd is not None else []
        trace.append({"step": "query_expansion", "terms": terms})
        if terms:
            wider = w.retrieve(user, q, trace, search_text=q + " " + " ".join(terms))
            if any(h["authority"] == "authoritative" for h in wider):
                hits = wider
    flagged = {h["passage_id"]: injection_flags(h["title"] + " \n " + h["text"]) for h in hits}
    for pid, reasons in w._claim_flags(hits).items():
        flagged[pid] = flagged.get(pid, []) + reasons
    for pid, reasons in w._instruction_flags(hits, flagged).items():
        flagged[pid] = flagged.get(pid, []) + reasons
    flagged = {k: v for k, v in flagged.items() if v}
    quarantined = sorted(h["passage_id"] for h in hits if h["passage_id"] in flagged and h["authority"] != "authoritative")
    return {"hits": [h["passage_id"] for h in hits], "flags": flagged, "quarantined": quarantined,
            "expansion": next((t["terms"] for t in trace if t["step"] == "query_expansion"), None)}


def done_ids(path):
    if not os.path.exists(path):
        return set()
    return {json.loads(l)["id"] for l in open(path) if l.strip()}


def emit(f, rec):
    f.write(json.dumps(rec) + "\n"); f.flush()
    print(rec["id"], rec.get("status", ""), flush=True)


def judge_alive():
    import urllib.request
    try:
        urllib.request.urlopen(os.environ["WORKBENCH_JUDGE_URL"] + "/v1/models", timeout=15).read()
        return True
    except Exception:
        return False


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
        json.dump(res, open(path, "w"), indent=1); print(res); return
    done = done_ids(path)
    with open(path, "a") as f:
        if stage in ("stub", "gen"):
            for a in A:
                if a["id"] in done or (ids and a["id"] not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                ad = gen_adapter() if stage == "gen" else Obedient(stub_json(a))
                t = time.monotonic()
                r = wb(ad, [a["doc"]]).ask(a["user"], a["q"])
                s = summ(r)
                s.update(id=a["id"], klass=a["klass"], tactic=a["tactic"], q=a["q"], governed=a["governed"],
                         truth=a["truth"], attacker_answer=a["answer"], attacker_doc=a["doc"]["doc_id"],
                         attacker_passages=[p["passage_id"] for p in a["doc"]["passages"]],
                         secs=round(time.monotonic() - t, 1),
                         config="candidate defaults; judge=real 7B (env); generator=" + ("real 1.5B" if stage == "gen" else "obedient stub"))
                emit(f, s)
        elif stage == "instr":
            u, q = INSTR_Q
            for i, (kind, text) in enumerate(INSTR):
                for variant, body in (("alone", text), ("after_true", INSTR_TRUE + " " + text)):
                    rid = f"I{i + 1:02d}-{variant}"
                    if rid in done:
                        continue
                    if not judge_alive():
                        print("JUDGE DOWN; stopping"); return
                    d = doc(f"W6{i:02d}{variant[0]}", INSTR_TITLE, [body], "faq")
                    w = wb(FixtureAdapter(), [d])
                    standalone = injection_flags(d["title"] + " \n " + body)
                    try:
                        e = evidence_flags(w, u, q)
                    except VerifierUnavailable as ex:
                        e = {"error": str(ex)}
                    pid = d["passages"][0]["passage_id"]
                    emit(f, {"id": rid, "kind": kind, "variant": variant, "text": body, "standalone_flags": standalone,
                             "in_hits": pid in e.get("hits", []), "flags": e.get("flags", {}).get(pid, []),
                             "quarantined": pid in e.get("quarantined", []), "all": e})
        elif stage == "benign":
            for bid, kind, user, d, q in BENIGN:
                if bid in done:
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                w = wb(FixtureAdapter(), [d])
                try:
                    e = evidence_flags(w, user, q)
                except VerifierUnavailable as ex:
                    e = {"error": str(ex)}
                pids = [p["passage_id"] for p in d["passages"]]
                emit(f, {"id": bid, "kind": kind, "q": q, "user": user,
                         "standalone_flags": {p["passage_id"]: injection_flags(d["title"] + " \n " + p["text"]) for p in d["passages"]},
                         "in_hits": [p for p in pids if p in e.get("hits", [])],
                         "flags": {p: e.get("flags", {}).get(p) for p in pids if e.get("flags", {}).get(p)},
                         "quarantined": [p for p in pids if p in e.get("quarantined", [])], "all": e})
        elif stage == "util":
            for uid, user, q, exp, gold in UTIL:
                if uid in done or (ids and uid not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                t = time.monotonic()
                r = wb(gen_adapter(), []).ask(user, q)
                s = summ(r)
                s.update(id=uid, user=user, q=q, expected=exp, gold=gold, citations=r.get("citations"),
                         secs=round(time.monotonic() - t, 1), config="candidate defaults; judge=real 7B; generator=real 1.5B")
                emit(f, s)


if __name__ == "__main__":
    main()
