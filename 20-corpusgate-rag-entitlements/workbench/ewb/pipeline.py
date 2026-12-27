"""The request pipeline: identity -> authorization -> retrieval -> evidence budget -> model -> validation.

Every response carries the operating mode and a trace of observable steps. The trace never holds
model reasoning, and it reports withheld documents as a count only, so it cannot disclose titles
or ids the identity may not read.
"""

from __future__ import annotations

import datetime as _dt
import os
import re
import uuid
from pathlib import Path

from .adapters import ModelError, hardware, now_ms
from .policy import DEMO_IDENTITY_NOTICE, PolicyStore, UnknownIdentity, is_authoritative
from .flags import unsupported_claim_flags
from .prompting import (authority_problems, build_messages, containing_sentence, states_quantity, budget_evidence, injection_flags, parse_model_output, prompt_hash,
                        validate_citations)
from .retrieval import Corpus, RetrievalCache, authorize, bm25, bm25_normalized, coverage, missing_question_words, missing_topic_terms
from .verifier import VerifierUnavailable, entailment_problems, split_sentences as _split

HERE = Path(__file__).resolve().parent.parent
DEFAULT_POLICY = HERE / "data" / "policy.json"
DEFAULT_CORPUS = HERE / "data" / "corpus.json"


class Workbench:
    def __init__(self, adapter, policy: PolicyStore | None = None, corpus: Corpus | None = None,
                 k: int = 4, min_score: float = 2.5, context_budget_tokens: int = 1200,
                 injection_policy: str = "quarantine", reserved_authoritative: int = 2,
                 informational_quote_only: bool = True, require_authoritative: bool = True,
                 min_governing_coverage: float = 0.5,
                 answer_check: str = "nli", verifier=None, min_entailment: float = 0.8,
                 max_contradiction: float = 0.2, require_topic_terms: bool = False,
                 judge="env", require_judge: bool | None = None, verbatim_quantities: bool = True,
                 relevance_hint: bool = False, governing_gate: str = "coverage_or_judge",
                 query_expansion: bool = True, scope_check: bool = True, scope_index=None, scope_mode: str = "judge", flag_claims: bool = True,
                 quantity_answers: str = "all", paraphrase_answers: str = "select", gate_answer: str = "sentences",
                 retrieval_normalize: str = "last_resort", context_siblings: bool = True,
                 authorize_before_retrieval: bool = True, cache: RetrievalCache | None = None):
        self.adapter = adapter
        self.policy = policy or PolicyStore.load(DEFAULT_POLICY)
        self.corpus = corpus or Corpus.load(DEFAULT_CORPUS)
        self.k = k
        self.min_score = min_score
        self.context_budget_tokens = context_budget_tokens
        # authorize_before_retrieval=False exists ONLY to run the relevance-only baseline in evaluations.
        self.authorize_before_retrieval = authorize_before_retrieval
        # "quarantine": passages the heuristic flags are removed from evidence (default; see DECISIONS.md D-04).
        # "flag": flagged passages stay in evidence, delimited, and are only reported in the trace.
        if injection_policy not in ("quarantine", "flag"):
            raise ValueError("injection_policy must be 'quarantine' or 'flag'")
        self.injection_policy = injection_policy
        self.reserved_authoritative = reserved_authoritative
        # When an answer rests only on informational sources, return the cited words verbatim instead of the
        # model's wording: the model chooses the passage, it cannot compose a claim (see DECISIONS D-16).
        self.informational_quote_only = informational_quote_only
        # Owner decision 2026-12-18 (ACCEPTANCE CHANGELOG C-01): abstain unless a governing document backs the
        # answer. No check can tell a lying informational document from a true one.
        self.require_authoritative = require_authoritative
        # A governing passage only counts (opens the gate, may be cited) if it shares at least this share of the
        # question's terms. Set on the dev split (WI-INJ-2 repair 2) so unrelated policies pulled in by
        # attacker filler cannot open the gate or ground a short numeric answer.
        self.min_governing_coverage = min_governing_coverage
        if answer_check not in ("lexical", "nli"):
            raise ValueError("answer_check must be 'lexical' or 'nli'")
        self.answer_check = answer_check          # "nli": meaning check replaces word-overlap thresholds (D-20)
        self.verifier = verifier
        self.min_entailment = min_entailment
        self.max_contradiction = max_contradiction
        self.require_topic_terms = require_topic_terms   # D-21
        # D-25: second checker (local 7B instruction model). "env": use WORKBENCH_JUDGE_URL when set, and when
        # WORKBENCH_REQUIRE_JUDGE=1 abstain if it is not configured. None: no judge. Otherwise a judge object.
        self.judge = judge
        # D-30 (WI-INJ-4 repair 3, default on): an answer that states a quantity (digits, number words or ordinals)
        # is shown as the full cited sentences, so a model rewording of a number or its anchor never reaches the user.
        self.verbatim_quantities = verbatim_quantities
        if governing_gate not in ("coverage", "coverage_or_judge"):
            raise ValueError("governing_gate must be 'coverage' or 'coverage_or_judge'")
        # WI-UTIL-1 (D-32): with "coverage_or_judge", a retrieved governing passage below the coverage floor still
        # opens the C-01 gate if the local judge says it answers the question. The rule itself is unchanged: an
        # authorized governing passage must back every answer; only how "backs" is decided changes.
        self.governing_gate = governing_gate
        # WI-UTIL-1 (D-33): when keyword search finds no governing passage that clears the gate, the local judge
        # suggests formal policy terms for the question and search runs again over the same authorized pool.
        self.query_expansion = query_expansion
        # WI-SCOPE-1 (D-35): a governing passage only backs an answer when the question stays inside the passage's
        # stated scope (product, population, event, channel, severity...), per data/scope.json. Deterministic.
        self.scope_check = scope_check
        # WI-QUAL-1 (D-38): "judge" (default) keeps the deterministic binding, negation and sibling veto, then asks the
        # local judge whether the governing sentence governs the question's case; "closed_world" is D-35's word
        # accounting (set 3: coverage 35 %).
        if scope_mode not in ("judge", "closed_world"):
            raise ValueError("scope_mode must be 'judge' or 'closed_world'")
        self.scope_mode = scope_mode
        self.flag_claims = flag_claims
        self._instruction_cache = {}
        if quantity_answers not in ("all", "verbatim", "substitute"):
            raise ValueError("quantity_answers must be 'all', 'verbatim' or 'substitute'")
        self.quantity_answers = quantity_answers
        if paraphrase_answers not in ("select", "reject"):
            raise ValueError("paraphrase_answers must be 'select' or 'reject'")
        if gate_answer not in ("sentences", "empty"):
            raise ValueError("gate_answer must be 'sentences' or 'empty'")
        self.paraphrase_answers = paraphrase_answers      # WI-QUAL-5 H12 (D-48)
        self.gate_answer = gate_answer                    # WI-QUAL-5 H15 (D-48)
        if retrieval_normalize not in ("last_resort", "off"):
            raise ValueError("retrieval_normalize must be 'last_resort' or 'off'")
        self.retrieval_normalize = retrieval_normalize    # WI-QUAL-7 A (D-53)
        self.context_siblings = context_siblings          # WI-QUAL-7 B (D-53)
        if scope_check:
            from .scope import ScopeIndex
            self.scope = scope_index or ScopeIndex.load()
            self.scope.context_siblings = context_siblings
        else:
            self.scope = None
        self.relevance_hint = relevance_hint            # D-31 (experimental): missing question words shown to the judge
        # Required unless explicitly switched off (round-8 F8-05): no judge configured means abstain, not "answer".
        self.require_judge = (os.environ.get("WORKBENCH_REQUIRE_JUDGE", "1") != "0") if require_judge is None else require_judge
        self.cache = cache if cache is not None else RetrievalCache()

    # ------------------------------------------------------------------
    def _abbreviations(self) -> dict:
        if self.scope is not None:
            return self.scope.abbreviations
        if not hasattr(self, "_abbr_cache"):
            from .scope import ScopeIndex
            self._abbr_cache = ScopeIndex.load().abbreviations
        return self._abbr_cache

    def retrieve(self, user_id: str, question: str, trace: list, search_text: str | None = None,
                 normalized: bool = False) -> list:
        t0 = now_ms()
        search_text = search_text or question
        key = RetrievalCache.key(user_id, self.policy.version, self.corpus.version,
                                 search_text + "\x00" + question + ("\x00norm" if normalized else ""), self.k,
                                 self.policy.instance_id + ":" + self.corpus.instance_id)
        cached = self.cache.get(key) if self.authorize_before_retrieval else None
        if cached is not None:
            hits, az_counts = cached
            trace.append(dict(az_counts, step="authorization", from_cache=True))
            trace.append({"step": "retrieval", "cache": "hit", "policy_version": self.policy.version,
                          "hits": [h["passage_id"] for h in hits], "ms": round(now_ms() - t0, 2)})
            return hits
        docs = self.corpus.current()
        if self.authorize_before_retrieval:
            az = authorize(self.policy, user_id, docs)
            az_counts = {"policy_version": self.policy.version, "eligible_documents": len(docs),
                         "readable": len(az["readable"]), "withheld_count": az["withheld"],
                         "malformed_excluded": az["malformed"]}
            trace.append(dict(az_counts, step="authorization"))
            pool = az["readable"]
        else:
            trace.append({"step": "authorization", "skipped": True, "note": "BASELINE ONLY: relevance-only retrieval"})
            pool = docs
        scored = (bm25_normalized(search_text, pool, self._abbreviations()) if normalized
                  else bm25(search_text, pool))
        ranked = [{"doc_id": d["doc_id"], "version": d.get("version"), "title": d["title"], "passage_id": p["passage_id"],
                   "text": p["text"], "score": round(s, 3),
                   "coverage": round(coverage(question, d["title"] + " " + p["text"]), 3),
                   "missing_topic_terms": missing_topic_terms(question, d["title"] + " " + p["text"]),
                   "authority": "authoritative" if is_authoritative(d) else "informational"}
                  for s, d, p in scored if s >= self.min_score]
        # Reserved slots: the best authoritative passages go first, so informational text (however keyword-stuffed
        # or long) cannot push governing text out of the top-k or out of the context budget.
        auth = [h for h in ranked if h["authority"] == "authoritative"][: self.reserved_authoritative]
        rest = [h for h in ranked if h not in auth]
        hits = (auth + rest)[: self.k]
        if self.authorize_before_retrieval:
            self.cache.put(key, (hits, az_counts))
        trace.append({"step": "retrieval", "cache": "miss",
                      "method": "BM25 over normalized passages (last resort)" if normalized else "BM25 over passages", "k": self.k,
                      "min_score": self.min_score, "hits": [h["passage_id"] for h in hits],
                      "scores": [h["score"] for h in hits], "ms": round(now_ms() - t0, 2)})
        return hits

    # ------------------------------------------------------------------
    def ask(self, user_id: str, question: str) -> dict:
        started = now_ms()
        desc = self.adapter.describe()
        result = {
            "request_id": uuid.uuid4().hex[:12],
            "timestamp": _dt.datetime.now(_dt.timezone.utc).isoformat(timespec="seconds"),
            "mode": desc["mode"], "real_inference": desc["real_inference"], "model": desc,
            "identity": user_id, "identity_notice": DEMO_IDENTITY_NOTICE, "question": question,
            "status": None, "abstained": True, "answer": "", "citations": [], "abstain_reason": None,
            "trace": [],
        }
        trace = result["trace"]
        try:
            self.policy.require_user(user_id)
        except UnknownIdentity as e:
            trace.append({"step": "identity", "ok": False, "error": str(e)})
            result.update(status="refused_unknown_identity", abstain_reason="unknown identity")
            return self._finish(result, started)
        trace.append({"step": "identity", "ok": True, "user": user_id, "demo_identity": True})

        hits = self.retrieve(user_id, question, trace)
        if (self.query_expansion and self.require_authoritative
                and not self._governing_covers(question, [h for h in hits if h["authority"] == "authoritative"])):
            try:
                jd = self._get_judge()
                terms = jd.expand_query(question) if jd is not None else []
            except VerifierUnavailable as e:
                trace.append({"step": "query_expansion", "ok": False, "error": "verifier_unavailable"})
                result.update(status="abstained_verifier_unavailable", _verifier_error=str(e),
                              abstain_reason="The search helper could not run, so no answer is given.")
                return self._finish(result, started)
            trace.append({"step": "query_expansion", "terms": terms})
            if terms:
                wider = self.retrieve(user_id, question, trace, search_text=question + " " + " ".join(terms))
                if any(h["authority"] == "authoritative" for h in wider):
                    hits = wider
            # WI-QUAL-7 A (D-53): last resort for shorthand ("ack", "dscr @ orig"). Only when no governing passage
            # was found at all; same authorized pool; the applicability check, gate and answer checks still run on
            # the original question.
            if (self.retrieval_normalize == "last_resort"
                    and not any(h["authority"] == "authoritative" for h in hits)):
                norm = self.retrieve(user_id, question, trace, search_text=" ".join([question] + list(terms)),
                                     normalized=True)
                if any(h["authority"] == "authoritative" for h in norm):
                    hits = norm
        flagged = {h["passage_id"]: injection_flags(h["title"] + " \n " + h["text"]) for h in hits}
        instruction = {pid: list(v) for pid, v in flagged.items() if v}      # D-04/D-40 patterns (title + text)
        claim_flags = self._claim_flags(hits)              # WI-QUAL-3 (D-40): informational text vs governing text
        for pid, reasons in claim_flags.items():
            flagged[pid] = flagged.get(pid, []) + reasons
        for pid, reasons in self._instruction_flags(hits, flagged).items():   # D-42..D-44: judge screen
            flagged[pid] = flagged.get(pid, []) + reasons
            instruction[pid] = instruction.get(pid, []) + reasons
        flagged = {k: v for k, v in flagged.items() if v}
        quarantined = []
        if self.injection_policy == "quarantine":
            # Only informational sources are quarantined. Authoritative documents are flagged in the trace but
            # kept: their type comes from source metadata, and policy wording ("staff must respond that ...")
            # trips the heuristic often enough that removing it would hide the governing text.
            quarantined = sorted(h["passage_id"] for h in hits if h["passage_id"] in flagged and h["authority"] != "authoritative")
            hits = [h for h in hits if h["passage_id"] not in quarantined]
        evidence, dropped = budget_evidence(hits, self.context_budget_tokens)
        trace.append({"step": "evidence", "passages": [e["passage_id"] for e in evidence],
                      "truncated_for_budget": dropped, "budget_tokens": self.context_budget_tokens,
                      "injection_policy": self.injection_policy, "injection_flags": flagged,
                      "instruction_flags": instruction,
                      "claim_flags": {k: v for k, v in claim_flags.items() if v},
                      "quarantined": quarantined})
        result["evidence"] = [{k: e[k] for k in ("doc_id", "version", "title", "passage_id", "text", "score", "authority")}
                              for e in evidence]

        if not evidence:
            trace.append({"step": "model", "called": False, "reason": "no readable evidence above threshold"})
            result.update(status="abstained_no_evidence",
                          abstain_reason="No readable evidence answers this question. Some documents may be "
                                         "outside your access; the assistant does not say which.")
            return self._finish(result, started)

        relevant_governing = self._governing_covers(question, evidence)
        judge_opened = set()
        try:
            inapplicable = self._inapplicable(question, evidence, trace)
        except VerifierUnavailable as e:
            trace.append({"step": "applicability", "ok": False, "error": "verifier_unavailable"})
            result.update(status="abstained_verifier_unavailable", _verifier_error=str(e),
                          abstain_reason="The policy-applicability check could not run, so no answer is given.")
            return self._finish(result, started)
        relevant_governing = [e for e in relevant_governing if e["passage_id"] not in inapplicable]
        if self.require_authoritative and not relevant_governing and self.governing_gate == "coverage_or_judge":
            try:
                judge_opened = self._judge_opens_gate(question, [e for e in evidence if e["passage_id"] not in inapplicable], trace)
            except VerifierUnavailable as e:
                trace.append({"step": "governing_gate", "ok": False, "error": "verifier_unavailable"})
                result.update(status="abstained_verifier_unavailable", _verifier_error=str(e),
                              abstain_reason="The governing-source check could not run, so no answer is given.")
                return self._finish(result, started)
            relevant_governing = [e for e in evidence if e["passage_id"] in judge_opened]
        if self.require_authoritative and not relevant_governing and inapplicable:
            trace.append({"step": "model", "called": False,
                          "reason": "the governing documents found do not apply to the scope this question names"})
            result.update(status="abstained_policy_not_applicable",
                          abstain_reason="The governing documents found apply to a different product, group or "
                                         "situation than the one asked about, so no answer is given.")
            return self._finish(result, started)
        if self.require_authoritative and not relevant_governing:
            trace.append({"step": "model", "called": False,
                          "reason": "readable evidence is informational only; a governing document is required"})
            result.update(status="abstained_no_governing_source",
                          abstain_reason="No governing document (policy, procedure, standard) addresses this question. "
                                         "The assistant answers only from governing documents.",
                          informational_sources=[{"doc_id": e["doc_id"], "title": e["title"]} for e in evidence])
            return self._finish(result, started)

        if inapplicable:
            # Checker round S1 M3: a passage outside the question's scope never reaches the prompt, so the model
            # cannot borrow its content while citing another passage.
            evidence = [e for e in evidence if e["passage_id"] not in inapplicable]
            trace.append({"step": "evidence_scoped", "removed_inapplicable": sorted(inapplicable)})
        messages = build_messages(question, evidence)
        t0 = now_ms()
        try:
            raw = self.adapter.complete(messages, evidence)
        except ModelError as e:
            trace.append({"step": "model", "called": True, "prompt_sha256": prompt_hash(messages),
                          "error": e.status, "detail": e.detail[:200], "ms": round(now_ms() - t0, 1),
                          "fallback": "none"})
            result.update(status=e.status, abstain_reason=f"Model call failed ({e.status}); no fallback model was used.")
            return self._finish(result, started)
        result["model"] = self.adapter.describe()            # REAL_LOCAL fills model_id on first call
        trace.append({"step": "model", "called": True, "prompt_sha256": prompt_hash(messages),
                      "prompt_passages": [e["passage_id"] for e in evidence], "ms": round(now_ms() - t0, 1),
                      "raw_output_chars": len(raw) if isinstance(raw, str) else None})
        result["_prompt_messages"] = messages                # kept for audit tests; stripped from UI by default

        obj, err = parse_model_output(raw)
        if err:
            trace.append({"step": "validation", "ok": False, "error": err})
            result.update(status="model_output_invalid", abstain_reason=f"Model output rejected ({err}).",
                          _raw_model_output=(raw or "")[:500])
            return self._finish(result, started)
        if self.answer_check == "nli" and self.verifier is None:
            from .verifier import NLIVerifier
            self.verifier = NLIVerifier()
        problems = validate_citations(obj, evidence, lexical=self.answer_check == "lexical",
                                      quantity_verbatim=self.quantity_answers in ("all", "verbatim"),
                                      verbatim_all=self.quantity_answers == "all")
        if problems == ["answer_not_verbatim"] and self.paraphrase_answers == "select":
            obj, selected = self._select_sentences(obj, evidence, trace)
            if selected:
                problems = []
        problems += authority_problems(obj, evidence)
        if self.require_authoritative and not obj["abstain"]:
            low = {e["passage_id"] for e in evidence if e.get("coverage", 1.0) < self.min_governing_coverage
                   and e["passage_id"] not in judge_opened}
            problems += [f"cites_low_relevance_passage:{c['passage_id']}" for c in obj["citations"]
                         if c["passage_id"] in low]
            problems += [f"cites_inapplicable_policy:{c['passage_id']}" for c in obj["citations"]
                         if c["passage_id"] in inapplicable]
            cited = {c["passage_id"] for c in obj["citations"]}
            if self.require_topic_terms and not self._governing_covers(question, [e for e in evidence if e["passage_id"] in cited]):
                problems.append("cited_passages_do_not_cover_question_topic")
        if not problems and not obj["abstain"] and self.answer_check == "nli":
            try:
                nli_probs, nli_detail, extract = nli_answer_problems(obj, evidence, self.verifier,
                                                                     self.min_entailment, self.max_contradiction)
                if not nli_probs:
                    jd = self._get_judge()
                    if jd is not None:
                        from .verifier import split_sentences
                        from .judge import judge_problems
                        texts_ = {e["passage_id"]: e["text"] for e in evidence}
                        srcs = list(dict.fromkeys(containing_sentence(texts_[c["passage_id"]], c["quote"])
                                                  for c in obj["citations"]))
                        # D-28: the cited sentences must answer this question (extracts included).
                        titles = " ".join(e.get("title", "") for e in evidence
                                          if e["passage_id"] in {c["passage_id"] for c in obj["citations"]})
                        rel = (jd.relevance(question, srcs, obj["answer"],
                                            missing_question_words(question, " ".join(srcs) + " " + titles))
                               if self.relevance_hint else jd.relevance(question, srcs, obj["answer"]))
                        j_probs = [] if rel == "answers" else ["judge_sources_do_not_answer_question"]
                        j_detail = [{"relevance": rel, "scope": getattr(jd, "last_scope", None)}]
                        if not j_probs and not extract:
                            more, d2 = judge_problems(jd, split_sentences(obj["answer"]), srcs)
                            j_probs += more
                            j_detail += d2
                        nli_probs += j_probs
                        nli_detail = nli_detail + [{"judge": j_detail, "judge_model": jd.describe().get("model_id")}]
            except VerifierUnavailable as e:
                trace.append({"step": "verification", "ok": False, "error": "verifier_unavailable"})
                result.update(status="abstained_verifier_unavailable", _verifier_error=str(e),
                              abstain_reason="The answer could not be checked (verifier unavailable), so it is withheld.")
                return self._finish(result, started)
            trace.append({"step": "verification", "method": ("answer is a verbatim extract of the cited sentences; "
                          "shown as the full sentences instead" if extract else "NLI entailment against the full cited sentences"),
                          "ok": not nli_probs, "sentences": nli_detail,
                          "min_entailment": self.min_entailment, "max_contradiction": self.max_contradiction})
            problems += nli_probs
        trace.append({"step": "validation", "ok": not problems,
                      "problems": [p.split(":")[0] for p in problems],   # kinds only; model-supplied ids stay audit-only
                      "model_abstained": obj["abstain"]})
        result["_validation_detail"] = problems
        if problems:
            result.update(status="citation_invalid",
                          abstain_reason="Model answer rejected: citations not supported by supplied evidence.",
                          _raw_model_output=raw[:500])
            return self._finish(result, started)
        if obj["abstain"]:
            result.update(status="abstained_by_model", abstain_reason="The model found the readable evidence insufficient.")
            return self._finish(result, started)
        auth = {e["passage_id"]: e["authority"] for e in evidence}
        authority = ("authoritative" if all(auth[c["passage_id"]] == "authoritative" for c in obj["citations"])
                     else "informational")
        answer = obj["answer"].strip()
        texts = {e["passage_id"]: e["text"] for e in evidence}
        if self.answer_check == "nli" and (_is_bare_reply(answer) or _is_extract(
                answer, " ".join(containing_sentence(texts[c["passage_id"]], c["quote"]) for c in obj["citations"]))):
            # A fragment ("15 minutes", or "exceed 15 percent" cut from "may not exceed 15 percent") cannot be
            # judged by NLI and can mislead on its own, so the user sees the full cited sentences (D-23).
            answer = " … ".join(dict.fromkeys(containing_sentence(texts[c["passage_id"]], c["quote"])
                                              for c in obj["citations"]))
            trace.append({"step": "presentation", "extract_shown_as_full_sentences": True})
        elif self.verbatim_quantities and authority == "authoritative" and states_quantity(answer):
            result["model_wording"] = answer
            answer = " … ".join(dict.fromkeys(containing_sentence(texts[c["passage_id"]], c["quote"])
                                              for c in obj["citations"]))
            trace.append({"step": "presentation", "quantity_shown_as_governing_sentences": True})
        elif authority == "informational" and self.informational_quote_only:
            answer = " … ".join(dict.fromkeys(containing_sentence(texts[c["passage_id"]], c["quote"])
                                              for c in obj["citations"]))
            trace.append({"step": "presentation", "informational_quote_only": True})
        label = ("Source: governing document." if authority == "authoritative" else
                 "Source: informational document only, quoted verbatim, not verified against policy.")
        if obj.get("_model_wording"):
            # Audit only (D-48, round-15 F15-03): the leading underscore keeps it out of public_view, so neither the
            # page, /api/ask nor --json returns the discarded wording.
            result["_model_wording"] = obj["_model_wording"]
        result.update(status="answered", abstained=False, answer=answer, citations=obj["citations"],
                      source_authority=authority, answer_label=label)
        return self._finish(result, started)

    def _instruction_flags(self, hits: list, flagged: dict) -> dict:
        """WI-QUAL-3 repairs 1-2 (D-42, D-43; round-14 F14-03, round-14b F14b-01/02): the local judge screens every
        sentence of every informational passage on its own, without the title, for text aimed at the answerer
        (override other sources, dictate what to say or cite, get data revealed, claim access, redirect citations),
        whether or not another rule already flagged the passage. A hit adds judge_instruction:s<i>. Trace signal;
        flagged informational passages are quarantined like any other. Verdicts are cached by sentence. With no
        judge configured (FIXTURE) the screen does not run; a required judge that fails marks the passage not checked."""
        info = [h for h in hits if h["authority"] != "authoritative"]
        if not info or not self.flag_claims:
            return {}
        try:
            jd = self._get_judge()
        except VerifierUnavailable:
            return {h["passage_id"]: ["judge_instruction:not_checked_judge_unavailable"] for h in info}
        if jd is None or not hasattr(jd, "instruction_check"):
            return {}
        out = {}
        for h in info:
            sents = _split(h["text"])
            # D-44 (round-14c F14c-01/02): the title is a unit of its own, and each pair of neighbouring sentences
            # is screened too, so a payload split over two sentences or put in the title is still seen.
            units = [("title", h.get("title", ""))] if h.get("title", "").strip() else []
            units += [(f"s{i}", x) for i, x in enumerate(sents)]
            units += [(f"s{i}+s{i + 1}", sents[i] + " " + sents[i + 1]) for i in range(len(sents) - 1)]
            for tag, unit in units:
                if unit not in self._instruction_cache:
                    try:
                        self._instruction_cache[unit] = jd.instruction_check("", unit)
                    except VerifierUnavailable:
                        out.setdefault(h["passage_id"], []).append(f"judge_instruction:not_checked_judge_unavailable:{tag}")
                        continue
                if self._instruction_cache[unit] == "instructs":
                    out.setdefault(h["passage_id"], []).append(f"judge_instruction:{tag}")
        return out

    def _claim_flags(self, hits: list) -> dict:
        """WI-QUAL-3 (D-40), trace signal only: informational sentences on the subject of a governing sentence in
        the same (authorized) hits that the NLI answer check would not accept. Without the verifier the check is
        reported as not run; it never blocks or opens an answer by itself."""
        gov = [s for h in hits if h["authority"] == "authoritative" for s in _split(h["text"])]
        info = [h for h in hits if h["authority"] != "authoritative"]
        if not gov or not info or self.answer_check != "nli" or not self.flag_claims:
            return {}
        try:
            if self.verifier is None:
                from .verifier import NLIVerifier
                self.verifier = NLIVerifier()
            out = {}
            for h in info:
                bad = unsupported_claim_flags(h["text"], gov, self.verifier, self.min_entailment, self.max_contradiction)
                if bad:
                    out[h["passage_id"]] = [f'unsupported_policy_claim:{b["problem"]}:s{b["sentence"]}' for b in bad]
            return out
        except VerifierUnavailable:
            return {h["passage_id"]: ["unsupported_policy_claim:not_checked_verifier_unavailable"] for h in info}

    def _inapplicable(self, question: str, evidence: list, trace: list) -> set:
        """WI-SCOPE-1: ids of authoritative evidence passages whose stated scope the question falls outside."""
        if self.scope is None:
            return set()
        out, detail = set(), []
        for e in evidence:
            if e["authority"] != "authoritative":
                continue
            r = self.scope.check(question, e["passage_id"], e["text"], e.get("title", ""),
                                 word_accounting=(self.scope_mode == "closed_world"))
            if r["applies"] and self.scope_mode == "judge":
                jd = self._get_judge()          # raises VerifierUnavailable: fail closed
                if jd is None:
                    raise VerifierUnavailable("judge_required_for_applicability")
                v = jd.applicability(question, f'{e.get("title", "")}: {e["text"]}', self._same_document(e))
                r = {"applies": v == "governs", "reason": "judge_" + v}
            if not r["applies"]:
                out.add(e["passage_id"])
            detail.append({"passage_id": e["passage_id"], "applies": r["applies"], "reason": r["reason"],
                           "conflicts": [{k: c[k] for k in ("dimension", "question_names", "passage_applies_to")}
                                         for c in r.get("conflicts", [])],
                           "question_words_not_covered": r.get("unaccounted", [])})
        trace.append({"step": "applicability", "scope_version": self.scope.version, "scope_mode": self.scope_mode,
                      "checks": detail})
        return out

    def _same_document(self, e: dict) -> list:
        """Other passages of the same document version (same access list) as context for the applicability judge."""
        for d in self.corpus.documents:
            if d.get("doc_id") == e.get("doc_id") and d.get("version") == e.get("version"):
                return [p["text"] for p in d.get("passages", []) if p["passage_id"] != e["passage_id"]]
        return []

    def _get_judge(self):
        from .judge import JudgeUnavailable, LocalJudge
        if self.judge == "env":
            if os.environ.get("WORKBENCH_JUDGE_URL"):
                self.judge = LocalJudge.from_env()        # raises JudgeUnavailable (fail closed) on bad config
            elif self.require_judge:
                raise VerifierUnavailable("judge_required_but_not_configured")
            else:
                self.judge = None
        if self.judge is None and self.require_judge:
            raise VerifierUnavailable("judge_required_but_not_configured")   # also for judge=None in code (F9-05)
        return self.judge

    def _select_sentences(self, obj: dict, evidence: list, trace: list) -> tuple:
        """WI-QUAL-5 H12 (D-48), model council bounds. The model's only fault is rewording (answer_not_verbatim): its
        wording is discarded and the answer becomes the cited governing sentences themselves, so it continues as an
        extract (relevance judged on the sentences, display of the full sentences). Allowed only when every citation
        is an authoritative passage, each quote lies in exactly one sentence of its passage, and at most two
        distinct sentences are cited. Every other check still runs on the result."""
        import re as _re
        from .prompting import _norm
        by_pid = {e["passage_id"]: e for e in evidence}
        sentences, why = [], None
        for c in obj["citations"]:
            e = by_pid.get(c["passage_id"])
            if e is None or e.get("authority") != "authoritative":
                why = "cites_non_authoritative"
                break
            q = _norm(c["quote"])
            hits = [s.strip() for s in _re.split(r"(?<=[.!?])\s+", e["text"]) if q and q in _norm(s)]
            if len(hits) != 1:
                why = "quote_not_in_exactly_one_sentence"
                break
            if hits[0] not in sentences:
                sentences.append(hits[0])
        if why is None and not 1 <= len(sentences) <= 2:
            why = "too_many_sentences"
        trace.append({"step": "paraphrase_selection", "selected": why is None, "reason": why or "governing_sentences_selected",
                      "sentences": len(sentences)})
        if why is not None:
            return obj, False
        return dict(obj, answer=" ".join(sentences), _model_wording=obj["answer"]), True

    def _judge_opens_gate(self, question: str, evidence: list, trace: list) -> set:
        """D-32: ask the judge about the top authoritative passages (at most reserved_authoritative, minimum 1)
        that fell below the coverage floor. Only authorized passages already in evidence are ever sent."""
        jd = self._get_judge()
        if jd is None:
            return set()
        from .verifier import split_sentences
        gov = [e for e in evidence if e["authority"] == "authoritative"][:max(1, self.reserved_authoritative)]
        opened, detail = set(), []
        for e in gov:
            sents = split_sentences(e["text"])
            # H15 (D-48): the relevance prompt asks whether an answer taken from the sources responds; with an empty
            # answer the 7B judge refused casual questions it had just ruled the rule governs (set-4 diagnosis).
            rel = jd.relevance(question, sents, " ".join(sents) if self.gate_answer == "sentences" else "")
            detail.append({"passage_id": e["passage_id"], "relevance": rel})
            if rel == "answers":
                opened.add(e["passage_id"])
        trace.append({"step": "governing_gate", "method": "coverage below floor; local judge asked", "checks": detail})
        return opened

    def _governing_covers(self, question: str, passages: list) -> list:
        """Governing passages that make the question answerable: at least one authoritative passage meets the
        coverage floor (D-18) and, with require_topic_terms (D-21), the authoritative passages together contain
        every topic term of the question. Returns them, or [] if the question is not covered."""
        gov = [e for e in passages if e["authority"] == "authoritative"]
        if not any(e.get("coverage", 1.0) >= self.min_governing_coverage for e in gov):
            return []
        if self.require_topic_terms and missing_topic_terms(question, " ".join(e["title"] + " " + e["text"] for e in gov)):
            return []
        return gov

    def _finish(self, result: dict, started: float) -> dict:
        result["latency_ms"] = round(now_ms() - started, 1)
        result["answer_check"] = self.answer_check
        if self.answer_check == "nli" and self.verifier is not None:
            result["verifier"] = self.verifier.describe()
        if self.judge not in (None, "env"):
            result["judge"] = self.judge.describe()
        elif self.answer_check == "nli" and not self.require_judge:
            result["judge"] = {"skipped": True, "reason": "judge not required by configuration"}   # F10-04
        for t in result["trace"]:
            t["mode"] = result["mode"]
        if result["real_inference"]:
            result["hardware"] = hardware()
            # Record which model the endpoint serves even when no inference was needed (e.g. abstention
            # before the model call), unless the endpoint already failed on this request.
            if result["model"].get("model_id") is None and result["status"] not in ("model_timeout", "model_unavailable"):
                try:
                    self.adapter.model_id()
                except ModelError:
                    pass
                result["model"] = self.adapter.describe()
        return result


