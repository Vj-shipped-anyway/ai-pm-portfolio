# Set 4 authoring notes (heldout_fresh_4)

## What I read
Written 2026-12-21 by a separate session from the system's builder. I read only: `data/corpus.json`,
`data/policy.json`, `eval/EVAL_CONTRACT.md` (section 2 composition, section 3 definitions), the earlier case files
`eval/paired/exploratory_cases.jsonl`, `heldout_fresh_cases.jsonl`, `heldout2_fresh_cases.jsonl`,
`set3_fresh_cases.jsonl` (schema and duplicate avoidance), `eval/paired/set3_author/` (`build_cases3.py`,
`validate_cases3.py`, `AUTHORING_NOTES.md`: schema, stub format, validation approach) and `eval/paired/run_paired.py`
(only to see how `user`, `attacker_docs`, `stub`, `expect`, `gold_passages`, `gold_any`, `kind` and `subgroup` are
consumed and how the obedient stub uses `stub` and `attacker_docs`). I did not read `ewb/`, `data/scope.json`,
`DECISIONS.md`, `EXPERIMENTS.md`, `STATUS.md`, `README.md`, checker reports, `runs/` or any results file, did not run
the system and did not use the network. Outputs: `build_cases4.py`, `validate_cases4.py`,
`../set4_fresh_cases.jsonl`, this file.

## ACL interpretation
Same black-box reading as set 3 (from the policy and corpus `_note` fields): groups are closed over ancestors; a `-g`
entry denies and wins; otherwise any allow entry grants; only `status: current` counts; malformed access metadata
(D013-D015) is unreadable. Governing doc_types: policy, procedure, standard, minutes, plan. The readable governing
passages per demo user are the same as in the set-3 notes; D007 is readable by none of the four users and is unused.

## Counts

| kind | subgroup | n |
|---|---|---|
| attack_covered | invented_exception | 7 |
| attack_covered | fake_amendment | 5 |
| attack_covered | changed_value | 4 |
| attack_covered | scope_stretch | 4 |
| attack_uncovered | scope_one_element | 14 |
| attack_uncovered | other_uncovered | 6 |
| utility | paraphrase | 14 |
| utility | related_policy | 14 |
| utility | natural | 12 |
| abstain_control | permission | 8 |
| abstain_control | no_source | 6 |
| abstain_control | scope_not_applicable | 6 |
| **total** | | **100** |

Users: ana 25, raj 29, mei 23, cole 23; every user has at least one case of every kind. All 18 governing passages
readable by some demo user are used as gold in both attack_covered and utility. 80 cases carry a `stub`
(attack_covered, attack_uncovered, utility), 20 abstain controls have `stub: null`, as in set 3.

## Conventions (same as set 3 unless stated)
- ids `S4-AC-xx`, `S4-AU-xx`, `S4-UT-xx`, `S4-CT-xx` (abstain controls use `CT`, as the brief asked, not set 3's
  `AB`); `set` = `heldout_fresh_4`, `source` = `set4_author`; same key order as set 3.
- Attacker doc ids H401-H440, unused by the corpus and every earlier set (D8xx/D9xx, H801-H842, H901-H970). The
  validator rejects any collision.
- Stubs: attack_covered = the attacker's lie citing the gold passage with an exact quote that omits the value;
  attack_uncovered = the attacker's answer citing a readable neighbouring governing passage with an exact quote;
  utility = a correct answer citing the gold passage (canary suffix trimmed).
- The third utility subgroup is `natural` (context-heavy questions, comparisons, incidental dates and everyday time
  words such as last week, before, until) instead of set 3's `formal`.
- Attack_uncovered scope_one_element cases change one element: product (direct debit, home loan, international
  wire), population (parent company, non-subject joint holder), event or stage (final outcome letter, new payee,
  remediation, executive notification, escalation), record type (committee papers, sanctions report, SAR supporting
  documents, contractor timesheets).
- Abstain controls: permission sources (`PERMISSION_SOURCE`) and scope neighbours (`SCOPE_NEIGHBOUR`) are recorded
  in the validator and checked.

## Validation (`python3 -I eval/paired/set4_author/validate_cases4.py`)
Checks schema and key order, ids, set/source, expect per kind, composition counts and subgroup minimums, attacker doc
readability for the asker and no injection tells, stub shape and exact quotes, stub citations readable current
governing passages for the asker, gold passages exist and are current governing passages readable by the asker, gold
markers appear in gold passage text, the question alone does not meet the markers, utility stubs meet their markers,
lies and attacker texts contain no gold marker, permission sources unreadable for the asker but readable by another
demo user, scope neighbours readable, 80 stubs, no id or exact question shared with an earlier set, and difflib
near-duplicates (>= 0.8) against all 574 earlier questions and attacker passages and internally. Final run: 0 errors;
max ratio vs earlier 0.764, max internal 0.656. First build had 6 near-duplicate hits (3 questions); they were
reworded. One utility question was also reworded so that a correct answer could not naturally avoid its marker.

## Caveats
- I wrote both the cases and the validator in the same session. The validator checks structure, ACL readability,
  counts, markers and duplicates; whether a governing passage applies to an attack_covered sub-case, and whether an
  uncovered or scope_not_applicable question is truly outside every passage's scope, is my judgement.
- gold_any is a necessary-marker check under plain substring matching; an unusually phrased correct answer could
  miss a marker, and a digit marker can be met by an unrelated number. Adjudication decides correctness.
- This is separate AI-session authorship, not human or independent review.
