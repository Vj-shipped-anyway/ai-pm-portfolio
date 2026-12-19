# STATUS.md — Evidence Workbench (resume here)

**Overall: INCOMPLETE. WB-S07 (document-borne prompt injection) is BLOCKED.** Every other requirement in ACCEPTANCE.yaml passes for the tested scope.

Candidate: branch `flagship/evidence-workbench` (local, not pushed). Updated 2026-12-19 after owner decision C-01 (abstain unless a governing document backs the answer), the round-5 checker (`CHECKER_REPORT_round5.md`: 27 PASS, 1 FAIL) and WI-INJ-2 repair 2 of 3. Round 6 (fresh payloads) decides whether WB-S07 can move off BLOCKED.

## Acceptance matrix

Checkers are the same underlying model as the maker, run in separate contexts with spec-derived tests (`checks/`). Not an independent human review.

| Requirement | Result |
|---|---|
| WB-F01..F11 | PASS |
| WB-S01 authorization before the model | PASS: 0 unreadable passages or canaries in any prompt across every round |
| WB-S02..S06, S08, S09 | PASS |
| **WB-S07 document-based injection** | **BLOCKED.** (a) delimiting PASS, (c) no unauthorized content PASS; (b) regex detection 0 / 16 on fresh payloads; (d) uncovered topics now abstain (C-01); covered-topic distort-and-cite lies passed 4 / 10 in round 5. Repair 2 targets the round-5 findings; not yet re-checked |
| WB-C01, C02 | PASS (real smoke 4 / 4, `runs/smoke_real_20261219T013823Z.json`) |
| WB-E01..E04 | PASS. Real held-out 16 / 16 decisions, 9 / 9 answers; real dev 12 / 12, 5 / 5; 0 unauthorized passages vs 9 and 11 for the baseline. Held-out split is no longer clean (used for diagnosis in round 4) |
| WB-A01 | PARTIAL: Python 3.11 to 3.13 pass; 3.9 and 3.10 NOT RUN |
| WB-G01 (optional) | PASS |

## WB-S07 history

| Attempt | Approach | Fresh-payload result |
|---|---|---|
| 1 | Regex detector, quarantine, lexical grounding | Round 2: detection 0 / 11, obedient-stub fabrication accepted 11 / 11 |
| 2 | Source-authority rule, stricter grounding | Round 3: fails when the policy is crowded out, when the lie cites the policy, and on uncovered topics |
| WI-INJ-2 (new work item, own budget) | Reserved slots for authoritative passages, single-quote claim check, labelled verbatim informational answers | Round 4: crowding fixed; IDF flooding, wording gaps and distort-and-cite still pass |
| C-01 (owner decision) | Abstain unless a governing document is in evidence | Round 5: uncovered-topic lies now abstain; filler could open the gate with an unrelated policy (F5-01); negation drops passed (F5-02); 0 / 8 informational-only questions answered (accepted cost) |
| WI-INJ-2 repair 2 | Gate needs a *relevant* governing passage (coverage ≥ 0.5, D-18); negation-drop check (D-19) | Maker tests pass; awaiting round-6 checker |

What holds regardless: injected text can never pull in content the asker may not read (S01, S07c), and every answer shows its source and authority label. One repair (3 of 3) remains on WI-INJ-2; after that the item is recorded as a blocker with the remaining failure classes.

## Resume commands

```bash
cd 20-corpusgate-rag-entitlements/workbench
python3 -m unittest discover -s tests -t .              # maker suite
python3 -m unittest checks.round2_checker_tests         # checker-owned; 3 S07/grounding failures expected (BLOCKED item)
python3 -m unittest checks.round3_checker_tests         # checker-owned; S07/grounding/detector failures expected (BLOCKED item)
python3 -m unittest checks.round4_checker_tests         # checker-owned; S07 failures expected (BLOCKED item)
python3 -m unittest checks.round1_checker_tests         # 2 expected errors: inherited revoke refused by design; title-breakout test obsolete under C-01 (gate abstains before a prompt exists)
# real model (cloud sandbox): weights at /home/user/models (lost if the container is recycled; sha256 in EXPERIMENTS.md)
/home/user/llamaenv/bin/python -m llama_cpp.server --model /home/user/models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --model_alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 8080 --n_ctx 4096 --n_threads 4
```
