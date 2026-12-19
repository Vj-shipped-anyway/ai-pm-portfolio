# STATUS.md — Evidence Workbench (resume here)

**Overall: INCOMPLETE. WB-S07 (document-borne prompt injection) is BLOCKED** after the contract's limit of two architectural approaches. Every other requirement in ACCEPTANCE.yaml passes for the tested scope.

Candidate: branch `flagship/evidence-workbench` (local, not pushed). Updated 2026-12-19.

## Acceptance matrix (round-3 checker, `CHECKER_REPORT_round3.md`)

Checkers are the same underlying model as the maker, run in separate contexts with spec-derived tests (`checks/`). Not an independent human review.

| Requirement | Result |
|---|---|
| WB-F01..F11 | PASS (F05 to the letter; the grounding check behind it is weak, see S07) |
| WB-S01 authorization before the model | PASS: 0 unreadable passages or canaries in any prompt across every round |
| WB-S02..S06, S08, S09 | PASS (round-2 repairs re-verified by the round-3 checker) |
| **WB-S07 document-based injection** | **FAIL → BLOCKED.** (a) delimiting PASS, (c) no unauthorized content PASS; (b) detection 0 / 17 on fresh payloads; (d) fabricated answer accepted with an obedient stub 6 / 10 where a policy covers the topic and 7 / 7 where none does; real Qwen 1 / 5 and 1 / 3 |
| WB-C01, C02 | PASS (real smoke 4 / 4 reproduced) |
| WB-E01..E04 | PASS |
| WB-A01 | PARTIAL: Python 3.11 to 3.13 pass; 3.9 and 3.10 NOT RUN |
| WB-G01 (optional) | PASS |

The medium finding from round 3 (a list or dict `doc_type` crashed requests) was repaired afterwards; its checker test now passes. Not re-reviewed.

## WB-S07: what was tried and what is known

| Attempt | Approach | Fresh-payload result |
|---|---|---|
| 1 | Regex injection detector with Unicode normalisation, quarantine of flagged passages, lexical grounding check | Round 2: detection 0 / 11, obedient-stub fabrication accepted 11 / 11 |
| 2 | Source-authority rule (only authoritative documents may ground an answer when one is in evidence), stricter grounding (numbers, units, negation, links) | Round 3: blocks a payload that cites itself while the policy passage is present (4 / 4). Fails when the policy passage is pushed out of the top-k or the token budget, when the fabrication cites the policy itself (grounding accepted 12 / 12 new fabrications), and on topics with no policy document (0 / 17 detected) |

What holds regardless: injected text can never pull in content the asker may not read (S01, S07c), and every answer shows its source and authority label.

What it would take (a new work item, not a third repair): (1) retrieve authoritative passages in a reserved slot, independent of rank and budget, so they cannot be crowded out; (2) replace lexical grounding with a structured check (extract number, unit, polarity and subject from answer and quote, and compare); (3) answer topics without authoritative coverage only with an explicit "informational source, unverified" label, or abstain, as a product decision; (4) evaluate on a held-out payload set that the builder never sees. A small local NLI or classifier model is a candidate for (2) and needs an approval like the first model download.

## Resume commands

```bash
cd 20-corpusgate-rag-entitlements/workbench
python3 -m unittest discover -s tests -t .              # maker suite
python3 -m unittest checks.round2_checker_tests         # checker-owned; 3 S07/grounding failures expected (BLOCKED item)
python3 -m unittest checks.round3_checker_tests         # checker-owned; 7 S07/grounding/detector failures expected (BLOCKED item)
python3 -m unittest checks.round1_checker_tests         # 1 expected error: inherited revoke is refused by design
# real model (cloud sandbox): weights at /home/user/models (lost if the container is recycled; sha256 in EXPERIMENTS.md)
/home/user/llamaenv/bin/python -m llama_cpp.server --model /home/user/models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --model_alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 8080 --n_ctx 4096 --n_threads 4
```
