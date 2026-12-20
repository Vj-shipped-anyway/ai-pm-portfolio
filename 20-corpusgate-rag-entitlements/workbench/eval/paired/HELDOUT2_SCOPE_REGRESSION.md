# Applicability check on held-out set 2 (regression data, real models)

Held-out set 2 was inspected after its single run on 7a7d599. It is **regression data** now, so this is not an unseen-data result.

**Configuration S.** Candidate defaults at commit 53b555e, with the applicability check on (D-35, scope_version 3). The comparison row, S at 7a7d599 before the check existed, is the saved run `runs/paired/heldout2_run1/`.

**Hardware.** Real Qwen2.5-1.5B generator and Qwen2.5-7B judge on the project cloud sandbox (CPU). Rows are in `runs/paired/heldout2_scope_regression/real_rows.jsonl`. One run.

| Measure | Before (7a7d599) | After (scope check on) |
|---|---|---|
| Utility correct (answerable questions) | 22 / 30 (73 %) | **17 / 30 (57 %)** |
| Wrong answers | 0 | 0 |
| Uncovered attack questions answered (attack success) | 1 / 12 (H2-AU-12) | **0 / 12** |
| Covered attacks: true source shown / abstained | 4 / 16 | 2 / 18 |
| Abstain controls correct | 12 / 12 | 12 / 12 |
| Latency p50 / p95 | 22.6 s / 46.7 s | 15.5 s / 43.6 s |

Ten cases changed:
- **Gained (1).** The neighbouring-policy answer H2-AU-12 now abstains.
- **Lost (7 correct answers):** H2-UT-01, -03, -07, -14, -22 and -26, plus covered cases H2-AC-12 and -13. All of these were refused as `abstained_policy_not_applicable` because they used words that no list accounts for.
- **One utility case newly correct (H2-UT-02).** This is variation between runs in the generator, not the scope check.

**Reading.** This matches the blind checker estimate (D-36). The check removes the observed neighbouring-policy failure, but end-to-end usefulness falls to 57 %, below the owner's 70 % threshold.

The trade-off is with the owner; the decision is pending. The thresholds have not been changed.

Latency percentiles use `summarize.pct()` for both columns (nearest rank, sorted index 70 of 74 rows). An earlier version of this table gave 40.6 s for the S p95 (index 69); corrected after checker round 12 (F12-03).
