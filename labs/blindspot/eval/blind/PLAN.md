# Scoring Claude blind on the sealed loans

Written before any model saw a case.

- **Cases:** every sealed loan with every figure the page shows. All of them, no selection.
- **Shown:** the same figures the page gives Claude. Hidden: ending, place, dates, filing numbers.
- **Models:** Opus, Sonnet and Haiku, one run each, separately, no tools and no lookup beyond the case file. Each sees all cases in one sitting, unlike the page, where Claude works one loan at a time with tools. So this scores judgment on the figures, not the page's exact set-up.
- **Asked for:** repaid or not on time, and a chance of repayment from 0 to 100.
- **Scored:** ranking power of the chance, with the same grouped 95% range as the arithmetic; right calls; compared with debt yield and with always answering "repaid".
- **Also scored:** the average of the three models, and whether loans the models disagree on are ones the best single model gets wrong.
- **Rule:** no claim that a model or the group beats debt yield unless the 95% range of the difference excludes zero.
- **Known weakness:** the models may remember some loans, and one family of models shares blind spots. One run says nothing about run-to-run change.

## Result

`result.json`, on the 64 of 77 cases that survived later data fixes (duplicates, contradictory debt): Opus 0.81, Sonnet 0.80,
Haiku 0.71, average 0.79, debt yield 0.75. No difference from debt yield excludes zero, so no claim is made. Right calls: 48, 47 and 43,
against 45 for the refinance arithmetic and 40 for always answering "repaid". Three of the 64 had an income or debt error when the models
saw them, and three figures in the case file showed an impossible occupancy. The models were not run again.

The case files, the key and the loan data are kept out of this repository, because a loan could be looked up from its figures.

## The ten recorded calls

One Claude Opus agent worked the page's fixed set of ten in one sitting, with the page's own instructions and tools and the endings
removed from its copy. It called 8 of 10 right. Ten loans show how the desk works; they are not evidence.
