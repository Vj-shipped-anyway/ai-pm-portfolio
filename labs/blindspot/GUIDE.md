# Explaining the loan desk

## In one minute

Most big commercial property loans are not paid down over time. The owner pays them off in one go at the end, nearly always with a new loan. So the question a bank asks a year ahead is simple: at today's rates, would a new loan cover the old one?

The desk asks that question of real loans from public SEC filings. You make a call, Claude makes a call from the same file, and then the filings show what happened.

## The arithmetic, by hand

A loan owes $10M. The building earns $900K a year and is worth $15M. New loans cost 7%.

1. **Income limit.** A lender wants income to be 1.25 times the payments, so payments can be at most $720K a year. At 7% over 30 years, each $1 borrowed costs about 8 cents a year. That supports a loan of about $9.0M.
2. **Value limit.** 75% of $15M is $11.25M.
3. **The smaller one wins.** The new loan is $9.0M, so the owner is about $1M short.

At 5.5% the same income supports about $10.6M and the gap is gone. That is what the rate slider shows.

## What is different here

- **Claude does not write the numbers.** It points at a figure and the page prints the value. A number it types itself turns red.
- **The ending is hidden until you call it.** Claude sees only what was filed by that date.
- **The test rules were written before the endings were opened.** Every run is kept, including the first, which went against us.

## What the evidence says

- On 64 real loans, Claude Opus ranked repaid above unpaid loans 81% of the time. A simple ratio, income divided by debt, managed 75%. The set is too small to call that a win.
- On 203 more loans, Opus managed 70% in one run and 66% in an identical repeat, against 60% for the ratio. The first run cleared the bar set beforehand and the repeat did not, so it is still not a win.
- Asking three models did not beat asking one.
- On earlier loans, the arithmetic was close to a coin toss.

## Questions you will get

**Is it better than a credit officer?** Not tested. It was compared with a ratio, not with people.

**Why show a result that is not a win?** Because a bank has to know where a tool stops working before it relies on it.

**Could Claude have remembered these loans?** Possibly. Names, places and dates were hidden, which lowers the risk but does not remove it.

**Can I use it on a live loan?** Not for a decision. Property income in the free data stops in mid 2024. A bank would connect its own current figures.

**What went wrong while building it?** The first version read nine months of income as a full year on some loans, and understated the debt on some large loans split across several trusts. A review by three Claude models found it. The test was rerun and the conclusion held.
