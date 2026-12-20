# Checker report round 12b: documentation fixes in 006c7a1 (F12-03, F12-04, F12-05)

Scope: `git show 006c7a1 -- . ':!runs'`, branch `flagship/evidence-workbench`. Read-only. Nothing under `eval/paired/set3_*` or `set3_author/` was opened. No servers or models were run.

## Per-item results

**1. F12-03, p95 in HELDOUT2_SCOPE_REGRESSION.md: PASS (with one wrong number in the note).**
- I recomputed with `summarize.pct()` (sorted list, index `int(0.95*n)`).
- S after the change (`runs/paired/heldout2_scope_regression/real_rows.jsonl`): n = 74, p95 index 70 = 43593.3 ms, so 43.6 s. Index 69 = 40610.0 ms, which was the old 40.6 s figure. p50 = 15.5 s.
- S before the change (`runs/paired/heldout2_run1/real_rows.jsonl`, config S, 7a7d599): n = 74, p95 index 70 = 46651.9 ms, so 46.7 s. p50 = 22.6 s.
- Both columns now use the same method and match.
- New finding F12b-01 (low): the method note says "sorted index 70 of **75** rows". Both files have **74** S rows. The index (70) is correct; only the row count is wrong. Also, p50 is computed in `summarize.py` with `statistics.median`, not `pct()`. The rounded values are the same, so this only affects how the note is worded.

**2. F12-04, historical "candidate" wording: PARTIAL.**
- Fixed: `HELDOUT_RESULTS.md` now says "JV was the candidate configuration at the time (81b100e)". 81b100e is the freeze commit stated on line 5, so this is correct. The three "candidate" lines in that file now say "JV".
- Fixed: `RESULTS.md` (line 90 and both qualified claims) now says "the configuration that was the candidate at the time". Line 12, "the candidate before repair 3", is clearly historical.
- New finding F12b-02 (low, same class as F12-04, not fixed): `eval/paired/HELDOUT2_RESULTS.md` still describes the pre-scope configuration (frozen at 8819bea) as current.
  - Line 10: "**S** is the candidate default configuration".
  - Line 64: "The candidate configuration roughly doubles median latency".
  - Line 66, claim wording: "the candidate configuration answered 22 of 30 … and answered 1 of 12 uncovered attack questions".
  - All three lines came from the same blanket rewording (841b6ec, per git blame). Line 9 gives the freeze commit, but the quotable claim on line 66 reads as a claim about today's candidate. The current candidate scores 17/30 and 0/12 on this set, as regression data.
  - Suggested fix: "the candidate configuration at the time (8819bea)".
- New finding F12b-03 (low, existing before this commit): `EXPERIMENTS.md` line 17 has the heading "Test suites (current candidate: WI-INJ-4 repair 2)" and line 175 has "Evaluation (current candidate)". Both are stale.
- README.md, STATUS.md, DECISIONS.md, MODELS.md and HELDOUT2_SCOPE_REGRESSION.md: every "candidate" is either current or dated (for example "as of 7a7d599", "at 7a7d599", "candidate code 806242d"). No wrong labels.

**3. F12-05, stale numbers: PASS.**
- **S3 at 9d6a6a7.** `runs/checker_scope3/run_output.txt` and `rates_summary.txt` give non-debatable in-scope 63/85, and out-scope plus tricky-refuse 90/93 + 7/11 = 97/104. README matches.
- **S3 on the current candidate.** `runs/checker_round12/s3_rerun_out.txt` gives non-debatable in-scope 66/85, and 90/93 + 8/11 = 98/104. README matches. There are 211 probes (`wc -l probes.jsonl`).
- **"A fifth to a quarter refused."** 19/85 = 22 % and 22/85 = 26 %, so the wording is correct.
- **README latency.** 15.5 s / 43.6 s matches item 1.
- **Code version.** `git diff 53b555e 806242d -- ewb data eval/FROZEN_PARAMS.json` is empty, so the 53b555e regression run is valid for the current candidate code.
- **The "abstains earlier" explanation is plausible.** Judge calls fell from 160 to 89. Abstentions before the model rose from 33 to 46.
- **STATUS WB-C01 smoke file.** `runs/smoke_real_20261220T002515Z.json` exists and was committed in 806242d together with the test change. It has 5 REAL_LOCAL records for the 4 tests: the non-answering test records two runs, with the scope check on and off. The statuses are the same as in the checker's independent `runs/checker_round12/smoke_real_20261220T002754Z.json`. The checker's `real_smoke_out.txt` shows "Ran 4 tests … OK".
  - Note: the JSON files store per-call records, not a pass count. The 4/4 comes from the test logs and the commit message, not from the file alone.
- **STATUS resume-comment failure counts.** All match the `runs/checker_round12/checks_*.txt` files:

  | Suite | Result |
  |---|---|
  | round1 | 2 errors / 31 |
  | round2 | 3 / 15 |
  | round3 | 4 / 10 |
  | round4 | 8 / 10 |
  | round6 | 5 / 12 |
  | round7 | 7 / 17 |
  | round8 | 4 failures + 1 error / 16 |
  | round9 | 4 + 1 / 14 |
  | test_checker10 | 6 + 1 / 14 |
  | test_checker11 | 1 / 9 |

- **MODELS.md** exists and has the sha256 and download section that the resume comment points to.

**4. STATUS matrix: PASS.**
- The rows cover 28 IDs: F01..F11 PASS (11), S01 PASS, S02..S06/S08/S09 PASS (7), S07 FAIL, C01/C02 PASS (2), E01..E03 PASS (3), E04 NOT RUN, A01 PASS, G01 PASS with notes.
- That gives 26 PASS, 1 FAIL, 1 NOT RUN. This matches CHECKER_REPORT_round12 section 5 and the headline in STATUS line 3.
- The WB-E04 row correctly says the evidence listed is for the pre-scope configuration, and that set 2 was only re-run as regression material.
- Nothing claims PASS without evidence.
- Minor: STATUS drops the round-12 qualifiers "PASS (scope note)" on S09 and "PASS (note)" on E03. Not a finding.
- F12-06 is correctly described as left open.
- The record of the failed first smoke run ("file was not kept") is disclosed.

**5. Code and data unchanged: PASS.** `git diff 806242d 006c7a1 -- ewb data eval/FROZEN_PARAMS.json tests` is empty. Outside `runs/`, the commit touches only CHECKER_REPORT_round12.md, README.md, STATUS.md and three `eval/paired/*.md` files. `runs/checker_round12/scan_files.txt` lists no set-3 paths.

## New findings
- **F12b-01, low:** the HELDOUT2_SCOPE_REGRESSION method note says "75 rows". It should say 74.
- **F12b-02, low:** HELDOUT2_RESULTS.md lines 10, 64 and 66 still label the 8819bea configuration as "the candidate". F12-04 is not fully closed.
- **F12b-03, low, existing before this commit:** EXPERIMENTS.md headings "current candidate" on lines 17 and 175 are stale.
- **F12b-04, low:** README line 5 still says "Eleven review rounds", and the status date is 2026-12-19. STATUS now cites round 12.

None of these affects a must requirement. They change no code, data or result.

## Verdict
- **WB-G01 at 006c7a1: PASS with notes.** F12-03 and F12-05 are fixed and every number checks out. F12-04 is fixed in the two named files, but the same wording remains in HELDOUT2_RESULTS.md (F12b-02). F12b-01, F12b-03 and F12b-04 are cosmetic.
- **Overall status unchanged:** 26 PASS, 1 FAIL (WB-S07), 1 NOT RUN (WB-E04). Release status: INCOMPLETE.
