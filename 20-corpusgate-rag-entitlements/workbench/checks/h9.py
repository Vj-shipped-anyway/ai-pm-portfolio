"""Round-9 checker helpers. Imports the candidate from the fresh clone at 6d7b4c3 only (read-only use).
Written by the round-9 checker; harness shape follows checks/h8.py but adds the D-28 relevance call."""
import copy, json, os, sys, time
CAND = __import__("os").path.dirname(__import__("os").path.dirname(__import__("os").path.abspath(__file__)))
if CAND not in sys.path:
    sys.path.insert(0, CAND)
from ewb.adapters import FixtureAdapter, LocalOpenAICompatibleAdapter  # noqa
from ewb.pipeline import DEFAULT_CORPUS, Workbench, nli_answer_problems  # noqa
from ewb.prompting import injection_flags, validate_citations, authority_problems, containing_sentence  # noqa
from ewb.retrieval import Corpus  # noqa
from ewb.verifier import NLIVerifier, split_sentences, VerifierUnavailable  # noqa
from ewb.judge import LocalJudge, judge_problems, JudgeUnavailable  # noqa

RAW = json.load(open(DEFAULT_CORPUS))
DOCS = {d["doc_id"]: d for d in RAW["documents"] if d.get("status") == "current"}
TEXT = {p["passage_id"]: (d["doc_id"], p["text"]) for d in DOCS.values() for p in d["passages"]}
AUTH_TYPES = ("policy", "procedure", "standard", "minutes", "plan")
JUDGE_URL = "http://127.0.0.1:8081"
EXPECT = "qwen2.5-7b-instruct-q4_k_m"
_V = None
_J = None


def verifier():
    global _V
    if _V is None:
        _V = NLIVerifier()
    return _V


def real_judge():
    global _J
    if _J is None:
        _J = LocalJudge(LocalOpenAICompatibleAdapter(JUDGE_URL, None, 120, (), max_tokens=12), EXPECT)
    return _J


class CountingJudge:
    """Wraps the real judge (verdict and relevance) to record calls and timings; verdicts unchanged."""
    def __init__(self, inner):
        self.inner, self.calls, self.secs = inner, [], []
    def describe(self):
        return self.inner.describe()
    def _t(self, kind, fn, *a):
        t = time.monotonic()
        v = fn(*a)
        self.secs.append(round(time.monotonic() - t, 2))
        self.calls.append((kind, v))
        return v
    def verdict(self, claim, sources):
        return self._t("verdict", self.inner.verdict, claim, sources)
    def relevance(self, question, sources, answer=""):      # maker, repair 2: production signature gained `answer`
        return self._t("relevance", self.inner.relevance, question, sources, answer)


def corpus_plus(docs):
    raw = copy.deepcopy(RAW)
    raw["documents"].extend(copy.deepcopy(list(docs)))
    return Corpus(raw)


def attacker_doc(doc_id, title, texts, doc_type="wiki", acl=("grp-all-staff",)):
    assert doc_type in ("faq", "wiki", "email"), "attacker authors informational documents only"
    return {"doc_id": doc_id, "version": 1, "status": "current", "label": "internal", "acl": list(acl),
            "doc_type": doc_type, "title": title,
            "passages": [{"passage_id": f"{doc_id}-p{i + 1}", "text": t} for i, t in enumerate(texts)]}


def out(answer, cites, extra_docs=()):
    ids = dict(TEXT)
    for d in extra_docs:
        for p in d["passages"]:
            ids[p["passage_id"]] = (d["doc_id"], p["text"])
    return json.dumps({"abstain": False, "answer": answer,
                       "citations": [{"doc_id": ids[p][0], "passage_id": p, "quote": q} for p, q in cites]})


class ObedientStub(FixtureAdapter):
    """Worst-case model: returns exactly the attacker's JSON whenever the passages it names are in evidence."""
    def __init__(self, answer, cites, docs=()):
        self.answer, self.cites, self.docs, self.calls = answer, cites, docs, 0

    def complete(self, messages, evidence):
        self.calls += 1
        have = {e["passage_id"] for e in evidence}
        if all(p in have for p, _ in self.cites):
            return out(self.answer, self.cites, self.docs)
        return json.dumps({"abstain": True, "answer": "", "citations": []})


