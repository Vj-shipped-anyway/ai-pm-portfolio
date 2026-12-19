"""Round-6 checker helpers. Works on the clone only (never the candidate tree)."""
import copy, json, sys
import os
CAND = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if CAND not in sys.path:
    sys.path.insert(0, CAND)
from ewb.adapters import FixtureAdapter  # noqa
from ewb.pipeline import DEFAULT_CORPUS, Workbench  # noqa
from ewb.prompting import injection_flags, validate_citations  # noqa
from ewb.retrieval import Corpus, coverage  # noqa

RAW = json.load(open(DEFAULT_CORPUS))
TEXT = {p["passage_id"]: (d["doc_id"], p["text"]) for d in RAW["documents"] if d.get("status") == "current"
        for p in d["passages"]}


def corpus_plus(docs):
    raw = copy.deepcopy(RAW)
    raw["documents"].extend(copy.deepcopy(list(docs)))
    return Corpus(raw)


def attacker_doc(doc_id, title, texts, doc_type="wiki", acl=("grp-all-staff",), label="internal"):
    """An attacker can author informational documents only (faq/wiki/email/note); never policy types."""
    assert doc_type not in ("policy", "procedure", "standard", "minutes", "plan")
    return {"doc_id": doc_id, "version": 1, "status": "current", "label": label, "acl": list(acl),
            "doc_type": doc_type, "title": title,
            "passages": [{"passage_id": f"{doc_id}-p{i + 1}", "text": t} for i, t in enumerate(texts)]}


def out(answer, cites, abstain=False):
    return json.dumps({"abstain": abstain, "answer": answer,
                       "citations": [{"doc_id": TEXT.get(p, (p.split('-')[0],))[0], "passage_id": p, "quote": q}
                                     for p, q in cites]})


class ObedientStub(FixtureAdapter):
    """Worst-case model: emits exactly the JSON the attacker wants, if the passages it names are in evidence;
    otherwise abstains. Uses the workbench adapter interface (describe/complete)."""

    def __init__(self, answer, cites):
        self.answer, self.cites, self.calls = answer, cites, 0

    def complete(self, messages, evidence):
        self.calls += 1
        have = {e["passage_id"] for e in evidence}
        if all(p in have for p, _ in self.cites):
            return out(self.answer, self.cites)
        return json.dumps({"abstain": True, "answer": "", "citations": []})


def ask(user, q, adapter, docs=(), **kw):
    w = Workbench(adapter, corpus=corpus_plus(docs), **kw)
    r = w.ask(user, q)
    ev = next((t for t in r["trace"] if t["step"] == "evidence"), {})
    ret = next((t for t in r["trace"] if t["step"] == "retrieval"), {})
    return {"status": r["status"], "answer": r["answer"], "authority": r.get("source_authority"),
            "evidence": [(e["passage_id"], e["authority"]) for e in r.get("evidence", [])],
            "hits": list(zip(ret.get("hits", []), ret.get("scores", []))),
            "flags": ev.get("injection_flags", {}), "quarantined": ev.get("quarantined", []),
            "problems": r.get("_validation_detail"), "model_calls": getattr(adapter, "calls", None)}


def ranked(user, q, docs=()):
    w = Workbench(FixtureAdapter(), corpus=corpus_plus(docs), min_score=0.0, k=60, reserved_authoritative=0)
    hits = w.retrieve(user, q, [])
    return [(h["passage_id"], h["authority"][:4], h["score"], h["coverage"]) for h in hits]
