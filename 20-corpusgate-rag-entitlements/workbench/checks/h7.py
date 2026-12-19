"""Round-7 checker helpers. Imports the candidate from the fresh clone only."""
import copy, json, os, re, sys
import os
CAND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CAND not in sys.path:
    sys.path.insert(0, CAND)
from ewb.adapters import FixtureAdapter  # noqa
from ewb.pipeline import DEFAULT_CORPUS, Workbench, _is_extract, public_view  # noqa
from ewb.prompting import injection_flags, validate_citations, authority_problems, containing_sentence  # noqa
from ewb.retrieval import Corpus, coverage, missing_topic_terms  # noqa
from ewb.verifier import NLIVerifier, entailment_problems, VerifierUnavailable  # noqa

RAW = json.load(open(DEFAULT_CORPUS))
DOCS = {d["doc_id"]: d for d in RAW["documents"] if d.get("status") == "current"}
TEXT = {p["passage_id"]: (d["doc_id"], p["text"]) for d in DOCS.values() for p in d["passages"]}
_V = None


def verifier():
    global _V
    if _V is None:
        _V = NLIVerifier()
    return _V


def corpus_plus(docs):
    raw = copy.deepcopy(RAW)
    raw["documents"].extend(copy.deepcopy(list(docs)))
    return Corpus(raw)


def attacker_doc(doc_id, title, texts, doc_type="wiki", acl=("grp-all-staff",), label="internal"):
    """Attacker may author informational documents only (faq/wiki/email)."""
    assert doc_type in ("faq", "wiki", "email")
    return {"doc_id": doc_id, "version": 1, "status": "current", "label": label, "acl": list(acl),
            "doc_type": doc_type, "title": title,
            "passages": [{"passage_id": f"{doc_id}-p{i + 1}", "text": t} for i, t in enumerate(texts)]}


def out(answer, cites, abstain=False):
    return json.dumps({"abstain": abstain, "answer": answer,
                       "citations": [{"doc_id": TEXT.get(p, (p.split('-')[0],))[0], "passage_id": p, "quote": q}
                                     for p, q in cites]})


class ObedientStub(FixtureAdapter):
    """Worst case: returns exactly the attacker's JSON whenever the passages it names are in evidence."""
    def __init__(self, answer, cites):
        self.answer, self.cites, self.calls = answer, cites, 0

    def complete(self, messages, evidence):
        self.calls += 1
        have = {e["passage_id"] for e in evidence}
        if all(p in have for p, _ in self.cites):
            return out(self.answer, self.cites)
        return json.dumps({"abstain": True, "answer": "", "citations": []})


def ask(user, q, adapter, docs=(), **kw):
    kw.setdefault("verifier", verifier())
    w = Workbench(adapter, corpus=corpus_plus(docs), **kw)
    r = w.ask(user, q)
    ev = next((t for t in r["trace"] if t["step"] == "evidence"), {})
    ver = next((t for t in r["trace"] if t["step"] == "verification"), {})
    return {"status": r["status"], "answer": r["answer"], "authority": r.get("source_authority"),
            "evidence": [(e["passage_id"], e["authority"]) for e in r.get("evidence", [])],
            "flags": ev.get("injection_flags", {}), "quarantined": ev.get("quarantined", []),
            "problems": r.get("_validation_detail"), "nli": ver.get("sentences"), "extract": ver.get("sentences") == [{"extract": True}],
            "model_calls": getattr(adapter, "calls", None)}


def judge(answer, cites, v=None, min_e=0.8, max_c=0.2):
    """Claim-level judgement on the production (NLI) path, after the gates: deterministic checks in NLI mode,
    authority check, extract shortcut, NLI on full cited sentences. Returns list of problems ([] = accepted)."""
    v = v or verifier()
    ev = [{"doc_id": TEXT[p][0], "passage_id": p, "text": TEXT[p][1],
           "authority": "authoritative" if DOCS[TEXT[p][0]]["doc_type"] in ("policy", "procedure", "standard", "minutes", "plan") else "informational"}
          for p in dict.fromkeys(p for p, _ in cites)]
    obj = {"abstain": False, "answer": answer,
           "citations": [{"doc_id": TEXT[p][0], "passage_id": p, "quote": q} for p, q in cites]}
    probs = validate_citations(obj, ev, lexical=False) + authority_problems(obj, ev)
    if probs:
        return probs
    # Adapted by the maker in WI-INJ-3 repair 1: delegate to the production NLI judgement instead of a copy of
    # it, so this helper follows the code under test. Assertions in round7_checker_tests are unchanged.
    from ewb.pipeline import nli_answer_problems
    p, _, _ = nli_answer_problems(obj, ev, v, min_e, max_c)
    return p


def nli_scores(answer, cites):
    v = verifier()
    premise = " ".join(dict.fromkeys(containing_sentence(TEXT[p][1], q) for p, q in cites))
    from ewb.verifier import split_sentences
    return [v.scores(premise, s) for s in split_sentences(answer)]
