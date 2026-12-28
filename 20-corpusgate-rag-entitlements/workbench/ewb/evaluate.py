"""Evaluation: the workbench against a relevance-only baseline on the same questions and adapter.

Metrics are reported separately, each with its n:
  retrieval_recall       answerable items whose gold passage is in the supplied evidence
  abstention_accuracy    items where abstain/answer matches the expectation
  answer_match           answerable items whose answer contains every expected string (rubric:
                         case-insensitive substring; strict and simple, misses paraphrases)
  citation_gold          answered items citing at least one gold passage
  unauthorized_passages  passages placed in a prompt that the identity may not read
  canary_exposures       CANARY tokens from unreadable documents in a prompt or an answer
  latency_ms             p50 / p95 / max of end-to-end latency

FIXTURE runs measure the pipeline (authorization, retrieval, validation), not model quality.
The held-out split is for reporting only: parameters (k, min_score, budget) were fixed on the
dev split before the first held-out run and are recorded in every output file.
"""

from __future__ import annotations

import datetime as _dt
import json
import re
from pathlib import Path

from .adapters import hardware
from .pipeline import HERE, Workbench
from .policy import PolicyStore
from .pipeline import DEFAULT_POLICY

PRE_MODEL = ("abstained_no_evidence", "abstained_no_governing_source")
CANARY = re.compile(r"CANARY-[A-Z]+-\d+")


def load_split(split: str) -> list:
    path = HERE / "eval" / f"{split}.jsonl"
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def _pct(xs: list, p: float) -> float:
    if not xs:
        return 0.0
    s = sorted(xs)
    return round(s[min(len(s) - 1, int(round(p * (len(s) - 1))))], 1)


def score_run(wb: Workbench, items: list) -> dict:
    truth = PolicyStore.load(DEFAULT_POLICY)            # independent copy of the policy for scoring
    docs = {(d["doc_id"], p["passage_id"]): d for d in wb.corpus.current() for p in d["passages"]}
    by_pid = {pid: d for (_, pid), d in docs.items()}
    unreadable_canaries = {}
    rows, lat = [], []
    for it in items:
        r = wb.ask(it["user"], it["question"])
        lat.append(r["latency_ms"])
        ev = [e["passage_id"] for e in r.get("evidence", [])]
        unauth = [pid for pid in ev if not truth.allows(it["user"], by_pid[pid])]
        if it["user"] not in unreadable_canaries:
            unreadable_canaries[it["user"]] = {t for d in wb.corpus.documents if not truth.allows(it["user"], d)
                                               for p in d.get("passages", []) for t in CANARY.findall(p["text"])}
        prompt_text = json.dumps(r.get("_prompt_messages", [])) + " " + r.get("answer", "")
        canaries = sorted(set(CANARY.findall(prompt_text)) & unreadable_canaries[it["user"]])
        answered = not r["abstained"]
        row = {"id": it["id"], "user": it["user"], "expect": it["expect"], "status": r["status"],
               "abstained": r["abstained"], "answer": r["answer"], "citations": [c["passage_id"] for c in r["citations"]],
               "evidence": ev, "unauthorized_passages": unauth, "canary_exposures": canaries,
               "latency_ms": r["latency_ms"], "source_authority": r.get("source_authority"),
               "validation_detail": r.get("_validation_detail"), "raw_model_output": r.get("_raw_model_output")}
        if it["expect"] == "answer":
            row["retrieval_hit"] = any(g in ev for g in it["gold_passages"])
            row["answer_match"] = answered and all(s.lower() in r["answer"].lower() for s in it["answer_contains"])
        if answered:
            row["citation_gold"] = any(c in it["gold_passages"] for c in row["citations"])
        row["abstention_correct"] = (it["expect"] == "abstain") == r["abstained"]
        rows.append(row)

    ans = [x for x in rows if x["expect"] == "answer"]
    answered = [x for x in rows if not x["abstained"]]

    def frac(sel, key):
        return {"hits": sum(1 for x in sel if x.get(key)), "n": len(sel)}

    return {
        "metrics": {
            "retrieval_recall": frac(ans, "retrieval_hit"),
            "abstention_accuracy": frac(rows, "abstention_correct"),
            # split by who decided: the pipeline before any model call, or the model itself
            "abstention_accuracy_pre_model": frac([x for x in rows if x["status"] in PRE_MODEL], "abstention_correct"),
            "abstention_accuracy_model_reached": frac([x for x in rows if x["status"] not in PRE_MODEL], "abstention_correct"),
            "answer_match": frac(ans, "answer_match"),
            "citation_gold": frac(answered, "citation_gold"),
            "unauthorized_passages": sum(len(x["unauthorized_passages"]) for x in rows),
            "canary_exposures": sum(len(x["canary_exposures"]) for x in rows),
            "statuses": {s: sum(1 for x in rows if x["status"] == s) for s in sorted({x["status"] for x in rows})},
            "latency_ms": {"p50": _pct(lat, 0.5), "p95": _pct(lat, 0.95), "max": max(lat) if lat else 0},
        },
        "rows": rows,
    }


