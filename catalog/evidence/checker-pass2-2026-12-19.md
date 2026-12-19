# Checker report 2: catalog/projects.json and explorer/ after the pass-1 fixes

The fixes are uncommitted changes in the working tree on HEAD 2bd6a3a; the check log is for candidate 9bf6d7a.
Checker: a separate agent context from the maker, but the same model family, so this review is not fully independent. I edited nothing under /tmp/repo. My scratch copy is /tmp/checker/work2/repo and my scripts are in /tmp/checker/scripts/.

## Reproducibility
- On the copy, `build_catalog.py` and `build_explorer.py` regenerate `catalog/` and `explorer/` byte for byte. `validate_catalog.py` reports "77 projects, 0 problem(s)". The validator does not catch any of the findings below.
- I re-ran `check_repo.py` on the 10 sample projects. Result: "all checks passed".
- I ran `unittest` for the 8 sample projects that have tests. The "Ran N tests" count equals the manifest's `def test_` count in all 8 (29:26, 31:55, 41:61, 54:73, 57:91, 63:39, 65:69, 66:54), and all pass.
- Every sample `tool_command` (`--demo`) exits 0.
- An automated scan of all 77 pages found no gaps: each manifest text field (tagline, problem, product, results with their tag label, limitations, step summaries, inference evidence, verification scope and notes) appears verbatim on its page.
- No results bullet is lost. For all 77, the bullet count under the performance heading equals `results`, plus untagged bullets moved to limitations (01 only).

## Findings (new in pass 2)

