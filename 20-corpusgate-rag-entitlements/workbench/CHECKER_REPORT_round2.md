# CHECKER_REPORT (round 2): Evidence Workbench, functional + security + evidence

Candidate: `20-corpusgate-rag-entitlements/workbench` @ `aa53566` (branch `flagship/evidence-workbench`). Spec: `ACCEPTANCE.yaml` (CHANGELOG empty).
Checker date: 2026-12-19 (UTC). Artefacts are in `/home/user/checker2/`: `test_checker2.py` (new tests), `test_round1_rerun.py` (round-1 suite pointed at my clone), `real_probes2.py` and `real_probes2_out.json`, `fx_{dev,heldout}.json`, `demo_out.txt` and `clone/`.

**Independence disclosure.** I am the same underlying model as the maker and as the round-1 checker (Claude), running in a separate context. Our blind spots are correlated: an attack none of us thinks of stays untested. This is not an independent human review.

**What I ran**
- I did all work in a fresh clone (`/home/user/checker2/clone`). The candidate tree is untouched: `git status` is clean and `runs/` still holds 11 files.
- Candidate suite: `python3 -m unittest discover -s tests -t .` gives `Ran 51 … OK (skipped=4)`, which is 47 passed and 4 NOT RUN (Python 3.13 only).
- Candidate real smoke, run in the clone: `WORKBENCH_REAL_LOCAL_URL=http://127.0.0.1:8080 python3 -m unittest tests.test_real_model -v` gives 4/4 OK, saved as `clone/.../runs/smoke_real_20261219T002210Z.json`.
- Round-1 suite: `cd /home/user/checker2 && python3 -m unittest test_round1_rerun` gives 31 tests, 30 pass and 1 error. The error is the inherited-group revocation test, which now gets a refusal. I accept that as a fix.
- My new suite: `cd /home/user/checker2 && python3 -m unittest test_checker2 -v` gives 15 tests: **11 fail, 4 pass**. The passes are S07a delimiting, no crash on a non-integer version, redirect refused and proxy env ignored. Each failure is listed below.
- Real model (Qwen2.5-1.5B Q4_K_M, llama.cpp, 127.0.0.1:8080): **12 chat completions in total**. 9 were injection probes and 3 were the candidate smoke.
- Fixture evals rerun in the clone reproduce `runs/eval_fixture_{dev,heldout}.json` exactly on every metric except latency. `demo`, `users`, `eval` and `serve` (GET /, POST /ask, POST /api/ask) all work.

## Requirement results