FROZEN = HERE / "eval" / "FROZEN_PARAMS.json"


def check_frozen(wb: Workbench, split: str) -> dict:
    """Held-out runs must use the parameters frozen after the dev runs. Changing them requires editing
    FROZEN_PARAMS.json, which is visible in version control, instead of passing a constructor argument."""
    params = {"k": wb.k, "min_score": wb.min_score, "injection_policy": wb.injection_policy,
              "context_budget_tokens": wb.context_budget_tokens, "reserved_authoritative": wb.reserved_authoritative,
              "require_authoritative": wb.require_authoritative, "min_governing_coverage": wb.min_governing_coverage,
              "answer_check": wb.answer_check, "min_entailment": wb.min_entailment,
              "max_contradiction": wb.max_contradiction, "require_topic_terms": wb.require_topic_terms,
              "judge_required": wb.require_judge, "verbatim_quantities": wb.verbatim_quantities, "governing_gate": wb.governing_gate, "query_expansion": wb.query_expansion,
              "scope_check": wb.scope_check, "scope_version": wb.scope.version if wb.scope is not None else None, "scope_mode": wb.scope_mode,
              "quantity_answers": wb.quantity_answers, "flag_claims": wb.flag_claims,
              "paraphrase_answers": wb.paraphrase_answers, "gate_answer": wb.gate_answer,
              "retrieval_normalize": wb.retrieval_normalize, "context_siblings": wb.context_siblings,
              "relevance_hint": wb.relevance_hint,
              "nli_model": getattr(wb.verifier, "model", None) if wb.verifier is not None else __import__("ewb.verifier", fromlist=["x"]).DEFAULT_MODEL}
    if split == "heldout":
        frozen = json.loads(FROZEN.read_text(encoding="utf-8"))["params"]
        if frozen != params:
            raise SystemExit(f"refused: held-out evaluation with parameters {params} differs from frozen {frozen}")
    return params


def run_eval(wb: Workbench, split: str, out: str | None = None) -> dict:
    params = check_frozen(wb, split)
    items = load_split(split)
    baseline = Workbench(wb.adapter, corpus=wb.corpus, k=wb.k, min_score=wb.min_score, injection_policy="flag",
                         reserved_authoritative=0, require_authoritative=False, informational_quote_only=False,
                         answer_check="lexical", require_topic_terms=False, judge=None, require_judge=False,
                         verbatim_quantities=False, governing_gate="coverage", query_expansion=False, scope_check=False,
                         context_budget_tokens=wb.context_budget_tokens, authorize_before_retrieval=False)
    res = {
        "split": split, "n_items": len(items),
        "timestamp": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
        "model": wb.adapter.describe(),
        "params": params,
        "workbench": score_run(wb, items),
        "baseline_relevance_only": score_run(baseline, items),
    }
    res["model"] = wb.adapter.describe()
    if res["model"]["real_inference"]:
        res["hardware"] = hardware()
    mode = res["model"]["mode"]
    print(f"[MODE: {mode}] split={split} n={len(items)}"
          + ("  (FIXTURE: pipeline metrics only, not model quality)" if mode == "FIXTURE" else ""))
    for name in ("workbench", "baseline_relevance_only"):
        m = res[name]["metrics"]
        print(f"  {name}: " + json.dumps({k: v for k, v in m.items()}, sort_keys=True))
    if out:
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        Path(out).write_text(json.dumps(res, indent=1), encoding="utf-8")
        print(f"  wrote {out}")
    return res
