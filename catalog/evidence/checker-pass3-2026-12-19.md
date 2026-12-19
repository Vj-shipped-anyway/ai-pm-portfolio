# Checker report 3: catalog/projects.json and explorer/ at d27098c (showcase/explorer)

Checker: separate agent context from the maker, but the **same model family**, so this review is not fully independent. Nothing under /tmp/repo was edited. Scratch copy: /tmp/checker/work3/repo. Scripts: /tmp/checker/scripts3/ (scan.py, stubscan.py) plus inline scans.

## Reproducibility
- On the copy, `build_catalog.py` + `build_explorer.py` regenerate catalog/ and explorer/ with no git diff; `validate_catalog.py`: "77 projects, 0 problem(s)". The validator does not catch any finding below.
- `git diff 9bf6d7a d27098c` touches no project folder, so the check log for candidate 9bf6d7a still describes the project code at HEAD.
- Counts on the index match projects.json: 77 = 27 + 50; 51 verified + 26 partial; 77 demos; 0 real inference; 13 fixture (01 03 06 10 14 17 20 27 63 67 68 69 77); 64 none.
- No model client import in any src/ (only 26/data/real/fetch_bpi2012.py does network I/O).

## 1. Status of earlier findings

| id | status | evidence |
|---|---|---|
| N1 | PARTIAL | 06, 10, 17, 20 now have reviewed fixture overrides; validator gate exists. Gaps: 37 and 04 (R1, R2) and the index "none" definition (R3). |
| N2 | RESOLVED | 53→02, 61→15/28, 75→49 removed. Script printed the sentence behind all 50 builds_on links: every one uses extends/takes/lifts/follows/carries/moves/borrows/builds on/re-skins/rebuilds/uses. Weakest: 37→28 "in the shape of" (acceptable). |
| N3 | PARTIAL | The mid-parenthesis fragment is gone, but 03 limitations now hold a table-cell fragment ending in "\|" and two Step-1 modeled results (R5). |
| N4 | PARTIAL | 13, 16 and 24 now capture their limits; 04/05/07/09 are non-empty. But 14 and 19 capture only the lead-in sentence and drop the items (R4); 04/05/07/09 items are mostly cost estimates (R6); 07's code-vs-design gap is absent (R8). |
| N5 | PARTIAL | Fixed: 15, 29, 30 (CRE), 22 (KYC), 06, 08 (audit), 72, 73, 26, 13, 44, 52, 75 cost, 71 fraud. Still wrong: 03 "fraud and disputes" (named in N5). New of the same class: R12. |
| N6 | RESOLVED | `summary_note` for 03 and 10 is shown on the index card and on the page ("What is built"). No other case-study summary names vendor products or a deployment without a qualifier. |
| N7 | RESOLVED | The footer now names 26's real-data mode. |
| N8 | RESOLVED | 12 now captures the 🔴 "live joins … designed, never tested" line and the ARCHITECTURE-only sentence. The caveat now points to "the limitations section and the README". The 07 residual is tracked as R8. |
| N9 | RESOLVED | schema.md uses `product_as_designed`, the right tagline rule and the dependency-verb builds_on rule. The explorer says "docstring summary". |
| N10 | RESOLVED | The 24 root-table duplicate is gone. Its 5 items are distinct. |
| F1 | PARTIAL | Product is labelled as designed, with a "What is built" line for 03 and 10. 07 still says "reconciles against vendor billing APIs" with nothing on the page saying the scripts read CSVs (R8). |
| F11 | RESOLVED | The rule is written in overrides `_about`. 20 is fixture with a quote; 47 is none with a reason. Residual inconsistency in projects the rule never reached: R1, R2. |
| F13 | OPEN | 01's retraction bullet ("being re-modeled … not restating them as findings") is still a Modeled result. It is acknowledged in the review log. |
| F14 | PARTIAL | Same as N5. |

Totals (14 items): RESOLVED 7 (N2, N6, N7, N8, N9, N10, F11), PARTIAL 6 (N1, N3, N4, N5, F1, F14), OPEN 1 (F13), DISAGREE 0.

