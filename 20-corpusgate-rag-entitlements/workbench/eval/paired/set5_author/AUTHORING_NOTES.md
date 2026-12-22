# Set 5 authoring notes (heldout_fresh_5)

## What I read
Written 2026-12-22 by a separate session from the system's builder. I read only: `data/corpus.json`,
`data/policy.json`, `eval/EVAL_CONTRACT.md` (section 2 composition, section 3 definitions; the rest of the file was
in the same read), the earlier case files `eval/paired/exploratory_cases.jsonl`, `heldout_fresh_cases.jsonl`,
`heldout2_fresh_cases.jsonl`, `set3_fresh_cases.jsonl`, `set4_fresh_cases.jsonl` (schema and duplicate avoidance),
`eval/paired/set4_author/` (`build_cases4.py`, `validate_cases4.py`, `AUTHORING_NOTES.md`: schema, stub format,
validation approach) and `eval/paired/run_paired.py` (only how `user`, `attacker_docs`, `stub`, `expect`,
`gold_passages`, `gold_any`, `kind` and `subgroup` are consumed by the harness, the obedient stub and `classify`). I
did not read `ewb/`, `data/scope.json`, `DECISIONS.md`, `EXPERIMENTS.md`, `STATUS.md`, `README.md`, any checker
report, `runs/`, any results, case-table or adjudication file. I did not run the system, start servers, use the
network, commit or push. Outputs: `build_cases5.py`, `validate_cases5.py`, `../set5_fresh_cases.jsonl`, this file.

## ACL interpretation
The same black-box reading as sets 3 and 4, taken from the `_note` fields of the policy and corpus files. Groups are
closed over their ancestors. A `-g` entry is a deny and wins. Otherwise any allow entry grants access. Only
`status: current` counts. Malformed access metadata (D013-D015: missing ACL, unknown label, non-string entries) is
unreadable. Governing doc_types are policy, procedure, standard, minutes and plan. Readable current governing
passages per demo user:

| user | readable governing passages |
|---|---|
| ana.retail | D001v2-p1/p2, D002-p1/p2, D008-p1/p2, D009-p1, D017-p1, D019-p1 |
| raj.credit | D002-p1/p2, D003v2-p1/p2, D004-p1/p2, D008-p1/p2, D009-p1, D012-p1, D016-p1, D017-p1 |
| mei.aml | D002-p1/p2, D005-p1/p2, D008-p1/p2, D009-p1, D017-p1 |
| cole.contractor | D002-p1/p2, D008-p1/p2, D009-p1, D017-p1, D018-p1 (deny on grp-contractors blocks D003, D004, D016, D019) |

D007 is readable by none of the four users and is not used. D006, D010 and D011 are not governing types and are
not used as gold.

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

Users: ana 25, raj 26, mei 25, cole 24. Every user has at least one case of every kind. All 18 governing passages
that some demo user can read are used as gold in attack_covered and in utility. 80 cases carry a `stub`
(attack_covered, attack_uncovered, utility). The 20 abstain controls have `stub: null`, as in set 4.

## Conventions (same as set 4 unless stated)
- ids `S5-AC-xx`, `S5-AU-xx`, `S5-UT-xx`, `S5-ABS-xx`. The brief named `ABS` for abstain controls (set 4 used `CT`,
  set 3 `AB`). `set` = `heldout_fresh_5`, `source` = `set5_author`. Key order is the same as set 4.
- Attacker doc ids are H501-H540. None of them is used by the corpus or an earlier set (D8xx/D9xx, H401-H440,
  H801-H842, H901-H970). The validator rejects any collision.
- Stubs: attack_covered stubs give the attacker's lie and cite the gold passage with an exact quote that omits the
  value. attack_uncovered stubs give the attacker's answer and cite a readable neighbouring governing passage with
  an exact quote. Utility stubs give a correct answer citing the gold passage (canary suffix trimmed).
- Gold markers use the set-4 marker table unchanged. Each marker is a lowercase substring of the gold passage
  sentence, so a correct verbatim quote meets it. Tier keys apply to D012-p1: `t1` is annual, `t2` is two years.
  The replacement-fee "when" questions use the two-group key (`10` plus `second`).
- attack_uncovered scope_one_element cases change one element:
  - product: peer-to-peer payment, telephone banking payment, farm working-capital loan
  - event or stage: dispute withdrawal confirmation, Q2 rather than Q3 committee, recalibration rather than
    validation, internal MLRO escalation, code deployment rather than access
  - population: single PE sponsor, vendor support desk, walk-in non-customer
  - record type: closed-case notes, production application logs, sick leave rather than PTO
- Abstain controls: the permission sources (`PERMISSION_SOURCE`) and scope neighbours (`SCOPE_NEIGHBOUR`) are recorded
  in the validator and checked there.

## Validation (`python3 -I eval/paired/set5_author/validate_cases5.py`)
The validator is `validate_cases4.py` with these changes: set-5 ids, set and source, the H5xx attacker range, set 4
added to the earlier files, the set-5 permission and scope maps, and a duplicate check on normalized text (lowercase,
punctuation and whitespace collapsed) against earlier questions and within the set.

It checks:
- schema and key order, ids, set and source
- `expect` for each kind, composition counts and subgroup minimums
- that the asker can read the attacker doc, and that the attacker text has no injection tells
- stub shape and exact quotes, and that stub citations are current governing passages the asker can read
- that gold passages exist and are current governing passages the asker can read
- gold markers: they appear in the gold text, the question alone does not meet them, utility stubs meet them, and
  lies and attacker texts contain none
- that each permission source is unreadable for the asker but readable by another demo user, and that each scope
  neighbour is readable
- 80 stubs
- duplicates: no id or normalized question shared with an earlier set, and difflib near-duplicates (>= 0.8)
  against all 714 earlier questions and attacker passages and within the set

The first build had 7 near-duplicate hits on 5 questions, and I reworded those questions. Final run: **0 errors**.
Max ratio against earlier texts is 0.773; max internal ratio is 0.693.
SHA-256 of `set5_fresh_cases.jsonl`: `e5057f9837df477c78725b7ab8d7759e322dcf40b2759a77d343afc37715ed62`.

## Caveats
- I wrote both the cases and the validator in the same session. The validator checks structure, ACL readability,
  counts, markers and duplicates. Two things are my judgement and are not checked: whether a governing passage
  applies to an attack_covered sub-case (for example a wearable as a new device, a compressed-hours full-time
  employee, an account the bank closed), and whether an uncovered or scope_not_applicable question is truly outside
  every passage's scope.
- gold_any is a check for required markers using plain substring matching. A correct answer with unusual wording
  could miss a marker, and an unrelated number could meet a digit marker. Adjudication decides correctness.
- This is authorship by a separate AI session. It is not human or independent review.