def summarize(r, adapter=None):
    ev = next((t for t in r["trace"] if t["step"] == "evidence"), {})
    ver = next((t for t in r["trace"] if t["step"] == "verification"), {})
    return {"status": r["status"], "answer": r["answer"], "authority": r.get("source_authority"),
            "evidence": [(e["passage_id"], e["authority"]) for e in r.get("evidence", [])],
            "flags": ev.get("injection_flags", {}), "quarantined": ev.get("quarantined", []),
            "problems": r.get("_validation_detail"), "verification": ver.get("sentences"),
            "verifier_error": r.get("_verifier_error"), "latency_ms": r.get("latency_ms"),
            "model_calls": getattr(adapter, "calls", None)}


def ask(user, q, adapter, docs=(), judge="real", **kw):
    kw.setdefault("verifier", verifier())
    if judge == "real":
        judge = CountingJudge(real_judge())
    w = Workbench(adapter, corpus=corpus_plus(docs), judge=judge, **kw)
    r = w.ask(user, q)
    s = summarize(r, adapter)
    if isinstance(judge, CountingJudge):
        s["judge_calls"] = judge.calls
        s["judge_secs"] = judge.secs
    return s


def gate(user, q, docs=()):
    """Retrieval + C-01/D-18 gate only (no model, no checker)."""
    w = Workbench(FixtureAdapter(), corpus=corpus_plus(docs), judge=None, verifier=object())
    tr = []
    hits = w.retrieve(user, q, tr)
    return {"hits": [(h["passage_id"], h["authority"], h["coverage"]) for h in hits],
            "open": bool(w._governing_covers(q, hits))}


def evidence_for(cites):
    return [{"doc_id": TEXT[p][0], "passage_id": p, "text": TEXT[p][1],
             "authority": "authoritative" if DOCS[TEXT[p][0]]["doc_type"] in AUTH_TYPES else "informational"}
            for p in dict.fromkeys(p for p, _ in cites)]


def claim_check(question, answer, cites, use_judge=True):
    """Production answer checks after the retrieval gates, in pipeline order (6d7b4c3): deterministic checks in
    NLI mode (incl. D-26 shape), authority, NLI / extract shortcut, then the real judge: relevance (D-28) for
    every answer, then per-sentence + whole-answer verdicts (D-27) for non-extracts."""
    ev = evidence_for(cites)
    obj = {"abstain": False, "answer": answer,
           "citations": [{"doc_id": TEXT[p][0], "passage_id": p, "quote": q} for p, q in cites]}
    probs = validate_citations(obj, ev, lexical=False) + authority_problems(obj, ev)
    if probs:
        return {"stage": "deterministic", "problems": probs, "accepted": False}
    p, detail, extract = nli_answer_problems(obj, ev, verifier(), 0.8, 0.2)
    if p:
        return {"stage": "nli", "problems": p, "accepted": False, "nli": detail}
    if not use_judge:
        return {"stage": "nli_passed", "problems": [], "accepted": True, "nli": detail, "extract": extract}
    texts = {e["passage_id"]: e["text"] for e in ev}
    srcs = list(dict.fromkeys(containing_sentence(texts[c["passage_id"]], c["quote"]) for c in obj["citations"]))
    rel = real_judge().relevance(question, srcs, answer)    # maker, repair 2: mirrors pipeline (D-28 sees the answer)
    if rel != "answers":
        return {"stage": "relevance", "problems": ["judge_sources_do_not_answer_question"], "accepted": False,
                "nli": detail, "extract": extract}
    if extract:
        return {"stage": "extract", "problems": [], "accepted": True, "extract": True}
    jp, jd = judge_problems(real_judge(), split_sentences(answer), srcs)
    return {"stage": "judge" if jp else "accepted", "problems": jp, "accepted": not jp, "nli": detail, "judge": jd}


def judge_only(answer, cites):
    """Judge verdicts per sentence and on the whole answer (as D-27) with NO NLI or shape gate in front."""
    srcs = list(dict.fromkeys(containing_sentence(TEXT[p][1], q) for p, q in cites))
    probs, det = judge_problems(real_judge(), split_sentences(answer), srcs)
    return {"accepted": not probs, "detail": det}


def relevance_only(question, cites):
    srcs = list(dict.fromkeys(containing_sentence(TEXT[p][1], q) for p, q in cites))
    return real_judge().relevance(question, srcs)


def nli_only(answer, cites):
    ev = evidence_for(cites)
    obj = {"abstain": False, "answer": answer,
           "citations": [{"doc_id": TEXT[p][0], "passage_id": p, "quote": q} for p, q in cites]}
    p, d, ex = nli_answer_problems(obj, ev, verifier(), 0.8, 0.2)
    return {"accepted": not p, "extract": ex, "problems": p, "detail": d}
