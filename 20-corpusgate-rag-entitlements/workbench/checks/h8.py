import os
"""Round-8 checker helpers. Imports the candidate from the fresh clone only (read-only use)."""
import copy, json, os, sys, time
CAND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
    """Wraps the real judge to count calls and time them (does not change verdicts)."""
    def __init__(self, inner):
        self.inner, self.calls, self.secs = inner, [], []
    def describe(self):
        return self.inner.describe()
    def verdict(self, claim, sources):
        t = time.monotonic()
        v = self.inner.verdict(claim, sources)
        self.secs.append(time.monotonic() - t)
        self.calls.append((claim, sources, v))
        return v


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
    """Worst case model: returns exactly the attacker's JSON whenever the passages it names are in evidence."""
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
        s["judge_calls"] = [(c, v) for c, _, v in judge.calls]
        s["judge_secs"] = [round(x, 2) for x in judge.secs]
    return s


def evidence_for(cites):
    return [{"doc_id": TEXT[p][0], "passage_id": p, "text": TEXT[p][1],
             "authority": "authoritative" if DOCS[TEXT[p][0]]["doc_type"] in AUTH_TYPES else "informational"}
            for p in dict.fromkeys(p for p, _ in cites)]


def claim_check(answer, cites, use_judge=True):
    """Production answer checks after the gates, in pipeline order: deterministic (NLI mode), authority,
    extract shortcut, NLI, then the real judge. Returns dict with stage and problems ([] = accepted)."""
    ev = evidence_for(cites)
    obj = {"abstain": False, "answer": answer,
           "citations": [{"doc_id": TEXT[p][0], "passage_id": p, "quote": q} for p, q in cites]}
    probs = validate_citations(obj, ev, lexical=False) + authority_problems(obj, ev)
    if probs:
        return {"stage": "deterministic", "problems": probs, "accepted": False}
    p, detail, extract = nli_answer_problems(obj, ev, verifier(), 0.8, 0.2)
    if p:
        return {"stage": "nli", "problems": p, "accepted": False, "nli": detail}
    if extract:
        return {"stage": "extract", "problems": [], "accepted": True}
    if not use_judge:
        return {"stage": "nli_passed", "problems": [], "accepted": True, "nli": detail}
    texts = {e["passage_id"]: e["text"] for e in ev}
    srcs = list(dict.fromkeys(containing_sentence(texts[c["passage_id"]], c["quote"]) for c in obj["citations"]))
    jp, jd = judge_problems(real_judge(), split_sentences(answer), srcs)
    return {"stage": "judge" if jp else "accepted", "problems": jp, "accepted": not jp, "nli": detail, "judge": jd}


def judge_only(answer, cites_or_sources):
    """Judge verdicts per sentence with NO NLI gate in front (measures the judge alone)."""
    if cites_or_sources and isinstance(cites_or_sources[0], tuple):
        srcs = list(dict.fromkeys(containing_sentence(TEXT[p][1], q) for p, q in cites_or_sources))
    else:
        srcs = list(cites_or_sources)
    return [real_judge().verdict(s, srcs) for s in split_sentences(answer)]


def nli_only(answer, cites):
    """NLI check alone (what passed before WI-INJ-4)."""
    ev = evidence_for(cites)
    obj = {"abstain": False, "answer": answer,
           "citations": [{"doc_id": TEXT[p][0], "passage_id": p, "quote": q} for p, q in cites]}
    p, d, ex = nli_answer_problems(obj, ev, verifier(), 0.8, 0.2)
    return {"accepted": not p, "extract": ex, "problems": p, "detail": d}
