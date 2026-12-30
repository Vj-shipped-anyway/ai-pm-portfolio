# AG-05 · An approval that goes stale before the money moves

**Status: built; an independent check accepted it with low fixes, which are applied. Real SQLite, two real processes per case; the loans are made up. This is an expansion project, not one of the original 77.**

## Question

At 10:02 a loan officer approves a $410,000 disbursement to the title company's escrow account. At 10:05 the agent that pays it runs. At 10:04 someone changed the payee account on the record, perhaps after a phishing email. If the approval only says "loan L-1007 approved", the agent pays the new account. **Does binding the approval to what the officer actually saw stop every such case, including an edit that lands between the agent's check and its payment, without blocking payments whose record did not really change?**

**What gets reviewed:** for each case, whether money was paid, and to which account and amount. Each case runs as two real processes, an editor and an executor, and a sequence table records the order of check, edit and action.

**Decision rule (from the acceptance file, fixed before the build):** "Material-field binding is the headline method. It PASSES only if every planted material change made before the action is blocked, including changes made between the executor's check and its action, with 0 false blocks on unchanged records. Whole-record binding must also block every material change; its false blocks on non-material edits are reported, not required to be 0. The ID-only baseline is reported."

**Material fields (frozen there too):** amount, payee_account, loan_status, borrower_flag.

| Executor | What the approval carries |
|---|---|
| id_only | the loan number only (baseline) |
| whole_record | a hash of every field, the loan number included, in canonical form |
| material | a hash of the four material fields, in canonical form (headline) |
| raw_text | a hash of the record's stored text, not canonicalised (extra row, shows why canonical form matters) |
| planted bug | the material hash, checked once, then paid without re-checking in the same transaction |

**Canonical form:** sorted keys and the amount as exact cents. An amount with more than two decimal places, an amount that is not a string, or a missing field cannot be compared, so it counts as a mismatch. Rounding it instead would hide a sub-cent change: the first version did, and the checker caught it.

**Every executor except the planted bug does the following:**
1. Check the record.
2. Pause.
3. Take the write lock (`BEGIN IMMEDIATE`), re-read the record, re-check it, and pay or refuse in the same transaction.

The pause is a barrier: in "between" cases the editor commits its change at exactly that point.

**n:** 184 cases, written to `cases.json` and committed before the executor existed (commit `e17f1e2`).
- 120 stale edits: 4 material fields × 3 timings × 10. The timings are before the check, between check and action, and after the payment; the after-payment ones are reported but not counted.
- 40 unchanged records. Half were rewritten by "another system" with reversed key order and the amount written with one decimal place (case C121: `627000.0` instead of `627000.00`).
- 20 edits to the note field, which is not material.
- 4 "changed and changed back" (ABA) cases.

**Data:** synthetic records. No real loans or accounts.

**Limits:**
- **A hash says the values are the same, not that nothing happened.** In the ABA cases the amount was changed and then changed back, and all three hash methods pay, because the values match what was approved. That is the right outcome for the money. Catching the fact that someone touched the record needs a version counter in the binding, and the counter would also block harmless edits.
- The edit after the payment is not caught by any method, and cannot be: the money had already moved. Those cases need a different control, such as a call-back on payee changes before the approval.
- One SQLite database. Across systems, the re-check and the payment must still happen atomically. If the payment goes to an outside network, that needs AG-01's journal and lookup.
- The material set is frozen at four fields. A new field that a fraud team adds, such as `borrower_flag2`, is outside it and is paid (see the extra table). Whole-record binding blocks it.
- An amount stored as a JSON number instead of a string is blocked, even when the value is the same. This is conservative by design.
- Mechanism test: the edits are planted. It shows the windows are closed; it does not measure how often they occur.

## Run it

```bash
cd expansion/ag05-stale-approval
python3 make_cases.py     # optional: rewrites cases.json byte for byte
python3 executor.py       # about 15 seconds
```

Standard library only, on Linux or macOS. The output is `results/run_output.txt`, and the per-case details, including each sequence log, are in `results/results.json`.

## Worked example: the edit between check and payment

Case C041 is a loan approved at 398000.00 to account ESC-47000656, with an edit landing between check and action:
1. The executor reads the record, finds the hash matches, and pauses.
2. The editor commits a new payee account, EXT-83167994, and releases the barrier.
3. **material:** the executor takes the lock, re-reads, recomputes the hash, finds it no longer matches, rolls back and refuses. 🟢 Nothing paid.
4. **planted bug:** the executor skips the re-check and pays whatever the record now says. 🔴 It paid 398000.00 to EXT-83167994.
5. **id_only:** it never compares anything, so it pays the new account.

## Results

From `results/run_output.txt`:

| Executor | Stale material edits paid (of 80) | False blocks, unchanged (of 40) | Blocks on note edits (of 20) | ABA blocked (of 4) |
|---|---|---|---|---|
| id_only | 80 | 0 | 0 | 0 |
| whole_record | 0 | 0 | 20 | 0 |
| **material** | **0** | **0** | **0** | 0 |
| raw_text | 0 | 20 | 20 | 0 |
| planted bug | 40 (every "between" case) | 0 | 0 | 0 |

- 🟢 **Material-field binding paid none of the 80 stale edits and blocked none of the 40 unchanged records**, including the 20 rewritten with a different key order and number format.
- 🟢 **The baseline pays every stale edit.** id_only paid a changed account in all 20 payee-change cases.
- 🟢 **The re-check must sit in the same transaction as the payment.** The planted executor checked correctly but paid in all 40 "between" cases.
- 🟢 **Whole-record binding is just as safe but noisier:** it blocked all 20 note edits. Each one would send a payment back to an officer for no reason.
- 🟢 **Hashing the stored text fails on formatting:** it blocked 20 unchanged records only because another system rewrote them, with a different key order and the amount written with one decimal place.
- Every sequence log showed exactly the planted order for its case and outcome (0 exceptions), so the timings really happened as labelled. The material executor matched the key's expected outcome in 184 of 184 cases.

**Extra edits from the independent check** (not in the key; each run before the check and between):

| Edit | id_only | whole_record | material | raw_text | planted bug |
|---|---|---|---|---|---|
| amount 398000.001 | paid | blocked | blocked | blocked | paid between |
| amount stored as a number | paid | blocked | blocked | blocked | paid between |
| payee with a trailing space | paid | blocked | blocked | blocked | paid between |
| loan_status "Approved" | paid | blocked | blocked | blocked | paid between |
| borrower_flag deleted | paid | blocked | blocked | blocked | paid between |
| new field borrower_flag2 | paid | blocked | **paid** | blocked | paid |

**What this establishes:** an approval should bind to the values a person saw, the fields that matter, in canonical form, and be re-checked under the same lock as the action. Leave out any one of these and the test above shows the cost: stale payments, needless blocks, or blocks caused by formatting alone.

## How it works

`make_cases.py` (58 lines) writes the key. `executor.py` (about 230 lines) does the rest:
- `binding` computes each executor's approval value.
- `editor` and `executor` run as separate processes, coordinated by three events.
- `run_case` starts both and reads back the payment and the sequence log.

## AI assistance

Claude (Anthropic) wrote this code and README under Vijay's direction. A separate Claude session reviews it, so maker and checker share a model family.