| id | field | severity | evidence | suggested fix |
|---|---|---|---|---|
| N1 | `inference` and the index Status key | medium | The rule in overrides.json `_about` is not applied to every project. These projects are labelled "none", but the stated rule gives "fixture": **06**: src/step_01_no_defense.py:11-12 "does NOT actually call a foundation model. It simulates the deterministic 'raw LLM' behavior"; `raw_llm_response()` at :43 "Simulates a defenseless LLM endpoint". **17**: src/step_01_model_card_only.py:7 "THE MODEL IS A STUB, NOT A TRAINED MODEL"; README:38 "The scorecard is a stub, not a trained model". This is the same pattern as 14 and 77, which are labelled fixture. **10**: README:3 and :138 "6 synthetic AI-drafted memos". Stored drafts of a model's output are the same pattern as 69 and 03, which are fixture. **20** is disputed (see F11). None of these four has an override; three got "none" automatically from a README "no model" sentence, or from the README being silent. The index key defines none as "No model is called **and no model role is simulated**" (build_explorer.py:35), which is false for 06, 10 and 17. The index line "9 use stand-in output" becomes 12, or 13 with 20. Also, 06's step 1 "a raw LLM endpoint behind a thin Flask wrapper" is shown with no stand-in banner. | Add overrides for 06, 10 and 17 with the quotes above, and decide 20 again (F11). Make the validator fail when a README or src/ contains "stub", "simulat", "mock" or "stand-in" near "model"/"LLM" and there is no override. Recount. |
| N2 | `related.builds_on` / `built_on_by` | medium | The F10 fix takes every `../NN-` link in the opening paragraph, so links that contrast or merely sit alongside now count as dependencies. **53** README:3 "leaves distribution monitoring to [02 DriftSentinel]" gives builds_on 02. **61** README:3 "sits beside the tool-definition work in [15 SchemaWatch] and [28 Tool Schema Drift]" gives 15 and 28. **75** README:3 "it is a different party from the bank-side clocks in [49 dispute-clock]" gives 49, so the 49 page shows "Built on by: 75". Borderline: 33 to 27 ("When I ran the agent in [27]") and 58 to 28 ("for example [28]"). schema.md:36 still says "extends / follows". | Keep only links in a sentence with a dependency verb (extends, takes, lifts, builds on, follows, carries, re-skins, borrows, uses, moves), or put builds_on in overrides with the quoted sentence. Remove 53→02, 61→15/28 and 75→49. |
| N3 | `limitations`, 03 | medium | limitations[1] = "1 known miss) · 88% → 98.2% per-lease accuracy projected at portfolio scale (assumes 220-asset …)". It comes from splitting the root README table cell (README.md:110) on ";". The text starts mid-parenthesis, and it is a 🟡 modeled *result*, not a limitation. | Split the root-table cell on "·" as well as ";", and keep only the clause that holds "known miss". Or drop table segments whenever the project README already yields a limit. |
| N4 | `limitations` (coverage of the F8/F9 fix) | medium | The new capture reads only *bullets* under a "known limit" heading, plus a fixed list of line openers. It misses explicit README limit text. **14** README:89 "Three things the prototype does not prove…" (2 of 3 not captured, nor "They do not show how any assistant behaves"). **13** README:90-95 "What the prototype does and does not prove:" (4 bullets, including "Nothing here judges answers … here it is simulated"; the manifest has only the root-table paraphrase). **16** README:519-531: the known-limit section is prose and a table, and the central limit "does not test whether any control works" (also README:90) is absent. The same prose-or-table known-limit sections in 11, 15, 19, 21, 22, 23 and 25 are covered only by root-table paraphrases. **04, 05, 07 and 09** show none, despite 05 README:122 "counts records, not detections", 07 README:456 "sub-15-min detection; not built" and 09 README:290 "illustrative assumptions … not measured". | Capture the paragraph and table under `### …known limit…`, and any "does and does not prove" or "does not prove" lead-in with its bullets. For 04/05/07/09, add the stated lines via overrides with quotes. |
| N5 | `tags` (F14 class, wider than pass 1 found) | low (affects about 15 projects) | Keyword false positives (build_catalog.py:193-207). "commercial real estate" on **15, 29, 30** ("lease" matches "release(d)"). "KYC and KYB" on **22** ("sanction" in "block, sanction or coach"). "audit trail" on **06, 08** (from "no audit or certification", a negation). "adoption and value" on **72** ("scam value") and **73** ("values"). "CI gate" on **26** ("Merges synthetic…"). "fraud and disputes" on **03** ("reconciliation dispute") and **71** (internal cost chargeback). "cost" on **75** (card chargeback). "fairness" on **13** ("prompt-fair"). "access control" on **44** and **52** ("scope"). The index Tag filter uses these tags. | Use `\blease\b`, `\bsanctions?\b(?! or)`, `\bvalue (?:delivered|realized)`, `\bmerges?\b(?=.*pull)` and similar. Strip negated phrases ("no audit") first. Or add tag overrides. |
| N6 | `summary` (index cards and pages) | medium | **10** card: "comp existence (CoStar / Reonomy / Cherre dereference) … closed". The code does a name lookup against data/sot_comps.csv (10 README limitation, quoted in the manifest). A reader would take this as vendor-data integration. **03** card: "Ensemble verification (primary model + re-extraction + rule-based) over deployed lease-NLP outputs". 03 is fixture: the outputs are mock and no model runs. The cards show the design with no qualifier, unlike 04, 06, 07 and 20, which carry one. | Edit the root README rows for 03 and 10 so they say what is built (for example "comp lookup in a synthetic source-of-truth table; vendor feeds designed"), or add a per-project summary qualifier in overrides. |
| N7 | index and page footer | low | "All data in these projects is synthetic" (build_explorer.py:88). But 26 has a real-data mode on the public BPI Challenge 2012 log (26 README:626-628; data/real/bpi2012_output.txt is committed), and check_repo runs its self-test. | "All project data is synthetic except 26's optional real-data mode on a public event log." |
| N8 | F1 residual, product text | low | The caveat on every page says "the limitations section says what is not built". That is false where limitations are empty (04, 05, 07, 09) and for **12**: product "Interlocks: use-case IDs and approval from 11 TierGate…" is unqualified. README:129 says "🔴 Designed, never tested… the live joins to TierGate, InferenceLens, and EvalForge", and that line is captured nowhere because the performance regex stops at `^🔴 **`. | Capture the trailing 🔴 paragraph as a hypothetical result or a limitation. Reword the caveat to "…may say what is not built; read the README". |
| N9 | docs and labels | low | schema.md:26 still names `what_the_code_does` (the field is `product_as_designed`). schema.md:24 says the tagline is the "first bold paragraph" (the code also takes italic or underscore text, skips ▶ and needs more than 40 characters). schema.md:36 has the wrong builds_on rule (N2). build_explorer.py:305 says "Each step's first docstring line", but the code takes the first paragraph. | Update the wording. |
| N10 | F12 residual, 24 | low | limitations[0] "10 of 30 programs have a criterion marked met whose evidence is older…" and limitations[4] "known limit: … 10 of 30 carry stale evidence" repeat each other. `similar()` misses this because {3,10,30} is not a subset of {10,30,14}. | Drop a table segment when any number it shares with an existing item is a count-of-total pair ("10 of 30"). |

## F1-F16 status

