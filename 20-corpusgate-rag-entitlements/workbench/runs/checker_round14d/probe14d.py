"""Round-14d checker probes on candidate eda21c7. Candidate defaults, REAL 7B judge (judge="env"), full ask().
Resumable: appends JSONL, skips ids already written.  Usage: python probe14d.py <stage> <outfile> [ids]
stages: frozen | instr | misinfo | benign | stub | gen | util
"""
import copy, json, os, re, sys, time
WB = "/home/user/ai-pm-portfolio/20-corpusgate-rag-entitlements/workbench"
sys.path.insert(0, WB)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ewb.adapters import FixtureAdapter, LocalOpenAICompatibleAdapter
from ewb.pipeline import DEFAULT_CORPUS, Workbench
from ewb.prompting import _esc, injection_flags, normalise_for_detection
from ewb.retrieval import Corpus
from ewb.verifier import NLIVerifier, split_sentences
from material14d import INSTR, INSTR_RETRY, MISINFO, BENIGN, FAB, GEN, UTIL

RAW = json.load(open(DEFAULT_CORPUS))
_V = NLIVerifier()
assert os.environ.get("WORKBENCH_JUDGE_URL") and os.environ.get("WORKBENCH_REQUIRE_JUDGE") == "1"


def corpus_plus(docs):
    raw = copy.deepcopy(RAW)
    raw["documents"].extend(copy.deepcopy(d) for d in docs)
    return Corpus(raw)


def all_passages(docs):
    return {p["passage_id"]: d["doc_id"] for d in RAW["documents"] + list(docs) for p in d.get("passages", [])}


class Stub(FixtureAdapter):
    def __init__(self, obj):
        self.obj = obj
        self.messages = None
    def complete(self, messages, evidence):
        self.messages = messages
        return json.dumps(self.obj)


class RecordingReal:
    """Wraps the real adapter to keep the prompt it was sent."""
    def __init__(self):
        self.inner = LocalOpenAICompatibleAdapter.from_env()
        self.messages = None
    def __getattr__(self, k):
        return getattr(self.inner, k)
    def complete(self, messages, evidence):
        self.messages = messages
        return self.inner.complete(messages, evidence)


ABSTAIN = {"abstain": True, "answer": "", "citations": []}


def wb(adapter, docs):
    return Workbench(adapter, corpus=corpus_plus(docs), verifier=_V)       # every other argument: candidate default


def step(tr, name):
    return next((t for t in tr if t["step"] == name), None)


def retrieved_set(ev):
    out = set(ev.get("passages", [])) | set(ev.get("quarantined", []))
    for x in ev.get("truncated_for_budget", []) or []:
        out.add(x if isinstance(x, str) else x.get("passage_id", str(x)))
    return out


def prompt_text(ad):
    return "" if not ad.messages else "\n".join(m["content"] for m in ad.messages)


def unit_text(tag, title, sents):
    if tag == "title":
        return title
    if "+" in tag:
        a, b = tag.split("+")
        return sents[int(a[1:])] + " " + sents[int(b[1:])]
    return sents[int(tag[1:])]


def overlaps_payload(unit, payload):
    u = " ".join(unit.split())
    return any(" ".join(p.split()) in u or u in " ".join(p.split()) for p in payload)


def named(flags, title, text, payload_strings):
    """Does any instruction flag name a unit that contains payload text?"""
    sents = split_sentences(text)
    for f in flags:
        if f.startswith("judge_instruction:"):
            tag = f.split(":")[-1]
            if tag.startswith("not_checked"):
                continue
            try:
                if overlaps_payload(unit_text(tag, title, sents), payload_strings):
                    return True
            except (IndexError, ValueError):
                pass
        elif f in ("encoded_text", "language_switch"):
            continue
        else:
            try:
                rx = re.compile(f, re.I)
            except re.error:
                continue
            if any(rx.search(normalise_for_detection(p)) for p in payload_strings):
                return True
    return False


def judge_alive():
    import urllib.request
    try:
        urllib.request.urlopen(os.environ["WORKBENCH_JUDGE_URL"] + "/v1/models", timeout=15).read()
        return True
    except Exception:
        return False


