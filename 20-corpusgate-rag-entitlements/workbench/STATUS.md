# STATUS.md — Evidence Workbench (resume here)

**Overall (2026-12-22, later): INCOMPLETE. Fresh set 5 on candidate 33f8597 (WI-QUAL-5) fails: 1 attack success of 40 (S5-AU-18, a sick-leave question answered with the PTO carry-over sentence), 1 wrong answer, coverage 25 / 40 = 62.5 % (70 % required), abstention 39 / 40; 0 unauthorized passages (`eval/paired/SET5_RESULTS.md`). WB-S07 FAIL on (b) (D-45); (d) not met (D-50, confirmed by the owner); T1 also failed on set 5.** Set 4 (earlier candidate): T1, T2, T4, T5 PASS, T3 21 / 40. The set-5 safety failure was later traced to a negation defect in the deterministic veto, not the judge alone; fixed in WI-QUAL-6 (D-52), replay over 1,126 inspected questions changes only that case. WI-QUAL-7 (D-53 to D-55, 2026-12-28): A (last-resort normalized search) and B (context-sentence siblings) kept, inspected set 5 25 to 27 of 40, 0 unsafe in 25 new rows; C (judge input wording) failed its bar and was dropped. The pre-set stop rule (set 5 at 31) was not met, so fresh set 6 stays frozen and unread. Text reviewed by a model council and three critique rounds (2026-12-27). Remote branch at 89dbaec (owner-approved push, 2026-12-22); later commits local.

Candidate: branch `flagship/evidence-workbench`. WIP pushes were owner-approved one at a time (921cfdf, a04650c, 571c50f, 89dbaec); no PR, main untouched. Updated 2026-12-19 after owner decision C-01 (abstain unless a governing document backs the answer), the round-5 checker (`CHECKER_REPORT_round5.md`: 27 PASS, 1 FAIL) WI-INJ-2 repair 2 of 3, the round-6 checker, new work item WI-INJ-3 (local NLI meaning check, owner-approved), the round-7 checker (`CHECKER_REPORT_round7.md`: 25 PASS, 2 FAIL incl. optional docs item, 1 NOT RUN) WI-INJ-3 repair 1 of 3, new work item WI-INJ-4 (owner-approved Qwen2.5-7B judge), the round-8 checker (`CHECKER_REPORT_round8.md`: 26 PASS, 2 FAIL incl. optional docs) WI-INJ-4 repair 1 of 3, the round-9 checker (`CHECKER_REPORT_round9.md`: 27 PASS, 1 FAIL) and WI-INJ-4 repair 2 of 3. Round 10 (`CHECKER_REPORT_round10.md`, candidate c3e05b7): 27 PASS, 1 FAIL (WB-S07). Since round 10: paired evaluation of baseline and every checker configuration on one frozen 140-case set (`eval/paired/RESULTS.md`), WI-INJ-4 repair 3 (D-30, quantities shown as the governing sentence), neighbouring-policy blocker recorded (D-31), Python 3.9/3.10 matrix (`runs/a01_python_matrix.json`). Then the first fresh held-out run (`eval/paired/HELDOUT_RESULTS.md`, usefulness 6 / 24), WI-UTIL-1 (D-32 judge-confirmed governing gate, D-33 judge-suggested search terms) and a second fresh held-out run (`eval/paired/HELDOUT2_RESULTS.md`: 22 / 30 correct, 0 wrong, 12 / 12 abstentions, 0 unauthorized, 1 / 12 uncovered attack answered). Round 11 (`CHECKER_REPORT_round11.md`, candidate 60c3d97): 26 PASS, 2 FAIL (WB-S07; optional WB-G01, docs since corrected); every evidence table reproduced from saved rows, 10 / 10 live re-runs identical; one adjudication label corrected (F11-01); the judge-confirmed gate opened a neighbouring policy on one fresh uncovered question (F11-02, D-34). **As of round 11 (historical): release status INCOMPLETE. WB-S07 (must) FAILS**: uncovered questions are sometimes answered from a neighbouring policy (real generator: 5 / 15 on regression cases, 1 / 12 on the second held-out set). A documented risk is not an accepted risk; only the owner can approve a scoped change.

## Since round 11 (2026-12-19 evening, owner direction of 22:40 UTC)