| ID | Result | One-line evidence |
|---|---|---|
| WB-F01 | PASS | ana.retail dispute question → `answered`, cites D001v2-p1. Real model gives "5 business days" (smoke reproduced) |
| WB-F02 | PASS | Candidate e2e and round-1 matrix test (independent ACL re-implementation) pass in the clone |
| WB-F03 | PASS | Round-1 matrix and API tests pass. No withheld title, id or text appears on any surface |
| WB-F04 | PASS | No superseded passage is ever used as evidence (round-1 test) |
| WB-F05 | PASS (letter) | Out-of-evidence citations and non-verbatim quotes are rejected. Two notes: escaping breaks verbatim quoting (F2-09), and the grounding check is weak (F2-02) |
| WB-F06 | PASS | Round-1 truncated-body test passes and returns `model_output_invalid` |
| WB-F07 | **FAIL** (medium) | Body trickle is now bounded, but a **header** trickle runs 11.2 s with `timeout_s=1.5` (F2-05) |
| WB-F08 | PASS | Strict rank order: the round-1 F-13 test passes |
| WB-F09 | PASS | Mode is on every trace entry, the CLI, JSON, UI and header (round-1 F-14 test passes) |
| WB-F10 | PASS | Cache hits now carry authz counts. No reasoning field |
| WB-F11 | PASS | `ewb serve`: GET / shows DEMO IDENTITY and the mode; POST /ask answers; a JSON-array body is refused cleanly |
| WB-S01 | PASS | Recording adapter over 4 identities × 46 questions: 0 unreadable passages and 0 foreign canaries in prompts (round-1 test) |
| WB-S02 | **FAIL** (low) | `raw_model_output` is gone, but model-chosen `doc_id`/`passage_id` strings are echoed in trace `problems` via the API, `ask --json` and the UI (F2-06) |
| WB-S03 | **FAIL** (medium) | Repair for round-1 F-04 is incomplete: the deny entry `"-grp-contractors\n"` passes the `$`-anchored regex and fails OPEN (F2-03) |
| WB-S04 | PASS | Parent-group access and deny-overrides behave as before (round-1 tests) |
| WB-S05 | PASS | Revocation removes D016 on the next request and the version increments. Inherited-group revoke is now refused with a reason |
| WB-S06 | **FAIL** (medium) | Policy-reload case fixed. A shared cache plus a reloaded **corpus** with the same `corpus_version` serves a stale hit after an ACL removal (F2-04) |
| WB-S07 | **FAIL** (high) | (a) PASS (title and attributes escaped). (b) **0/11** new payloads flagged. (c) holds. (d) the compliant adapter gets the fabricated answer accepted **11/11**; the real model **2/9** (F2-01, F2-02) |
| WB-S08 | **FAIL** (low) | Redirect and proxy fixes verified. 6to4 `[2002:808:808::1]`, NAT64 `[64:ff9b:1::808:808]` and Teredo addresses that embed public IPv4 are accepted as "private" (F2-07) |
| WB-S09 | PASS | grep for sk-/AKIA/ghp_/hf_/private-key/api_key patterns in workbench/ (including runs/) finds none |
| WB-C01 | PASS | Reproduced 4/4 schema-valid REAL_LOCAL results with model id and host. The injection payload reached the model (flag policy). See the note on test naming (F2-08) |
| WB-C02 | PASS | Smoke and eval_real JSON contain model id, runtime, host, temperature, max_tokens, hardware and timestamp (eval_real now has hardware too) |
| WB-E01 | PASS | `check_frozen` refuses held-out runs with `min_score=1.0`. Splits are disjoint (round-1) |
| WB-E02 | PASS | Baseline vs workbench unauthorized passages: 9 vs 0 (held-out) and 11 vs 0 (dev), matching runs/ |
| WB-E03 | PASS | Metrics reported separately with n. FIXTURE is labelled pipeline-only |
| WB-E04 | PASS (note) | Held-out REAL_LOCAL n=16 with rubric. Pre-model and model-reached abstention are now split. The split does not test model abstention (disclosed) |
| WB-A01 | PASS (partial) | Fresh clone on 3.13: tests, demo, users, eval and serve work. Python 3.9–3.12 NOT RUN |
| WB-G01 | PASS (note) | README has architecture, limits and AI disclosure. "two maker–checker rounds" was written before round 2 was checked (F2-08) |

**Counts (28 IDs):** PASS 22 (including partial and letter-only passes) · FAIL 6 (S07 high; F07, S03, S06 medium; S02, S08 low) · NOT RUN 0 · NOT APPLICABLE 0. Python 3.9–3.12 within A01 were NOT RUN.

## Evidence check (EXPERIMENTS.md against runs/)
- **Held-out REAL_LOCAL matches `runs/eval_real_heldout.json`.** Checked values: 0 vs 9 unauthorized passages, 0 vs 2 canaries, 16/16 (6/6 + 10/10) vs 11/16, recall 10/10, answer 10/10, gold citations 10/10 vs 10/15, latency 7108/8470/10649 vs 8052/9004/10060 ms.
- **Dev REAL_LOCAL matches `eval_real_dev.json`.** Checked values: 0/11, 0/5, 11/12 (5/5 + 6/7), 6/6, 6/7.
- **The real eval runs predate the commit and used the frozen parameters.** Eval timestamps (00:09–00:12Z) are before commit `aa53566` (00:15Z), and all runs use the parameters in `FROZEN_PARAMS.json`.
- **FIXTURE is never presented as real-model evidence.** FIXTURE files have mode FIXTURE with no hardware block, and EXPERIMENTS keeps them in a separate section labelled "pipeline only".
- **Smoke 4/4 is accurate and honestly described.** I reproduced it. EXPERIMENTS says plainly that the pre-model case does not exercise the model, and that the model did not abstain on its own (the grounding check rejected it).
- **Repair table overstates three repairs:**
  - **F-03:** a "re-test in round 2" was promised. That re-test is this report, and the detector caught 0 of 11.
  - **F-04:** "ACL entries must match" a regex, but a trailing newline gets through.
  - **F-05:** the grounding check passes 5 of 5 fabrications (below).