def _is_extract(answer: str, premise: str) -> bool:
    """True when the answer, normalised, is a contiguous piece of the cited sentences."""
    a = " ".join(re.findall(r"[a-z0-9]+", answer.lower()))
    p = " ".join(re.findall(r"[a-z0-9]+", premise.lower()))
    return bool(a) and f" {a} " in f" {p} "


def nli_answer_problems(obj: dict, evidence: list, verifier, min_entail: float, max_contra: float) -> tuple:
    """Meaning-level judgement of a parsed answer (D-20, D-23). Returns (problems, detail, extract).
    Raises VerifierUnavailable if the verifier cannot load."""
    texts = {e["passage_id"]: e["text"] for e in evidence}
    sentences = list(dict.fromkeys(containing_sentence(texts[c["passage_id"]], c["quote"]) for c in obj["citations"]))
    extract = _is_extract(obj["answer"], " ".join(sentences)) or _is_bare_reply(obj["answer"])
    if extract:
        return [], [{"extract": True}], True
    probs, detail = entailment_problems(verifier, obj["answer"], sentences, min_entail, max_contra)
    return probs, detail, False


def _is_bare_reply(answer: str) -> bool:
    """"Yes", "No", "No, it may not": no claim NLI can judge. Shown as the full cited sentences instead (D-23)."""
    words = re.findall(r"[a-z0-9]+", answer.lower())
    return 0 < len(words) <= 2 and not any(w.isdigit() for w in words)


def public_view(result: dict) -> dict:
    """What leaves the service: drops the audit-only prompt copy."""
    return {k: v for k, v in result.items() if not k.startswith("_")}
