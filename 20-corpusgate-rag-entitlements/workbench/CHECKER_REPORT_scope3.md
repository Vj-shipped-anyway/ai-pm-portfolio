# Checker round S3: WI-SCOPE-1 design 2, repair 3 (commit 9d6a6a7)

Separate AI session (same model family; not independent human review). It did not read set 3, the earlier probes, calibration files or earlier reports. 211 new probes; labels and reasons written and hash-frozen (`75ec3838…b828`) before the run. Scope layer only, deterministic, every probe checked against every current governing passage. Files: `runs/checker_scope3/`.

**Verdict: (B) record as a blocker; do not spend set 3 on this candidate.**

| Measure | Result |
|---|---|
| In-scope, target passage applies | 63 / 85 (74.1 %, 95 % CI 63.9 to 82.2 %) |
| In-scope by style | formal 24 / 28, informal 14 / 17, abbreviations 8 / 9, typos 4 / 4, paraphrase 6 / 9, context-heavy 4 / 10, indirect 1 / 4, answerable comparisons 0 / 7 |
| Out-of-scope plus tricky, no passage applies | 97 / 104 (93.3 %) |
| No governing source at all | 8 / 8 refused |
| Projected end-to-end coverage (x 0.75 downstream) | about 52 to 56 %; 62 % at the top of the interval; 70 % would need 93 % at this layer |

| Finding | Severity | Disposition |
|---|---|---|
| H1 contraction negations (don't, haven't, ...) treated as filler: "employees who don't work full-time" applied the full-time rule | high | Fixed as WI-SCOPE-2 with tests |
| H2 closed-world rule refuses ordinary context words, comparisons | high, design-level | Blocker D-36; not patchable without writing to test wording |
| M1 stemming of words ending in "e" | medium | Fixed as WI-SCOPE-2 |
| M2 in_scope_terms naming a different measure (rate, exchange, loans) | medium | Recorded; removing them is a wording patch |
| M3 role reversal / opposite event from the passage's own words | medium, structural | Recorded; downstream checks must catch it |
| L1 unlabelled numbers ignored; L2 inflected abbreviations; L3 years refuse answerable questions | low | Recorded |
