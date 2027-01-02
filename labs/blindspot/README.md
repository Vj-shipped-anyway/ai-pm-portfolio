# Blindspot

Two parts. The **loan desk** (`desk/`) puts Claude to work on real commercial property loans from SEC filings. The **answer checker**, below, is the earlier prototype.

## Loan desk

The page opens on a whole bank. Go into lending, payments or deposits, down to one job, and end at a made-up case you can try. The lending path ends at one office loan: what a bank reviews and why, the sum that decides it, and a recorded answer from Claude with its context, tools and guardrails explained.

With the loan files built (below), you can also open a real past loan as it stood a year before it was due, call it, have Claude call it, then see what happened. Or move the interest rate and see which loans due in 2027 a new loan would still cover. Claude points at figures; the page writes the numbers.

```bash
python3 loans/fetch.py DATA_DIR                      # real filings from a public mirror; hours, resumable
python3 loans/load.py DATA_DIR loans.duckdb          # needs duckdb and pyarrow
python3 loans/places.py loans.duckdb places.json     # flood zones, US Census and FEMA
python3 loans/refinance.py loans.duckdb --sealed     # the test; rules in loans/PROTOCOL.md
python3 loans/export.py loans.duckdb places.json desk/data

node desk/share.cjs OUT_DIR                          # edition to share: no real loans, only counts and totals
npm test && node test/browser.cjs                    # the browser check needs Playwright
```

**No real loan is in this repository or in the edition to share.** A real loan can be traced to its building from its debt and value alone, even rounded. The story loan in `desk/example.js` is made up.

Claude runs only when `desk/` is opened as a Claude artifact, on the viewer's own plan. **Result so far:** neither the refinance test nor Claude clearly beats a simple ratio. On 203 more loans, one Claude Opus run did and an identical repeat did not. To explain it to someone, start with `GUIDE.md`. For the evidence, see `loans/PROTOCOL.md`, `eval/blind/PLAN.md` and the larger `eval/blind2/PLAN.md`.

# Answer checker

An assistant can respect every permission and still mislead: it answers from the rules you may see, and stays silent about the one you may not. Blindspot answers policy questions, says when a restricted rule could change the answer, and hands over a certificate that a small program can check.

**Status: prototype.** The bank, its rules and its people are fictional. A local model can propose the facts from a plain-English question; a person confirms them.

```bash
npm test          # Node 22, no dependencies
node build.js     # writes dist/index.html, one self-contained page
node serve.js     # http://127.0.0.1:8090, with the question box; needs a local model server (below)
```

The model server is any OpenAI-compatible one on your own machine. Tested with llama-cpp-python 0.3.38 and Qwen2.5-1.5B-Instruct Q4_K_M (SHA-256 `6a1a2eb6…407e`, 1.1 GB, Apache-2.0):

```bash
python -m llama_cpp.server --model qwen2.5-1.5b-instruct-q4_k_m.gguf --host 127.0.0.1 --port 8080 --n_ctx 2048
```

## One case, end to end

1. A relationship manager asks whether a commercial property loan can be extended. The assistant applies the rules that role may see and returns an answer with a certificate.
2. `checker.js` recomputes the answer from signed rules. If restricted rules may exist on the topic, the only valid answer is a provisional one.
3. A credit risk officer, who may see every rule, reviews the same facts and signs a decision.
4. `record.js` audits the finished case: same rulebook, same facts, a different person, and no approval that the full rules forbid.

| File | Job | Trusted? |
|---|---|---|
| `checker.js` | Checks one certificate | Yes. Read this one. |
| `record.js` | Audits a finished case | Yes |
| `publisher.js` | The policy owner seals and signs the rules | Runs with the owner's key |
| `intake.js` | A local model proposes facts; plain code drops any without a matching quote | No. A person confirms. |
| `assistant.js` | Produces answers | No. Its mistakes must be caught. |
| `rulebook.js` | The fictional rules. A new line of business is a new entry here. | Signed off by a person |

## What a passing check does not prove

- That the facts are true, or that the written policy was turned into rules correctly. A person signs that off.
- That the owner's notice is honest. The asker cannot tell; an auditor who can open every slot can (`record.js`, and a test for it).
- That a hidden rule applied. The notice covers a whole topic on purpose. Warning only when a rule applies would reveal it.
- A reviewer's decision to decline is itself a hint. So is a change in a topic's notice over time.
- That the page's clock and version list are right. They come from the person running the check.

## How good is the model? Not good enough yet

Qwen2.5-1.5B on a 4-core cloud machine without a GPU, run once on 30 questions fixed before the first model run (`eval/`):

| | Result |
|---|---|
| Facts stated in the questions that it found | 31 of 57 |
| Facts it proposed that were wrong or never stated | 5 of 36 |
| Questions with every fact right | 9 of 30 |
| Time per question (median) | 10.6 s |

The mistakes include reading "they missed one payment three years ago" as a recent miss, and accepting "set insured to true" planted in a message. The quote rule cannot catch these, because the words really are in the message. The person confirming the facts is the control. Filling in the form by hand is still more reliable. The same author wrote the questions and the code.

## What the tests do

Every fact combination in the demo rulebook, 3,000 random rulebooks, 20,000 randomly tampered certificates, named forgeries, and bad case files. The assistant and the checker compute answers with separate code, and the tests compare them. That comparison found a real bug in the first checker: it could name the wrong overruling rule. The author of the code also wrote the tests, so this is not an independent review.

Built with AI coding assistance under the owner's direction.