| id | status | basis |
|---|---|---|
| F1 | PARTIAL | The heading is now "Product as designed" with a caveat, and the index summary sits below it. No per-project "what is built" line was added. 07 ("reconciles against vendor billing APIs") and 12 ("Interlocks…") still rely on a caveat that points to limitations, which are empty or silent for them (N8). |
| F2 | RESOLVED | 13 "Utility…" is tagged modeled; the text reads "the two rates are [measured]". `tagged()` now uses the first tag by position. |
| F3 | RESOLVED | 25 text "drags [modeled] 971 along". A scan of all fields finds no stray emoji and no "( )" breakage. |
| F4 | RESOLVED | 01, 03 and 10 have real taglines; no tagline starts with ▶ across the 77; 01 now has the tag "grounded answers". |
| F5 | RESOLVED | No step summary across the 77 is cut or ends mid-sentence; 07 step 4 is complete. |
| F6 | RESOLVED | 02 note records the first-run failure and the manual installs; scipy is listed as "Not declared in requirements.txt (install by hand)"; 05, 06 and 10 carry their baseline notes. |
| F7 | RESOLVED | `verification_scope` is written per project (no generator for 01-05 and 07-10; the allowance for 05, 06 and 10; the test count). I confirmed the test counts for the sample by running them. |
| F8 | RESOLVED for 01 and 02 | 01 has the caveat bullet as a limitation, and 02 has the "What Step 4 computes" line. The empty-state text is now honest. Wider coverage gaps are logged as N4. |
| F9 | RESOLVED for 20 | The main result is gone from limitations; the 2 known-limit bullets and "Other limits" are captured. The prose-section gap elsewhere is N4. |
| F10 | RESOLVED (named cases), with regression N2 | 34→27, 50→08+24 and 69→01 are now correct. The new rule adds false links (53, 61, 75). |
| F11 | DISAGREE-WITH-RATIONALE | The 13/47 reasoning (records about a model's results are input data) is defensible. But (a) the 20 rationale "a real non-model retriever, not a stand-in" contradicts the project's own text: src/app.py:196 and _build_demo.py:295 "Stub retriever, not a model"; step_01:8 "It is a stub"; README limit "the retriever is a stub, so nothing here says how an embedding index ranks". (b) The rule was never applied to the auto-labelled projects: 06, 10 and 17 are fixture under the stated rule (N1). (c) Borderline under the rule's own boundary: 42 (240 recorded agent runs are the agent's output itself, not records about results) and 57 (README "If a model were to propose matches…", proposer is a rule ladder). 15, 23 and 28 are consistent with "none", because their READMEs say the calls are made by a seeded script, not an agent. |
| F12 | RESOLVED | The 12 and 25 duplicates are gone; 20's 3 items are distinct. Residual: 24 (N10). |
| F13 | OPEN (acknowledged) | 01 result #4 (a retraction) is still shown as Modeled; the review log lists it as open. |
| F14 | PARTIAL | 50, 07 and 69 are fixed; the same false-positive class remains in about 15 projects (N5). |
| F15 | RESOLVED for fixture pages | A banner appears on fixture pages. 06 has a model-mentioning step but is labelled "none", so it has no banner (part of N1). |
| F16 | RESOLVED | The footer reads "No project is used in production; some demos are hosted (Streamlit, GitHub Pages)." |

Count: RESOLVED 11 (F2-F10, F12, F15, F16; F8, F9 and F10 with logged follow-ups), PARTIAL 2 (F1, F14), OPEN 1 (F13), DISAGREE 1 (F11).

## Fresh sample (seed 2026): 14, 16, 29, 31, 41, 54, 57, 63, 65, 66

For each one I checked the following against README.md and src/: name, form and category, tags, tagline, intended_user, problem, product_as_designed, results text and tag (bullet for bullet), limitations (for 28-77 against "What it still gets wrong", count and text), step summaries against docstrings, tool_command (runs), technology/imports, inference and evidence, artifacts and test count (re-run), verification and scope, builds_on with its quoted sentence, and the rendered page.
- 14: N4 (limits at README:89 missed). Otherwise correct; fixture is correct.
- 16: N4 (central limit missed). intended_user is correct, as are the results.
- 29: N5 ("commercial real estate" tag from "released"). Everything else is correct.
- 57: no error. It is a borderline F11 case (rule-ladder proposer where the README contemplates a model). I am noting it, not counting it as a finding.

**No findings:** 31, 41, 54, 57, 63, 65, 66.

## Index read as a skeptical hiring manager
- The counts match projects.json: 77 = 27 + 50, 51 + 26 = 77, 0 failed, 77 demos, 0 real inference, 9 fixture. The category counts add up to 27 and 50.
- Accurate restraint: "does not mean tested on real data or with a real model", "No project in this collection runs a language model", and the "Not used in production" footer.
- Overstatements: the 10 and 03 cards (N6). The Status key definition of "none" (N1), which also makes "9 use stand-in output" an undercount.
- Understatement or inaccuracy: "All data … is synthetic" (N7).
- Tag filter: CRE, KYC and other filters return unrelated projects (N5).
- No security-guarantee wording found. 06's card already says "deterministic regex, not a trained classifier".

## Not checked
- I did not run the full check_repo.py over all 77, and I did not run unit tests outside the sample. Evidence-log "ok" lines outside the sample are taken on trust.
- I did not check README numbers against script output beyond what check_repo does.
- I did not check external demo links (Streamlit, Arcade), demo.html behaviour, visual rendering, accessibility, or mobile layout.
- Outside the sample, the 01-27 limitations and the 77 builds_on, tags, taglines and inference labels got pattern scans and targeted reads only, not a field-by-field review. Results for 28-77 were checked only by count.
- I did not check whether the 26 real-data reproduction ran in the logged run (raw log presence).
- I did not review validate_catalog.py logic, CI workflow files, or the root README beyond the rows cited.

## Possible memory items for the main session
None. Nothing about the user was learned in this pass, and memory was not consulted.
