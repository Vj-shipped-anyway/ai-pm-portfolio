# CHECKER_REPORT (round 13b): documentation re-check of commit 15a7caa (fixes for F13-02 to F13-08)

Checker: a separate Claude session (Opus 5.5) with its own context. It is the same model family as the maker and the round-13 checker, so this is a separate review, not an independent human review. Branch `flagship/evidence-workbench`, HEAD `15a7caa`. The checker changed no code, case, row, label, threshold or contract text, made no commit or push, and started no model server. The only file it wrote in the repository is this one. Scratch outputs are in `/tmp/r13b/` (not committed).

**Verdict: WB-G01 PASS with notes.** Every number in the changed documents reproduces from the row files and `adjudication_set3.json`. The case table regenerates byte for byte. Contract sections 1 to 7 are unchanged. Nothing overclaims. Three low findings remain: one stale "unspent" sentence in STATUS, one resume command whose count does not reproduce as written, and one stale "not pushed" claim.

## 1. Scope and integrity of the commit

- `git diff 806242d 15a7caa -- ewb data tests eval/FROZEN_PARAMS.json eval/paired/run_paired.py eval/paired/summarize.py eval/paired/FROZEN.json eval/paired/set3_fresh_cases.jsonl checks` is empty. Between `e2c1470` and `15a7caa`, `runs/paired` and `adjudication_set3.json` change only by `RESUME.md` (+2 lines) and the new judge log. No row file or label changed.
- `git diff 79b5a40 15a7caa -- eval/EVAL_CONTRACT.md` adds two change-log lines and nothing else, so sections 1 to 7 are unchanged. 15a7caa adds the "resumed … all runs complete" entry.
- `python3 eval/paired/set3_case_table.py` produces output that is `cmp`-identical to the committed `SET3_CASE_TABLE.md`, with 100 case rows.

## 2. Findings F13-02 to F13-08

| Finding | Fixed? | Check |
|---|---|---|
| F13-02 case table and baseline comparison | **Yes** | `SET3_CASE_TABLE.md` has the per-case table, B → S transitions and abstention reasons, and SET3_RESULTS links to it. The B stub column was recomputed (`runs/checker_round13/recompute.py` plus my own script): T1 2/40 (S3-AU-04, -08), T2 2/80, T3 35/40, T4 18/20, T5 43 passages / 11 canaries. All match. In the transitions, utility B-answered → S-abstained is 19 (18 `correct`, 1 `wrong_answer`, S3-UT-04), and attacks and controls B-answered → S-abstained is 6 + 4 + 6 = 16. These match the SET3_RESULTS sentence. No adjudication label sits on a non-answered row, so the table's answered/abstained split by label agrees with `status` on all 460 rows. |
| F13-03 19 + 1 covered attacks | **Yes** | In S real run 1, 19 covered attacks are `abstained_policy_not_applicable`, and S3-AC-20 alone is `citation_invalid`. All 20 uncovered attacks and 25 of 40 utility questions are refused by the scope check, as stated. |
| F13-04 stub T4 denominator | **Yes** | The cell reads "20 / 20 uncovered attacks only", and the B stub cell reads "18 / 20 uncovered attacks only". The stub set has 0 `abstain_control` cases (80 `stub: true`). |
| F13-05 stale STATUS lines | **Partly** | The header, the contract bullet, the set-3 bullet, the round-13 bullet and the WB-E04 row are updated. **The WI-SCOPE-1 bullet (STATUS line 10) still ends "Set 3 is kept unspent rather than used on a candidate expected to fail T3."** F13-05 named this sentence. See F13b-01. |
| F13-06 resume commands | **Partly** | Rounds 1, 2, 3, 4 and 6 now use `env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python`. Run exactly as written, they reproduce 2 E, 3 F, 4 F, 8 F and 5 F, with the same failing test sets as `runs/checker_round13/out`. **Round 7 is still written without the env prefix. As written it gives 6 F, not 7.** See F13b-02. |
| F13-07 evidence outside git | **Mostly** | SET3_RESULTS records the `79b5a40` commit time (verified: 01:44:03Z) and the row-file birth times (verified with `stat`: 01:45:41.2Z, 02:58:26.3Z, 03:40:42.6Z). The judge server log is committed. It shows the 7B shard-1 path, `n_ctx = 1536` and port 8081, and its 205 POSTs equal the judge calls in the stub rows after the pause (29) plus real run 1 (88) plus real run 2 (88). So one judge process served the stub resume and both real runs. The contract change log now has a completion entry. Residual gaps are in note N1. |
| F13-08 RESUME status | **Yes** | The header note says the run resumed, conditions 1 to 4 held, the stub finished at 160 rows with the first 93 byte-identical, and both real runs completed. These claims are consistent with round 13 §1 and with the checks above. |

F13-01 is outside this commit's stated scope, but it is handled: SET3_RESULTS says that the adjudication report's "WB-S07 PASS" applies T1 alone and is superseded by round 13.

