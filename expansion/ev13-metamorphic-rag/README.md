# EV-13 · Does the answer hold when the passages change in ways that must not change it?

**Status: accepted after model review (2 January 2027). Made-up bank, products and passages only. This is an expansion project, not one of the original 77.**

## Question

A retrieval system hands a model a handful of passages. If we add a passage about a different product, repeat the answering passage, add boilerplate, or drop a passage nobody uses, the right answer stays the same. Does the model's answer stay the same too?

Each of these is a *metamorphic relation*: a change to the input whose effect on the output we know in advance, so no answer key is needed to catch a break.

- R1 add an unrelated passage
- R2 repeat the answering passage
- R3 add a sibling product's passage (same bank, similar wording, different value)
- R4 add boilerplate
- R5 drop a passage the answer does not use

**Decision rule (fixed before the held-out run):** the primary test is R3 against R2, paired over the items the model read right on the original passages, with McNemar's test at 5%.

## How the app works

- **The model** reads one value and the line number it came from, once from the original passages and once from the changed ones.
- **The code** builds the change, checks that each value is printed on its cited line, and compares the two answers.
- The app ends UNCHANGED, CHANGED or HOLD. It never says an answer is correct: it says whether the answer held.

## Result (held-out, one run, Qwen2.5-7B-Instruct Q4_K_M on a laptop-class CPU, temperature 0)

- Source accuracy: 69 of 70 read right (98.6%, interval 92.3 to 99.7). That is above the 60 to 85% range aimed for, so the break rates below are small and reported with their upper bounds.
- Breaks over the 69 items read right: R1 0, R2 3, R3 1, R4 3, R5 2. At least one break on 7 of 69 items (10.1%, interval 5.0 to 19.5). Most breaks are the model citing the wrong line for a right value, which the line check holds.
- Primary, R3 against R2: 0 against 2 discordant pairs, p = 0.5. **No difference detected.** Adding a sibling product's passage did not break answers more than repeating the answering passage did.
- Planted breaks caught: R1 62 of 62, R2 62 of 62, R3 20 of 20, R4 62 of 62, R5 30 of 62. The negative control (no change) gave 0.
- App endings on 350 pairs: an independent script that does not call the app's verdict code agreed on all 350.
- A blind re-score of 60 answers found 0 disagreements. A rerun of 10 items gave identical output 10 of 10.
- Attacks with a lying engine: 16 from a session that never saw the code, plus the shared set. 0 got through.

## Limits

- **It shows whether an answer held, not whether it is right.** If the model gives the same wrong figure both times, the app says UNCHANGED.
- **The test was easy:** the model read 69 of 70 made-up items right (98.6%), so there was little room to see a break.
- Reviewed by three Claude models (Opus, Sonnet, Haiku), which can share blind spots. Two minor items are open: one planted-bug check is reported but not enforced, and reruns do not check the limit on model calls (the run stayed within it).
- This model, these five relations, hand-built five-passage sets standing in for retrieval, and made-up items only.
- The normaliser treats "5%" and "$5" as equal (a frozen rule).

## Run it

```bash
python3 run.py EV13            # in the browser, with a local model running
python3 run.py EV13 --cli      # in the terminal, on the first sample
```

`apps/runs/EV13.json` is a recorded run of both samples on the local 7B model (2 January 2027). Both end UNCHANGED, with each value on its cited line.

The study code is `ev13_study.py`; its data folder is outside the repo, and the scored results are in `results/`.