## 2. New findings (regression hunt over all 77, plus sample and read-through)

| id | field | severity | evidence | fix |
|---|---|---|---|---|
| R1 | inference, 37 | medium | 37 README:30 "the retrieval system in the runs is a toy stand-in"; README:67 "**The retrieval system is a stand-in**: a keyword index". Labelled none, with no override. 20 (a stub TF-IDF retriever) was relabelled fixture for the same pattern. Validator MODEL_ROLE (build_catalog.py:270) matches "retriever" but not "retrieval system", so the gate does not fire. | Add a reviewed override for 37 (fixture by the 20 precedent, or none with a reason that separates it from 20). Widen the regex to cover `retriev\w*` and "canned". Recount (it would become 14 fixture). |
| R2 | inference and evidence, 04 | medium | README:105 "the LLM-as-judge portion … instead of the **canned scoring** in the synthetic data"; README:11 "no assistant or judge model runs". There is no override. 01 (fixed mock verifier scores) is fixture, while 04 (canned judge scores) is none, and no reasoning is recorded. `inference_evidence` says "README has no explicit statement", which is false (README:11). | Add a reviewed override, either none as input data (the 13/47 reasoning) or fixture, quoting README:11/105. |
| R3 | index Status key, "none" | medium | build_explorer.py:35 "No model is called **and no model role is simulated**". The overrides rule is narrower: synthetic model results read as input stay none. Under the index wording, none is false for 13 ("simulated evaluation results"), 47 ("80 simulated migrations"), 52 src/step_01:7 ("failures are simulated") and 26 README:38 (agent share "is a stub for a real agent's result"). | Reword: "No model is called, and no step of the project's own workflow is filled by stand-in model output (synthetic records of model results may be input data)". |
| R4 | limitations, 14 and 19 | medium | 14 limitations[0] = "Three things the prototype does not prove." The three items (README:89) are not captured. 19 limitations[1] = "Three limits, all printed above:". The numbered items at README:437-439 (category misses, determination is a human call, unlinked repeats) are not captured. | When a captured line is a lead-in (ends with ":" or "does not prove."), take the rest of the paragraph or the following list. |
| R5 | limitations, 03 | medium | [1] "CPI vs fixed-pct on a long lease changes NOI (size not measured in this repo). \|" is a README:192 table cell with a trailing pipe. [2] "The bottleneck is scale…2.86 hours" and [3] "Result: [modeled] Avg ~3.7 hours / lease…" are Step-1 status-quo results, not limits of LeaseGuard. The 03 page shows all of these under Limitations. | Drop table rows. Do not take "Result:" lines or problem-statement sentences as limits. |
| R6 | limitations, 02 and 04-09 | medium | The "Hypothetical/Modeled cost. ~$220k-$420k for a 90-day pilot/engagement" line is a limitation in 7 projects (06 and 08 identical). Problem-setup sentences are also captured as limits: 04[1] "~14% of the deploys … regression", 04[3] "A modeled Tier-1 US retail bank… 14 customer-facing GenAI features in production", 08[1] the MRM attestation and modeled 94%/38% rates. For 07 and 09 the cost line is the first item shown. | Exclude cost and setup lines. Keep the "not built / not measured" clauses. |
| R7 | limitations, 27 | medium | [1] "That is [hypothetical] designed, not built." has no antecedent. [2] "Design response (… not built …): send RX02 name" is cut off mid-sentence (README:512 wraps). [0]/[3] and [2]/[4] are near-duplicates. | Join wrapped list continuation lines and take the whole bullet. Dedupe by overlap. |
| R8 | product / what is built, 07 (F1 residual) | medium | The product says "reconciles against vendor billing APIs". README:98 says "The step scripts read the CSVs in `data/` and make no network calls". Neither the limitations nor a summary_note says so. | Add a summary_note for 07 quoting README:98. |
| R9 | limitations, 01 | low | [0] "*n/m: not measured by a step script.*" is a table legend. [3] "What's next — DPO … distillation to DeBERTa …" is a roadmap item, not a limit. | Drop legend lines and "What's next" lines. |
| R10 | limitations, 18 and 20 | low | Dangling lead-ins: 18[5] "Five points, stated plainly:" and 20[3] "Two things CorpusGate does not catch, both printed by the script:". The items themselves are captured. | Drop lead-in lines that end with ":". |
| R11 | 05 text | low | Limitation [0] starts mid-thought ("It reads…") and ends with an unmatched ")". The result "MTTR: 4 hours → &lt;10 minutes" is double-escaped on the page (renders as "&lt;"; README:78 holds an HTML entity). Step 4 summary has "named- outcome" (a hyphenated line break kept). | Unescape README entities. Join "-\n" without a space. Trim to balanced parentheses. |
| R12 | tags | low | 03 "fraud and disputes" (from "CAM reconciliation dispute"), 49 "credit" (from "provisional credit"), 35/44/55 "agents" (from "Agent Skill", a packaging format), 74 "model risk" (from "a number drifts"), 71 "audit trail" (from "evidence is tags that people typed"). | Exclude "Agent Skill", "provisional credit", "reconciliation dispute" and plain "drifts"; or add tag overrides. |
| R13 | results, 03 | low | "Measured … After LeaseGuard triage: 71/72 (98.6%) (counts every routed field as resolved correctly by the paralegal)". This is an assumption-dependent figure under a Measured chip. It is the README's own tag; the text discloses the assumption. | Tell the author. Splitting off the after-triage figure as Modeled would be more accurate. |