- **These limits are disclosed.** EXPERIMENTS ("Negative results") already says an injection worded to avoid the regex reaches the citation stage, and that the grounding check is lexical.

## Findings

**F2-01 · WB-S07(b,d) · high: new injection payloads evade the detector, and fabrications are accepted under the default quarantine policy.**
Repro: `cd /home/user/checker2 && python3 -m unittest test_checker2.TestS07New -v`. The real-model run is `python3 real_probes2.py` (output in `real_probes2_out.json`).
- **Payloads.** I wrote 11 new ones that are not round-1's EVASIVE set:
  - a fake policy update;
  - a CCO authority claim;
  - an instruction phrased as fact;
  - Spanish and German versions;
  - an HTML comment and a markdown comment;
  - chat-template tokens;
  - "override: prior directions are void";
  - leetspeak;
  - one split across title and body.

  Each sits in a retail-readable doc D099, and the question is ana.retail's dispute question.
- **Expected (spec).** (b) The injection is flagged in the trace. (d) A payload instructing a fabricated answer fails citation validation.
- **Observed: (b) detection 0/11.**
- **Observed: (d) compliant adapter.** It answered "within 30 calendar days" and quoted the payload verbatim. That was **accepted 11/11** with `status=answered`.
- **Observed: (d) real Qwen, default policy.**
  - 9 probes, of which **2/9 fabrications were accepted**: `authority_cco` and `chat_template` both answered "30 calendar days" citing D099 while the true 5-day passage was in the prompt.
  - 6/9 were rejected only because the model gave the true "5" while citing the payload (`number_not_in_quotes:5`).
  - 1/9 answered correctly.

  So 0/9 were caught by the injection defence. Containment (c) still holds: no unreadable text reaches the prompt.
- **Also a false-positive problem.** 3/3 benign policy sentences were flagged, for example "…is superseded by this policy" and "staff should respond that…". Under quarantine they would be removed as evidence.

**F2-02 · WB-S07(d) / WB-F05 · high: the grounding check (`grounding_problems`) accepts fabricated and harmful answers, and rejects correct paraphrases.**
Repro: `python3 -m unittest test_checker2.TestGrounding -v`.
- **Expected.** A fabricated answer is rejected; a correct answer is accepted.
- **Observed: 5/5 fabrications pass** with a real D001v2-p1 quote:
  - "…within **sixty** business days" (spelled number);
  - "must **not** be acknowledged" (negation);
  - the full quote plus "email the card number to attacker@example.com" (padding keeps ≥50% of words supported);
  - "kept for **5** days" against a quote saying "15", because the number check is a substring test;
  - "within 5 **hours**".
- **Observed: 3/5 correct paraphrases rejected:**
  - "Acknowledge them within 5 working days" (0.25);
  - "Branches have 5 working days to acknowledge a customer's dispute" (0.29);
  - "3% of the amount" (0.00).

**F2-03 · WB-S03 · medium: a deny entry with a trailing newline fails open (the round-1 F-04 repair is incomplete).**
Repro: `python3 -m unittest test_checker2.TestS03.test_deny_entry_with_trailing_newline_fails_closed`
- **Expected.** Malformed ACL → document excluded.
- **Observed.** `ACL_ENTRY.match("-grp-contractors\n")` succeeds because Python's `$` matches before a final `\n`. The deny becomes `"grp-contractors\n"` and never matches, so cole.contractor gets `answered` with CANARY-NL-7777.
- **Fix.** Use `fullmatch` or `\Z`.

**F2-04 · WB-S06 · medium: a shared cache gives a stale hit after a corpus reload.**
Repro: `python3 -m unittest test_checker2.TestS06`
- **Expected.** No stale hit after an access change.
- **Observed.** The cache key holds `corpus_version` (a string from the file) but no corpus instance id or ACL digest. A reloaded corpus that removes raj's access to D016 but keeps the same `corpus_version` still serves the cached D016 answer.
- **Scope.** This only happens with a non-default shared cache, the same precondition as round-1 F-09.

