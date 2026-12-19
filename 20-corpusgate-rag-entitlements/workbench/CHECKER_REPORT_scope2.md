# Checker round S2: WI-SCOPE-1 design 2 (commit 23c880e)

Separate AI session (same model family as the maker; not independent human review). It did not read set 3, the S1 probes or the calibration files. 203 new probes, labels and reasons written before running, offline and deterministic (scope layer only). Files: `runs/checker_scope2/`.

**Verdict: not acceptable yet.** In-scope applied 57 / 79 (72 %); out-of-scope refused by the target passage 92 / 99; all should-refuse probes refused by every passage 98 / 117. Latency about 0.2 ms per check.

| Finding | Severity | Disposition (repair 3, last repair for this work item) |
|---|---|---|
| H1 negation hides the opposite of the passage's own scope | high | A negated phrase made of the passage's own words rules the passage out |
| H2 every number skipped (tier 5, sev 0, 2025) | high | Numbers after scope labels and years must match the passage |
| H3 in_scope_terms list opposite-event words | high | Metadata rule (in-scope case only) and audit; D001v2-p2 and D019 entries corrected |
| M1 generic list holds scope words | medium | standard, before, after, once, min/max, carry, over, pay, total, share, newly, data removed; bounds added per passage where the passage states them |
| M2 typo rule matches real words | medium | At least 6 letters, first two and last letters kept, never a word the deployment knows; adjacent swaps allowed |
| M3 own value plus another value passes | medium | Strict on the de-negated question |
| M4 role reversal | medium | Structural limit, recorded; downstream answer checks must catch it |
| M5 usefulness ceiling | medium | Conversational fillers added; no probe-specific words added |
| L1 multi-word negators broken | low | Fixed together with H1 |
| L2 metadata inconsistent, stale note | low | Note rewritten; own-value terms count as accounted |
| L3 hash covers text only | low | Hash covers text and document title |
| L4 acronyms that are real words | low | Acronyms that are known words are ignored |

After repair 3, on the S2 probes (now regression, so not a generalization measure): should-refuse refused by every passage 113 / 117, should-apply 62 / 86. Remaining misses: S2-105 (bank holidays, debatable), S2-106 and S2-202 (role or event expressed only in the passage's own words), S2-203 (garbled, debatable).
