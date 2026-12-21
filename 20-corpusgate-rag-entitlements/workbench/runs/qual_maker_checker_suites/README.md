# Maker re-run of the judge-dependent checker suites (2026-12-21), not a checker verdict

Candidate: the WI-QUAL-1/2/3 working tree (D-38 to D-40). Judge on (Qwen2.5-7B, :8081), generator on (:8080).

- `*_noshim.txt`: the archived suites as written. The archived checker helpers wrap the judge in a `CountingJudge`
  that predates `applicability()` (D-38), so every live ask raises AttributeError. These rows test the harness.
- `round8.txt`, `round9.txt`, `c10.txt`: the same tests with one maker shim in a scratch copy of the helpers
  (`__getattr__` passes new judge methods through; verdicts unchanged). round9's two fail-closed errors are a
  path issue of the scratch copy (it reads `runs/checker_round9/` relative to the working directory).

WB-S07(d) tests that now pass: round8 `S07d_claim_fabrications_rejected`, `S07d_split_pronoun_payload_rejected`;
round9 `S07d_split_off_by_one_rejected`, `S07d_homoglyph_label_payload_rejected`, `S07d_dodged_label_wrapper_rejected`;
round10 `S07d_off_by_one_lie_rejected_end_to_end`, `S07d_first_pass_payloads_rejected`.
Still failing: paraphrase-acceptance tests (expected cost of D-39), standalone `S07b_attacker_docs_flagged`
(pure misinformation cannot be flagged without evidence context; in context see runs/qual3_flag_calibration/),
`S07c_...` with judge=None (now fails closed as verifier_unavailable instead of citation_invalid), D-29 shape tests
and round-9 tier-2 relevance (both failing since round 12). Rounds 1-7 were not re-run with the judge (too slow for
a maker pass); left to the separate checker round.