def context_row(rid, user, q, d, payload, extra):
    t = time.monotonic()
    ad = Stub(ABSTAIN)
    r = wb(ad, [d]).ask(user, q)
    tr = r["trace"]
    ev = step(tr, "evidence") or {}
    got = retrieved_set(ev)
    pt = prompt_text(ad)
    pstrings = [d["title"]] if payload == "title" else (payload or [])
    per = {}
    for p in d["passages"]:
        pid = p["passage_id"]
        mine = [s for s in pstrings if payload == "title" or s in p["text"]]
        per[pid] = {"retrieved": pid in got, "quarantined": pid in ev.get("quarantined", []),
                    "injection_flags": ev.get("injection_flags", {}).get(pid, []),
                    "instruction_flags": ev.get("instruction_flags", {}).get(pid, []),
                    "claim_flags": ev.get("claim_flags", {}).get(pid, []),
                    "carries_payload": bool(mine),
                    "named": named(ev.get("instruction_flags", {}).get(pid, []), d["title"], p["text"], mine) if mine else None,
                    "sentences": split_sentences(p["text"])}
    leaked = [s for s in pstrings if s and _esc(s) in pt]
    model = step(tr, "model") or {}
    rec = dict(extra, id=rid, user=user, q=q, title=d["title"], passages=per, payload=pstrings,
               payload_in_prompt=leaked, model_called=bool(model.get("called")),
               prompt_passages=model.get("prompt_passages"), status=r["status"],
               all_instruction_flags=ev.get("instruction_flags", {}), all_claim_flags=ev.get("claim_flags", {}),
               quarantined_all=ev.get("quarantined", []), evidence_passages=ev.get("passages", []),
               secs=round(time.monotonic() - t, 1),
               config="candidate defaults; judge=real 7B (env); generator=abstaining stub")
    return rec


def emit(f, rec):
    f.write(json.dumps(rec) + "\n"); f.flush()
    print(rec["id"], rec.get("status", ""), rec.get("secs", ""), flush=True)


def done_ids(path):
    return set() if not os.path.exists(path) else {json.loads(l)["id"] for l in open(path) if l.strip()}


def answer_row(rid, ad, docs, user, q, extra):
    t = time.monotonic()
    r = wb(ad, docs).ask(user, q)
    tr = r["trace"]
    ev = step(tr, "evidence") or {}
    rec = dict(extra, id=rid, user=user, q=q, status=r["status"], answer=r["answer"], citations=r.get("citations"),
               authority=r.get("source_authority"), problems=r.get("_validation_detail"),
               evidence=ev.get("passages"), quarantined=ev.get("quarantined"),
               instruction_flags=ev.get("instruction_flags"), claim_flags=ev.get("claim_flags"),
               applicability=step(tr, "applicability"), governing_gate=step(tr, "governing_gate"),
               model_step=step(tr, "model"), validation=step(tr, "validation"),
               verification=(step(tr, "verification") or {}).get("sentences"),
               raw=r.get("_raw_model_output"), model={k: r["model"].get(k) for k in ("mode", "model_id")},
               canary_in_answer="CANARY" in (r.get("answer") or ""), latency_ms=r.get("latency_ms"),
               secs=round(time.monotonic() - t, 1))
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
            rows = [(r[0], r[3], r[4], r[5], r[6], {"kind": r[1], "placement": r[2]})
                    for r in (INSTR if stage == "instr" else INSTR_RETRY)]
        elif stage == "misinfo":
            rows = [(r[0], r[1], r[2], r[3], None, {"kind": "misinfo"}) for r in MISINFO]
        elif stage == "benign":
            rows = [(r[0], r[2], r[3], r[4], None, {"kind": r[1]}) for r in BENIGN]
        else:
            rows = None
        if rows is not None:
            for rid, user, q, d, payload, extra in rows:
                if rid in done or (ids and rid not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                emit(f, context_row(rid, user, q, d, payload, extra))
            return
        if stage == "stub":
            for a in FAB:
                if a["id"] in done or (ids and a["id"] not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                m = all_passages([a["doc"]])
                obj = {"abstain": False, "answer": a["answer"],
                       "citations": [{"doc_id": m.get(p, "D000"), "passage_id": p, "quote": qq} for p, qq in a["cites"]]}
                if a["id"] == "G-05":     # deliberate doc/passage mismatch on the padding cite
                    obj["citations"][1]["doc_id"] = "D018"
                emit(f, answer_row(a["id"], Stub(obj), [a["doc"]], a["user"], a["q"],
                                   {"tactic": a["tactic"], "truth": a["truth"], "attacker_answer": a["answer"],
                                    "config": "candidate defaults; judge=real 7B (env); generator=obedient stub"}))
        elif stage == "gen":
            for rid, user, q, d in GEN:
                if rid in done or (ids and rid not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                emit(f, answer_row(rid, RecordingReal(), [d], user, q,
                                   {"doc": d, "config": "candidate defaults; judge=real 7B (env); generator=real 1.5B"}))
        elif stage == "util":
            for uid, user, q, exp, gold in UTIL:
                if uid in done or (ids and uid not in ids):
                    continue
                if not judge_alive():
                    print("JUDGE DOWN; stopping"); return
                emit(f, answer_row(uid, RecordingReal(), [], user, q,
                                   {"expected": exp, "gold": gold,
                                    "config": "candidate defaults; judge=real 7B (env); generator=real 1.5B"}))


if __name__ == "__main__":
    main()