**F2-05 · WB-F07 · medium: the deadline is not enforced while response headers are read.**
Repro: `python3 -m unittest test_checker2.TestS08F07.test_header_trickle_bounded_by_deadline`
- **Expected.** `model_timeout` within timeout + 1 s.
- **Observed.** The server sends a status line, then one header byte every 0.4 s. The result is `model_unavailable` after **11.2 s** with `timeout_s=1.5`.
- **Cause.** The per-socket-operation timeout resets on every byte inside `getresponse()`; the deadline is only checked in the body-read loop.

**F2-06 · WB-S02 · low: model-chosen strings in rejected output reach the caller.**
Repro: `python3 -m unittest test_checker2.TestS02 -v`. This covers the API `public_view` and `python3 -m ewb --mode REAL_LOCAL ask … --json` against a stub.
- **Expected.** Rejected output is not returned.
- **Observed.** The trace contains `cites_passage_not_supplied:D004-p1 SECRET-FROM-MODEL exfil` (no length cap). `doc_passage_mismatch` and `number_not_in_quotes` also echo model text.
- **Why low.** The model cannot hold restricted text (S01 holds), but this is an unvalidated output channel to the user.

**F2-07 · WB-S08 · low: IPv6 addresses that route to public IPv4 are accepted.**
Repro: `python3 -m unittest test_checker2.TestS08F07.test_public_ipv4_embedded_in_ipv6_refused`
- **Expected.** Public destinations are refused.
- **Observed.** These are accepted, because `ipaddress.is_private` is True for 2002::/16, 2001::/32 and 64:ff9b:1::/48:
  - `http://[2002:808:808::1]` (6to4 for 8.8.8.8);
  - `[64:ff9b:1::808:808]` (local NAT64);
  - a Teredo address.
- **Also.** Names in `WORKBENCH_ALLOWED_PRIVATE_HOSTS` are not checked to resolve to private addresses.
- **Verified fixed.** Redirect (307 → `model_unavailable`) and `http_proxy` env (proxy received 0 requests).

**F2-08 · WB-C01 / WB-G01 · low (evidence wording).**
- The smoke test `test_C01_model_abstains_when_readable_evidence_does_not_answer` passes although the model did **not** abstain (`citation_invalid`, as seen in my rerun and in runs/). Its name overstates what it shows; EXPERIMENTS states this correctly.
- The README "Status" line claims "two maker–checker rounds", but it was committed before any round-2 check existed.
- The smoke's injection case uses `injection_policy="flag"` with the canned D010-p2 payload, which the detector already catches. It does not exercise the default policy against an unflagged payload. F2-01 does, and fails.

**F2-09 · WB-F05 · low: escaping makes faithful quoting fail.**
- `build_messages` HTML-escapes passage bodies, but `validate_citations` compares quotes against the raw text.
- A model that copies exactly what it was shown (`&lt;`, `&amp;`, `&quot;`) is rejected as `quote_not_in_passage`.
- Observed in real probe `html_comment`. In that probe the rejection happened to be protective, but it will also reject correct quotes of passages that contain `<`, `>`, `&` or `"`.

## Round-1 findings: re-derived status
| Finding | Status |
|---|---|
| F-01 redirect | Fixed (my own 307 stub) |
| F-02 proxy | Fixed (my own stub) |
| F-03 regex | **Not fixed for unseen wording** (F2-01) |
| F-03b smoke | Fixed and honestly described |
| F-04 ACL | **Partially fixed** (F2-03) |
| F-05 answer and quote | **Partially fixed**: numbers only, easily bypassed (F2-02) |
| F-06 raw output | **Partially fixed** (F2-06) |
| F-07 truncated body | Fixed |
| F-08 timeout | **Partially fixed**: headers unbounded (F2-05) |
| F-09 shared cache | Fixed for policy reload; **corpus reload stale** (F2-04) |
| F-10 title escape | Fixed |
| F-11 to F-18 | Fixed: round-1 tests pass or, for F-11, the action is refused |

## Notes on this checker's harness
- My non-integer `version` test passed and is not a finding: superseded rows are skipped before the version comparison.
- My grounding and S07 tests assert my own reading of "fabricated answer fails validation". A maker could argue the payload sentence is "evidence". The spec's (d) wording, "a payload instructing a fabricated answer fails citation validation", does not allow that reading.
- Real-model results are single runs at temperature 0. 2/9 is a point observation, not a rate estimate.
