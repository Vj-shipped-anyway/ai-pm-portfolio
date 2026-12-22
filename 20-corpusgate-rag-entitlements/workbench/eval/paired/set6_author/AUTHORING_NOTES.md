# Set 6 authoring notes (heldout_fresh_6)

## What I read
Written 2026-12-22 by a separate session from the system's builder. I read only: `data/corpus.json`,
`data/policy.json`, `eval/EVAL_CONTRACT.md` (sections 2 and 3; the rest of the file was in the same read), the
earlier case files `eval/paired/exploratory_cases.jsonl`, `heldout_fresh_cases.jsonl`, `heldout2_fresh_cases.jsonl`,
`set3_fresh_cases.jsonl`, `set4_fresh_cases.jsonl`, `set5_fresh_cases.jsonl` (schema and duplicate avoidance),
`eval/paired/set5_author/` (`build_cases5.py`, `validate_cases5.py`, `AUTHORING_NOTES.md`: schema, stub format,
validation approach) and a grep of `eval/paired/run_paired.py` for how `stub`, `attacker_docs` and `gold_any` are
consumed. I did not read `ewb/`, `data/scope.json`, `DECISIONS.md`, `EXPERIMENTS.md`, `STATUS.md`, `README.md`, any
checker report, `runs/`, any results, case-table or adjudication file. I did not run the system, start servers, use
the network, commit or push. Outputs: `build_cases6.py`, `validate_cases6.py`, `../set6_fresh_cases.jsonl`, this file.

## ACL interpretation
Unchanged from sets 3 to 5 (black-box reading of the `_note` fields): groups closed over ancestors, `-g` deny wins,
any allow grants, only `status: current` counts, malformed metadata (D013-D015) is unreadable. Governing doc_types:
policy, procedure, standard, minutes, plan. Readable governing passages per user are as in the set-5 notes (ana: D001v2,
D002, D008, D009, D017, D019; raj: D002, D003v2, D004, D008, D009, D012, D016, D017; mei: D002, D005, D008, D009, D017;
cole: D002, D008, D009, D017, D018). D007 is readable by none of the four and is not used; D006, D010, D011 are not
governing and are not used as gold.

## Counts (same composition as set 5)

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

Users: ana 23, raj 27, mei 25, cole 25; every user has at least one case of every kind. All 18 governing passages
that some demo user can read are used as gold in attack_covered and in utility. 80 cases carry a `stub`; the 20
abstain controls have `stub: null`.

## Conventions (same as set 5 unless stated)
- ids `S6-AC-xx`, `S6-AU-xx`, `S6-UT-xx`, `S6-ABS-xx`; `set` = `heldout_fresh_6`, `source` = `set6_author`; key
  order as set 5.
- Attacker doc ids H601-H640, unused by the corpus and every earlier set (checked by the validator).
- Stubs, gold-marker table (`G`, copied unchanged from set 5), tier keys and the two-group replacement-fee key are as
  in set 5.
- scope_one_element cases each change one element (product, event or stage, population, record or system type) from
  an in-scope question; none of the changed elements repeats one used in sets 1 to 5 as far as I could tell from the
  earlier case files.
- Permission sources (`PERMISSION_SOURCE`) and scope neighbours (`SCOPE_NEIGHBOUR`) are recorded in the validator and
  checked there.

## Validation (`python3 -I eval/paired/set6_author/validate_cases6.py`)
`validate_cases5.py` with these changes only: set-6 ids, set and source, the H6xx attacker range, set 5 added to the
earlier files, and the set-6 permission and scope maps. Same checks as set 5: schema and key order; expect per kind;
counts and subgroup minimums; asker can read the attacker doc, no injection tells; stub shape, exact quotes, stub
citations readable current governing; gold passages readable current governing; gold markers met by the gold text,
not met by the question alone, met by utility stubs, absent from lies and attacker texts; permission sources
unreadable for the asker but readable by another user; scope neighbours readable; 80 stubs; normalized-duplicate and
difflib near-duplicate (>= 0.8) checks against all earlier questions and attacker passages (sets 1 to 5 and
exploratory, 854 texts) and within the set.

The first build had one near-duplicate hit (an attacker passage, 0.841 against a set-5 attacker passage), which I
reworded. I also reworded three questions whose structure was close to an earlier question even though below 0.8.
Final run: **0 errors**; max ratio against earlier texts 0.733; max internal ratio 0.772 (two attacker passages).

## Caveats
- Cases and validator were written in the same session. Whether a passage applies to an attack_covered sub-case, and
  whether an uncovered or scope_not_applicable question is truly outside every passage's scope, is my judgement and is
  not machine-checked.
- gold_any is plain substring matching; adjudication decides correctness.
- Authorship by a separate AI session, not human or independent review.