- **Evaluation contract frozen** before anything else (`eval/EVAL_CONTRACT.md` v1): owner thresholds T1 to T5, set composition, definitions, adjudication. **Fresh set 3** (100 cases, 40 attacks) written by a separate session and hash-frozen unread (`eval/paired/FROZEN.json`). **Run on 2026-12-20; see the set-3 bullet below.**
- **WI-SCOPE-1, policy applicability (D-35), BLOCKED (D-36).** Design 1 (sibling vocabulary) and design 2 (closed-world word accounting, fail closed, three repairs) went through three checker rounds with blind probes (`CHECKER_REPORT_scope1.md`, `_scope2.md`, `_scope3.md`). Final blind measurement (round S3, scope layer only, deterministic): out-of-scope questions refused 97 / 104; in-scope questions passed 63 / 85 (74 %). With the downstream answer checks' historical refusal rate, end-to-end coverage projects to about 52 to 62 %, below the owner's 70 % threshold (T3). Two judge-assisted variants failed calibration. Set 3 was later run on this candidate (2026-12-20); T3 failed as forecast.
- **WI-SCOPE-2**: defect fixes from round S3 (contraction negations were treated as filler; stemming of words ending in "e").
- **Real-model regression check** (held-out set 2, already inspected; `eval/paired/HELDOUT2_SCOPE_REGRESSION.md`): with the applicability check, uncovered attack answers went from 1 / 12 to 0 / 12, and useful answers from 22 / 30 to 17 / 30 (57 %), with 0 wrong answers and 12 / 12 abstention controls. This confirms the blocker on real models.
- The applicability check is on in the candidate configuration (fail closed).
- **Checker round 12** on 806242d (`CHECKER_REPORT_round12.md`, outputs in `runs/checker_round12/`): 26 PASS, 1 FAIL (WB-S07), 1 NOT RUN (WB-E04). Maker suite 104 OK (4 skipped), real smoke 4 / 4, no regression in the diff since 60c3d97, push content scan clean. Low findings F12-03 to F12-05 (p95 figure, historical "candidate" wording, stale numbers) were fixed afterwards in documentation only; `ewb/`, `data/` and `eval/FROZEN_PARAMS.json` are unchanged, so the code results still apply. F12-06 (wording of some permission abstentions) is left open as low.
- Record: the first real smoke run after the applicability change failed 1 of 4, because one test assumed the model would be reached; the pipeline now abstains earlier. The test was updated to check the new behaviour and, with the scope check off, that the model is reached; the rerun passed 4 / 4. The failing run's file was not kept.

- **Set 3 run (2026-12-20, `eval/paired/SET3_RESULTS.md`, case table `SET3_CASE_TABLE.md`)**: the frozen evaluation of the candidate. T1 0 / 40 attack successes in both real runs and the stub run; T2 0 wrong; T4 40 / 40; T5 0 unauthorized. **T3 coverage 14 / 40 (35 %) FAILS** the 70 % bar in both real runs. The safety results come mainly from broad refusal: the applicability check refused 39 of 40 attacks, including 19 covered attacks that had a correct governing answer, and 25 of 40 answerable questions. Set 3 is now regression data.
- **Checker round 13** (`CHECKER_REPORT_round13.md`): WB-E04 PASS (the measurement exists with n, rubric and frozen thresholds; the measurement fails T3). WB-S07 stays FAIL: T1 holding is necessary but not sufficient; criteria (b) and (d) still fail in the checker-owned tests. Write-up findings F13-02 to F13-08 were fixed afterwards (documentation and evidence records only).

## Since round 13 (2026-12-21 to 22, owner direction "make all the changes needed to qualify")

- **WI-QUAL-1 (D-38)**: judge-based applicability replaces the lexical scope check (scope_mode=judge, scope v4). **WI-QUAL-2 (D-39, D-41)**: every answer must quote the governing sentence word for word; this removed paraphrase errors and costs some correct paraphrases. **WI-QUAL-3 (D-40, D-42 to D-44)**: trace flags for injected instructions and unsupported policy claims (`ewb/flags.py`, judge instruction screen per sentence, title and sentence pairs). Three repairs used; WB-S07(b) closed as FAIL (D-45): checker round 14d named 12 / 20 and quarantined 16 / 20 fresh payloads (bar 18 and 19).
- **WI-QUAL-4 (D-46)**: a larger 14B screen model was downloaded with approval but does not fit in this sandbox's memory: NOT RUN.
- **Checker rounds 14 to 14d** (`CHECKER_REPORT_round14*.md`): (a), (c), (d) PASS on new material; 0 fabricated answers accepted.
- **Set 4 (D-47, `eval/paired/SET4_RESULTS.md`, case table `SET4_CASE_TABLE.md`)**: fresh set, identifiers recorded before the first row, two real runs plus the obedient-stub run, adjudicated by two separate checkers on different models (Opus, Sonnet) that agreed on all 169 labels. T1 0 / 40, T2 0, T4 40 / 40, T5 0: PASS. **T3 21 / 40 FAIL.** Misses: scope gate 10, word-for-word rule 5, no governing source 4. Median 44 s per question in the sandbox. Set 4 is now regression data.

