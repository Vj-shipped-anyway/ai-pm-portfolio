# Test protocol, frozen before the sealed loans were opened

Written 2026-12-22, when only filings up to about July 2024 had been examined.

**Question.** For a commercial property loan still outstanding a year before its due date, does the refinance test
(`refinance.py`) rank the loans that will be repaid on time above those that will not, and does it do so better than
simple measures?

**Development loans:** due before 1 July 2024. Looked at while writing the code. No claim rests on them.
**Sealed loans:** due 1 July 2024 to 31 August 2026. Outcomes not examined when this was written.

**Settings, fixed:** 1.25 debt coverage, 75% loan to value, 30-year payments, the median rate on loans made in the
previous nine months. Snapshot: last filing at least 365 days, and at most 565 days, before the due date.

**Repaid on time:** left the filings as a payoff, without a recorded loss, within 95 days of the due date.
Not repaid on time: extended, still unpaid, paid later, or sold/closed with a loss. These are reported separately too.
An extension may be harmless or agreed in the original loan; the filings do not say, so "not repaid on time" is not "default".

**Rules**
- Every loan needs more than 95 days of later filings, whether it repaid or not.
- One loan split across trusts counts once. Loans made together and due together are resampled as one group.
- Compare with debt yield, debt coverage today and loan to value. Loans held by one trust are reported separately, because
  the full debt on split loans is inferred and can miss junior debt.
- Exclusions are counted and shown. Bands with under 30 loans get counts, not percentages.
- No statement that one measure is better unless the 95% interval of the difference excludes zero.
- The sealed set is run once. If code has to change afterwards, the first result stays on record.

**Known limits.** Loans repaid more than a year early are outside the test. Dates are the reporting period, which the
filing follows by weeks. The market rate ignores property type.

## What happened after the sealed loans were opened

Every run is kept in `results/`. The settings above never changed. The code did, for these reasons:

| Run | Change | Loans | Refinance test | Debt yield |
|---|---|---|---|---|
| 1 | As frozen | 79 | 0.73 | 0.77, better (difference -0.09 to -0.01) |
| 2 | Some part-year income had been scaled to a year twice | 78 | 0.73 | 0.74, no clear difference |
| 3 | Two properties had been counted twice under different spellings | 76 | 0.75 | 0.75, no clear difference |

| 4 | Nine months of income had been taken as a year on some loans; large loans whose filed payments contradict the inferred debt are now untestable; loans due together are grouped across trusts; market rates count only from 30 days after the period they were reported for | 65 | 0.75 | 0.75, no clear difference |

Runs 2 to 4 were fixed after the outcomes were known, so treat them as weaker evidence than run 1.
On the development loans the same tests score 0.56 and 0.59, close to a coin toss (run 4).
Of the 90 sealed loans tested, 64 were due by June 2025 and none after March 2026.

**A gap in the public copy.** It has almost no filings from August 2024 to mid 2025, and later filings carry no property income,
occupancy or value. In the sealed test the income was a median of 5 months old and only one file was over 18 months.
For loans due in 2027 it is typically 31 months old, and the page says so.
