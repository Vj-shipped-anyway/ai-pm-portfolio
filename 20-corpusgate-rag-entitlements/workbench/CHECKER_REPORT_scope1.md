# Checker round S1: WI-SCOPE-1 design 1 (commit 3652513)

Separate AI session (same model family as the maker; not independent human review). It read the code, metadata and contract, not set 3, wrote 100 probes of its own and ran them offline. Full report text, probes and results: `runs/checker_scope1/`.

**Verdict: not acceptable for the frozen evaluation.** Out-of-scope probes missed 58 / 63 (92 %); in-scope probes refused 11 / 37 (30 %). The vocabulary matched the regression wording it was written from (140 of 641 terms appear verbatim in regression questions).

| Finding | Severity | Disposition |
|---|---|---|
| H1 vocabulary does not generalize (42 / 47 one-element-away misses) | high | Design replaced: closed-world word accounting (design 2), unforeseen words fail closed |
| H2 no action / subject / event dimension (16 / 16 misses) | high | Design 2: action and subject words must be accounted for by the passage; residual: wording made only of the passage's own words (C041, role reversal) still applies and is left to the answer checks |
| H3 co-occurring values modelled as exclusive | high | `transaction_context` split into device recognition and payment channel; model origin split from tier; location words removed from fee type |
| M1 strict mixed-mention rule refuses negation and contrast | medium | Veto is now non-strict (fires only when the passage's own value is not named); negated words skipped in accounting |
| M2 missing metadata fails open; no binding to text | medium | Metadata bound by SHA-256; missing or stale metadata fails closed; coverage test added |
| M3 inapplicable passages reach the prompt | medium | Removed from the prompt; test added |
| M4 D-35 not in DECISIONS.md | low | Added |

The S1 probes have been seen by the maker and are regression material from here on.