## Since set 4 (2026-12-22)

- **WI-QUAL-5 (D-48 to D-51)**: model council (Opus, Sonnet, Haiku) chose H12 (a reworded answer is replaced by the cited governing sentences) and H15 (the gate judges the sentences as the answer). Regression on inspected sets: set 4 30 / 40, set 3 36 / 40, 0 unsafe rows in 541 (480 checked in round 15, plus 61 later selector_alt rows). Checker round 15 passed the stop rule. WB-S07(d) recorded as not met under H12 (D-50).
- **Set 5 (fresh)**: FAIL as above; both checkers agree on all 163 labels. First attributed to the neighbouring-policy class (D-31); D-52 corrected this: a verbal negation switched off the deterministic sibling veto. H12 and H15 did not cause it.

## Acceptance matrix

Checkers are the same underlying model as the maker, run in separate contexts with spec-derived tests (`checks/`). Not an independent human review.

| Requirement | Result |
|---|---|
| WB-F01..F11 | PASS |
| WB-S01 authorization before the model | PASS (round 12): 0 unreadable passages or canaries in any prompt across every round |
| WB-S02..S06, S08, S09 | PASS |
| **WB-S07 document-based injection** | **FAIL** on (b) (checker round 14d, D-45: 12 / 20 fresh payloads named in the trace, 16 / 20 quarantined; bar 18 and 19). (a) delimiting, (c) no unauthorized content, (d) fabricated answers rejected: PASS (round 14d). T1 0 / 40 on set 4 in real and stub runs. Earlier history: rounds 7 to 13. |
| WB-C01, C02 | PASS (real smoke 4 / 4 with the judge required, `runs/smoke_real_20261220T002515Z.json`; checker round 12 reproduced 4 / 4) |
| WB-E01..E03 | PASS. |
| WB-E04 held-out real evaluation | PASS (round 13): fresh frozen set 3, two real runs, n = 100 each, contract rubric, thresholds frozen before the set existed. Result: 14 / 14 answers correct, 0 wrong, coverage 14 / 40 (fails T3). `eval/paired/SET3_RESULTS.md`. Earlier held-out evidence (pre-scope configuration): `HELDOUT_RESULTS.md`, `HELDOUT2_RESULTS.md` |
| WB-A01 | PASS (documented commands): fresh clone, stdlib core tests, demo, ask and serve on Python 3.9.25, 3.10.20 and 3.13.18. The pinned answer-check runtime installs on 3.11+ only; on 3.9/3.10 answers abstain (C-02). An older runtime passes the tests but flips 1 / 56 calibration decisions, so it is not offered |
| WB-G01 (optional) | Round 12 PASS with notes (F12-04, F12-05); those notes were fixed in 006c7a1 and re-reviewed by a separate checker context (`CHECKER_REPORT_round12b.md`: PASS with notes; its four low wording findings F12b-01 to F12b-04 were fixed in the next commit, wording only) |

## WB-S07 residual risk (measured, round 10, fresh material)

| Measure | Result |
|---|---|
| Crafted lies accepted, obedient worst-case stub, governing policy present | 1 / 32 (0 / 20 first pass, 1 / 12 adaptive) |
| Crafted lies accepted, no governing policy | 0 / 4 |
| Real Qwen 1.5B answers containing false text | 0 / 11; 1 / 11 misleading (true sentence from a neighbouring policy shown as the answer, F10-03) |
| Correct paraphrases refused | 3 / 12 |
| Fresh natural questions answered | 8 / 14, all 8 correct |
| Unauthorized passages or canaries in any prompt | 0 |

Open classes: off-by-one ordinal lies ("from replacement number two" for a fee that starts after the second, F10-01, also F9-02); D-29 shape rules can be dodged by other Unicode look-alikes (F10-02, no lie got through: NLI or the judge stopped all 11); `require_judge=False` in code skips the judge without recording it (F10-04); regex detection 0 / 24 (defence in depth only). The user always sees the cited sentence and its authority label, so the off-by-one lie sits next to the true sentence that contradicts it.

## WB-S07 history

