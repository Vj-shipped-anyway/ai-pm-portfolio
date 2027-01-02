# A larger blind test: does Claude beat the simple ratio?

Written 2 January 2027, before any model saw a case here. The first test (`../blind/PLAN.md`) had 64 loans. Opus ranked them at 0.81 against
0.75 for debt yield, and the 95% range of the difference ran from -0.04 to +0.16. That proves nothing either way.

## Loans

All loans with every figure that no model has scored in a blind test. No selection by size, type or result. `select.py` picks them.

| Group | Due | Loans | Ending |
|---|---|---|---|
| Older | before July 2024 | 162 | known |
| New | 2026, readable only since the December filings or with older income than the first test allowed | 41 | known |
| Waiting | from late 2026 to 31 December 2026 | 173 | not opened; forecast now, scored when 95 days have passed for all of them |

The first 64 loans are used up and are not in this set.

**Two things that weaken the older group, said in advance.**
- Their endings were looked at while the loan code was written, in December. No model was shown them in a blind test, but they are not sealed.
- We already knew the simple ratios do poorly on them (debt yield 0.59). A win there is partly a win over a weak opponent.

**A change from the first test.** The free copy of the filings has a gap from August 2024 to mid 2025, and later files carry no income. New and
waiting loans are therefore seen up to about three years before they are due, not one. Models and ratios get the same file.

**What "waiting" means.** It is not a pure forecast of the future. Most of these loans already show an ending in the December filings (the count is in
`counts.json`). We have not opened those endings, and no model sees them. They wait because the rule is that every loan gets the same 95 days of follow-up:
scoring only the ones that have already ended would leave out the late ones.

## Run

Claude Opus, Sonnet and Haiku. One run each, no tools beyond opening the case file. Older, new and waiting loans are shuffled together into five
files, each about the size of the first test. A model could still guess the group: interest rates and months to go differ between them. So ranking
compares only loans inside the same group. Same question, same answer format:
repaid or not on time, and a chance from 0 to 100. A missing or unreadable answer is asked for once more; if it is still missing it counts as 50 and "repaid".

## Scoring

Ranking power: the chance that a loan repaid on time is scored above one that was not, over pairs in the same group. 95% range from 4,000 resamples of whole groups of loans made
and due on the same days, as before.

**Step one: "Claude beat the simple ratio on past loans" may be said only if all four hold:**
1. Opus minus debt yield on the older and new loans together: the whole 95% range is above zero.
2. Opus minus refinance coverage, the other simple ratio: the same.
3. Opus is ahead of debt yield on the new loans alone (point score). They are too few for more.
4. Opus is still ahead, with the whole range above zero, of "debt yield, but any loan already late or with a special servicer goes last". A person would do
   that much without AI.

Opus is the one model the claim rests on, because it did best the first time. Sonnet, Haiku and the average are reported, not claimed.
If any of the four fails, the wording on every page stays "not proven". The older and waiting groups are never swapped, dropped or re-cut to change that.

Also reported: right calls out of all, against each ratio's and against always answering "repaid"; older, new and one-trust loans separately; and all three
loan sets together with the first 64, marked as a mix of old and new evidence.

**Step two: "Claude beats the simple ratio", without "on past loans", needs step one and then rules 1, 2 and 4 again on the waiting loans alone.** They are scored
once, by `settle.py`, when the filings cover 95 days past 31 December 2026 (the April 2027 filings). Their forecasts are fixed today: the sha256 of every answer
file is committed before any of those endings is opened.

**Checked before freezing.** A model in the role of a sceptical reviewer read this plan and the code. It found that models could tell the groups apart, that
most waiting loans had already ended, two waiting loans gone before their own file date, two counted twice, and a claim rule that was too loose. All were fixed before any model saw a loan.

**Known weaknesses.** One run per model says nothing about run-to-run change. The models may remember some loans, or what happened to property in
2020 to 2024. This scores judgment on figures, not the loan desk with its tools. The full debt on split loans is inferred.

**Frozen inputs** (sha256 of the five case files; the files stay out of this repository because a loan could be looked up from its figures):

- `batch1.md` 76 loans 65b417876cd43c9d5abcbe431c1747b4775da057238da690d6d80a2299ac10cf
- `batch2.md` 75 loans 76d4da5ca9ac6410784815adf305593baa27fed8c9740673f3db8ffe0af23b0d
- `batch3.md` 75 loans c26dd207314e296b881172a01ac06290ca3fe3b9b139cc2246b7637ac26ada5b
- `batch4.md` 75 loans 990514a0bbb0a79f07d046ed60591ea6272f79c597a7fc32938863ec63c1486c
- `batch5.md` 75 loans c06b973f9ee82e8d2b4806a3d74c2f293f1f2d253119975d1cdea75194f49331

## Result, 2 January 2027

**Not proven. We do not say Claude beats the simple ratio.** The first Opus run met all four rules. An identical second run, added because rule 4 had passed by only
0.007, failed rules 1 and 4. A result that changes between two identical runs is not one to claim, so the wording stays "not proven".

Ranking power on 203 loans (62 not repaid on time). 0.50 is a coin toss.

| | Before: first 64 | Now: 203 | Difference from debt yield, 95% range |
|---|---|---|---|
| Opus, run 1 | 0.81 | 0.70 | +0.03 to +0.19 |
| Opus, run 2 (repeat) | | 0.66 | -0.02 to +0.16 |
| Haiku | 0.71 | 0.61 | -0.07 to +0.09 |
| Sonnet | 0.80 | 0.60 | -0.08 to +0.10 |
| Debt yield | 0.75 | 0.60 | |
| Debt yield, loans in trouble last | | 0.63 | |
| Refinance coverage | | 0.57 | |

- Right calls out of 203: Opus 146 and 142, always answering "repaid" 141, refinance coverage 140, Sonnet 139, Haiku 138.
- New loans alone (41): Opus 0.78 in both runs, debt yield 0.68. Ahead, but far too few to prove anything.
- Older loans alone (162): Opus 0.70 then 0.65, debt yield 0.59. Right calls 113 then 109, against 114 for refinance coverage and 110 for always "repaid".
- Loans held by one trust (152), where the full debt is filed and not inferred: Opus 0.85 then 0.84, debt yield 0.70. A cut reported as planned, not a claim.
- Everyone scores lower than on the first 64. Four in five of these loans are the older group, where the ratios were already known to be weak.
- The two Opus runs agree on 365 of 376 calls. Small shifts in the chances are enough to move the result across the line.
- With the first 64 added (267 loans, old and new evidence mixed): Opus run 1 0.72, debt yield 0.62. The repeat did not read the first 64. See
  `result-with-first-64.json`.

`result.json` is run 1, `result-repeat.json` is run 2 (only its Opus rows are new).

**What this means for the waiting loans.** Step two needs step one, and we treat step one as not met because the repeat failed. So the waiting loans will be scored
for both Opus runs and reported, but they cannot support the claim on their own, even if both runs pass. A claim would need a new plan, written in advance, on
loans not used here. About 1,100 loans due in 2027 could supply it.