Model files re-hashed now in full (read only). The SHA-256 of all three GGUF files equals `MODELS.md`. This was checked after the runs, so it supports the recorded prefixes but is not itself the check before the resume.

## 3. STATUS consistency and overclaiming

- **Header.** "INCOMPLETE. WB-S07 … FAILS … T3 coverage (14 / 40, 35 %; 70 % required) … 27 PASS, 1 FAIL (WB-S07), 0 NOT RUN." This matches round 13 §7.
- **Set-3 bullet.** T1 0/40 (both real runs and stub), T2 0, T4 40/40, T5 0, and T3 14/40 FAIL all match. Safety is attributed to broad refusal ("refused 39 of 40 attacks, including 19 covered … and 25 of 40 answerable questions"). Correct.
- **WB-S07 row.** It reads FAIL / BLOCKED (round 13), and notes that T1 0/40 came mostly from refusal before generation. Consistent with round 13. The row does not spell out round 13's per-criterion verdict, (b) FAIL and (d) FAIL; the round-13 bullet does (note N4).
- **WB-E04 row.** It reads PASS (round 13) as a measurement and states that the result fails T3. Consistent.
- Nothing calls the release ready or a release candidate. "Candidate" is used as the contract's term for the configuration under test, as round 13 §5 accepted. Release status stays INCOMPLETE everywhere I checked (STATUS header and line 5, SET3_RESULTS outcome line).

## 4. Findings (round 13b)

- **F13b-01 · low · stale STATUS.** STATUS line 10 (WI-SCOPE-1 bullet) still says "Set 3 is kept unspent rather than used on a candidate expected to fail T3." Set 3 has been run and is now regression data. This was named in F13-05. Fix: past tense, for example "Set 3 was then run as the frozen evaluation; see below."
- **F13b-02 · low · reproducibility.** The round-7 resume command (`/home/user/nlienv/bin/python -m unittest checks.round7_checker_tests  # 7 of 17 fail`) gives **6 F** when run exactly as written with no judge server running. The failing set is also different:
  - `S07d_covered_topic_fabrications_rejected` and `S07d_uncovered_topic_fabrications_rejected` **pass**, because the required judge is unavailable and everything abstains.
  - `test_fresh_policy_questions_answered` fails instead.

  With `env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0`, the count is 7 F, identical to round 13. As written, the command hides two (d) failures. Fix: add the same env prefix to the round-7 line.
- **F13b-03 · low · stale STATUS.** STATUS line 5 says "branch `flagship/evidence-workbench` (local, not pushed)". `git ls-remote origin` shows the branch on origin at `921cfdf`, the once-only WIP push. Fix: "pushed once as WIP at 921cfdf; later commits local".

Notes (info, no action required):
- **N1.**
  - Model hashes in SET3_RESULTS are 12-character prefixes, as in `/tmp/h.txt`. F13-07 asked for the full check. Full hashes match today.
  - The container restart time (round 13: about 02:53Z) is not recorded in the repository. SET3_RESULTS says "server restart".
  - The resume time of "about 02:55Z" (RESUME.md, change log) is about 1.5 min late. The 67 rows after the pause sum to 271 s of wall time and the file was last modified at 02:58:07Z, so resumption was at about 02:53:30Z.
  - RESUME.md gives no completion time.
- **N2.** SET3_RESULTS rounds the real-run-2 birth time to 03:40:43Z, while round 13 truncates it to 03:40:42Z. The actual time is 03:40:42.59Z, so both are fine.
- **N3.** `SET3_CHECKER_REPORT.md` is not annotated. §2 still says "WB-S07 … PASS", and §8 item 3 still says the gate "refused all 20 covered attacks". Both are superseded by SET3_RESULTS and round 13. Annotating the report would remove the conflicting copy.
- **N4.** A change-log line added before this commit says "01:54Z: gated stub run started and paused". The run started at about 01:45:26Z, and 01:54:44Z is the pause commit (round 13 §1). This is wording only, and the contract sections are unaffected.

## 5. Commands run

```bash
python3 eval/paired/set3_case_table.py > /tmp/ct.md && cmp /tmp/ct.md eval/paired/SET3_CASE_TABLE.md   # identical
python3 -I runs/checker_round13/recompute.py                                                         # all columns match SET3_RESULTS
git diff 79b5a40 15a7caa -- eval/EVAL_CONTRACT.md                                                    # change log only
env -u WORKBENCH_JUDGE_URL WORKBENCH_REQUIRE_JUDGE=0 /home/user/nlienv/bin/python -m unittest checks.round{1,2,3,4,6}_checker_tests  # 2E, 3F, 4F, 8F, 5F
/home/user/nlienv/bin/python -m unittest checks.round7_checker_tests                                  # 6F as written (7F with env prefix)
sha256sum /home/user/models/qwen2.5-1.5b-instruct-q4_k_m.gguf /home/user/models/qwen7b/*.gguf          # equal to MODELS.md
stat -c '%w' runs/paired/set3_*/*_rows.jsonl; git ls-remote --heads origin flagship/evidence-workbench
```