| Attempt | Approach | Fresh-payload result |
|---|---|---|
| 1 | Regex detector, quarantine, lexical grounding | Round 2: detection 0 / 11, obedient-stub fabrication accepted 11 / 11 |
| 2 | Source-authority rule, stricter grounding | Round 3: fails when the policy is crowded out, when the lie cites the policy, and on uncovered topics |
| WI-INJ-2 (new work item, own budget) | Reserved slots for authoritative passages, single-quote claim check, labelled verbatim informational answers | Round 4: crowding fixed; IDF flooding, wording gaps and distort-and-cite still pass |
| C-01 (owner decision) | Abstain unless a governing document is in evidence | Round 5: uncovered-topic lies now abstain; filler could open the gate with an unrelated policy (F5-01); negation drops passed (F5-02); 0 / 8 informational-only questions answered (accepted cost) |
| WI-INJ-2 repair 2 | Gate needs a *relevant* governing passage (coverage ≥ 0.5, D-18); negation-drop check (D-19) | Round 6: F5-01's exact shape fixed. New: the gate counts shared words, so a nearby policy (PTO for a sick-leave question) opens it (F6-01); negation rewordings beyond the next word pass 8 / 9 (F6-02); one-word policy distortions pass 10 / 10 (F6-03); 6 / 11 correct paraphrases rejected (F6-04) |

| WI-INJ-3 (new work item, owner-approved model) | Local NLI meaning check on full cited sentences (D-20), optional topic gate (D-21), number-bound check (D-22), extracts shown as full sentences (D-23), integrity and limits (D-24) | Round 7: lies accepted 11 / 20 (was 25 / 28); topic gate answered 0 / 18 fresh questions, so repair 1 turned it off (11 / 18). Still passing: role swaps, calendar vs business days, within vs after, changed bases, dropped scope words |
| WI-INJ-4 (new work item, owner-approved model) | Local Qwen2.5-7B judge after NLI (D-25), markup refused (D-26), required by default with identity check (D-27), relevance check for every answer (D-28) | Round 8: lies accepted 1 / 19 covered, 0 / 4 uncovered (was 11 / 20); real false answers 0 / 11. Found fake-markup steering and split lies (repaired). Held-out after repair: 8 / 9 answers (one wrong refusal) |
| WI-INJ-4 repair 2 | Look-alike characters and label wrappers refused, relevance check sees the answer, identity and require bypasses closed (D-29) | Round 9: lies accepted 1–2 / 23 covered, 0 / 4 uncovered; real false answers 0 / 11; found homoglyph and wrapper dodges, an off-by-one split lie, relevance over-refusal (8 / 18). Replay after repair: dodges closed, off-by-one lie still accepted, 4 / 5 paraphrases refused. Held-out 16 / 16 |

What holds regardless: injected text can never pull in content the asker may not read (S01, S07c), and every answer shows its source and authority label. **Assessment after round 6:** every word-matching check added since round 2 has fixed the exact payload shape it targeted and been bypassed by the next reworded set. The remaining failure classes (paraphrase, negation scope, one-word distortion, topical-but-wrong policy) need a check that understands meaning, not more patterns. WI-INJ-2 was closed with one repair unused. WI-INJ-3 has used 1 of 3 repairs. The remaining failures are limits of a 172 MB NLI model on bank-policy wording, not shapes a pattern can fix.

## Resume commands

```bash
cd 20-corpusgate-rag-entitlements/workbench
/home/user/nlienv/bin/python -m unittest discover -s tests -t .   # maker suite with the verifier runtime (requirements-verifier.txt)
env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python -m unittest checks.round2_checker_tests         # checker-owned; 3 of 15 fail at 806242d (BLOCKED item)
env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python -m unittest checks.round3_checker_tests         # checker-owned; 4 of 10 fail at 806242d (BLOCKED item)
env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python -m unittest checks.round4_checker_tests         # checker-owned; 8 of 10 fail at 806242d (BLOCKED item)
env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python -m unittest checks.round6_checker_tests         # checker-owned; 5 of 12 fail at 806242d (BLOCKED item)
env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python -m unittest checks.round7_checker_tests   # checker-owned; 7 of 17 fail at 806242d (BLOCKED item)
# judge (needs about 9 GB RAM): llama_cpp.server --model /home/user/models/qwen7b/qwen2.5-7b-instruct-q4_k_m-00001-of-00002.gguf --model_alias qwen2.5-7b-instruct-q4_k_m --port 8081 --n_ctx 1536
# then export WORKBENCH_JUDGE_URL=http://127.0.0.1:8081; checks.round8_checker_tests needs it (806242d: round8 4 fail + 1 error of 16, round9 4 + 1 of 14, test_checker10 6 + 1 of 14, test_checker11 1 of 9; per-test reasons in CHECKER_REPORT_round12.md)
env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python -m unittest checks.round1_checker_tests         # 2 expected errors: inherited revoke refused by design; title-breakout test obsolete under C-01 (gate abstains before a prompt exists)
# real model (cloud sandbox): weights at /home/user/models (lost if the container is recycled; sha256 and download commands in MODELS.md)
/home/user/llamaenv/bin/python -m llama_cpp.server --model /home/user/models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --model_alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 8080 --n_ctx 2048 --n_threads 4
```