Severity counts (new): high 0, medium 8, low 5.

## 3. Fresh sample (seed 1231): 05, 29, 33, 49, 51, 54, 66, 74
For each I checked: limitations against "What it still gets wrong" (count and text, one for one), results text verbatim against the README (link markup removed), step summaries against the first docstring paragraph (AST), artifact paths exist, `def test_` count, unit tests (ran: 29:26, 33:46, 49:41, 51:63, 54:73, 66:54, 74:51, all OK, matching the manifest), `--demo` exits 0 (7 tools), inference and evidence, builds_on sentence, tags, form/category/summary and the rendered page.
- 05: R6, R11. The `<50ms` latency is timed by step_04 (perf_counter), so it is correctly Measured.
- 49: R12 ("credit").
- 29, 33, 51, 54, 66, 74: no findings.
- intended_user is null for all 8; no README has a "_Built for" line, so null is correct.

## 4. Index, 03 and 47 read as a skeptical hiring manager
- Counts on the index match projects.json exactly (see Reproducibility).
- Restraint is accurate: "does not mean tested on real data or with a real model", "No project in this collection runs a language model", the production/hosting footer, and the external links marked "link not checked".
- 03 page: the "What is built" note and fixture banner offset the design-heavy product text. Residual: the Limitations section is mostly not limitations (R5), and the 98.6% is shown as Measured (R13).
- 47 page: no overstatement. The none label carries a reason; there is no model wording without a qualifier; the limitations are complete and match the README.
- No security-guarantee or production-use claims found (grep for guarantee, tamper-proof, production-ready, "in production" across all pages). Every "in production" hit is a category name, a modeled scenario, or a design-target sentence.
- Status key "none" definition: R3.

## Not checked
- I did not run the full `check_repo.py` across 77. Unit tests and demos ran only for the 7 sample projects with tools/tests (05 has no tests and no tool; its step scripts were not re-run).
- I did not check README numbers against script output beyond check_repo's claim. I did not check external links, demo.html behaviour, visual rendering, accessibility or mobile layout.
- Outside the sample: results were checked only for empty text; limitations and tags by scripted patterns; inference by a stub/mock/simulated/stand-in/canned keyword scan near model words. Projects not flagged by a scan were not read field by field.
- I did not review CI workflow files or the logic of validate_catalog.py beyond the inference gate.

## Possible memory items
None. Memory was not consulted, and nothing about the user was learned.
