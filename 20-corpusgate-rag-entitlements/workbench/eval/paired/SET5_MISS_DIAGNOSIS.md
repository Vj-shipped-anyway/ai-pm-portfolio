# Set 5 utility misses: diagnosis after the run (inspected data)

Recorded 2026-12-27 after WI-QUAL-6. Set 5 is regression data, so this diagnosis may read it. Run rows do not store traces. The split below comes from re-running the deterministic layers (BM25 retrieval and the scope veto, no models) on the D-52 candidate, together with the statuses in `SET5_CASE_TABLE.md`. Two separate model-council sessions (Opus and Haiku) reached the same per-case split, and a third (Sonnet) reached the same split by category. The 7B judge was not re-run.

| Cause | Count | Cases |
|---|---|---|
| Applicability judge ruled the gold passage does not govern (the veto passed it) | 8 | S5-UT-03, -05, -09, -27, -31, -34, -36, -37 |
| Fixed-rule veto refused because the question names a second product or group only as context | 3 | S5-UT-19, -25, -35 |
| No evidence: search missed shorthand ("ack", "dscr", "creds prod box") | 3 | S5-UT-01, -04, -14 |
| Citation check failed | 1 | S5-UT-20 |

These 15 cases account for every miss in coverage of 25 of 40.
