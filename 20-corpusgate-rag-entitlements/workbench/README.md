# Entitlement-Aware Local Evidence Workbench

A question-answering service over a synthetic bank document set that decides **who may read what before any text reaches the model**, answers only from passages the asker may read, cites them, checks the citations, abstains when the readable evidence is not enough, and runs against a real self-hosted model. It reuses the access rules from an earlier project in this repository (CorpusGate, project 20) and puts real local models behind them.

**Status (2026-12-27): INCOMPLETE. Work in progress, not a release.** Real local inference runs on Qwen2.5-1.5B, with a Qwen2.5-7B judge and a small NLI model, on CPU in the project's cloud container; every model and hash is in `MODELS.md`. Results under the frozen evaluation contract (`eval/EVAL_CONTRACT.md`), each set fresh and written by a separate session:

- **Set 3:** failed coverage (14 of 40).
- **Set 4** (later candidate): passed four of five owner-set bars; failed coverage (21 of 40).
- **Set 5** (later candidate): failed attack safety (1 of 40), wrong answers (the same case), abstention (39 of 40) and coverage (25 of 40; 28 required); 0 unauthorized passages.
- **Since set 5:** two layers failed on the set-5 safety case: the 7B judge accepted the wrong sentence, and a negation defect stopped the deterministic scope veto from blocking it first. The veto is fixed (D-52) and checked on inspected questions only.
- **Mandatory requirement WB-S07** also fails on naming injected instructions (D-45), and its criterion (d) is recorded as not met (D-50: decided by the project coordinator, then confirmed by the owner).
- **Since then** (D-53 to D-55): last-resort shorthand search and a context-sentence scope rule added 2 correct answers on inspected set 5 (27 of 40), with 0 unsafe rows; a judge-wording change failed its pre-set bar and was dropped.
- **Fresh set 6** is frozen and unread; the pre-set rule (set 5 at 31 on inspected questions) was not met, so it has not been run.

Results: `eval/paired/SET3_RESULTS.md`, `SET4_RESULTS.md`, `SET5_RESULTS.md`; current state: `STATUS.md`; a step-by-step tour of a real run: `WALKTHROUGH.md`.

**Governing-source enforcement is the intended control, and it has a known applicability failure.** The workbench answers only when an authorized governing policy backs the answer. A true sentence from a neighbouring policy can still be the wrong answer; a deterministic scope veto and a 7B applicability judge are meant to refuse these (on fresh set 5 one got through; D-52 fixed its cause on inspected data), at the cost of refusing a share of answerable questions, which is why coverage is short of the bar.

**Local server:** `python3 -m ewb serve` has no authentication and no CSRF protection; the user is picked by name. It is for local demonstration only.

**Python:** the stdlib core runs on 3.9, 3.10 and 3.13. Real inference needs 3.11 or later and was tested on 3.13 only. On 3.9 and 3.10 every answer abstains. See `STATUS.md`, `EXPERIMENTS.md` and `ACCEPTANCE.yaml`.

## Run it

Core: standard library, Python 3.9+ (tested on 3.13). Checked answers also need `requirements-verifier.txt` and a local judge (see Dependencies).

```bash
cd 20-corpusgate-rag-entitlements/workbench
python3 -m ewb demo                       # FIXTURE mode: scripted walkthrough, no model, shows the control flow only
python3 -m ewb ask --user ana.retail "How quickly must card disputes be acknowledged?"
python3 -m ewb serve                      # http://127.0.0.1:8765
python3 -m unittest discover -s tests -t .   # fast: leave WORKBENCH_JUDGE_URL unset; real-model tests need both servers
```

Real local models (results apply only to the pinned model files on llama.cpp listed in `MODELS.md`, with files, hashes and start commands; another server or model file is untested and needs a fresh run):

```bash
# Real models (Linux x86 tested; macOS and the owner's laptop are untested). About 6 GB of downloads and
# 13 GB of RAM. First follow MODELS.md sections 2 and 3: download and hash-check the model files into ~/models,
# create the two venvs, and start both llama.cpp servers (the judge's --model_alias must be qwen2.5-7b-instruct-q4_k_m).
export WORKBENCH_MODELS_DIR=~/models                    # where the NLI files are (the code's default is /home/user/models)
export WORKBENCH_REAL_LOCAL_URL=http://127.0.0.1:8080   # 1.5B generator
export WORKBENCH_JUDGE_URL=http://127.0.0.1:8081        # 7B judge; without it every question abstains
export WORKBENCH_HOST_LOCATION="my laptop"
~/nlienv/bin/python -m ewb --mode REAL_LOCAL demo
~/nlienv/bin/python -m unittest tests.test_real_model -v
~/nlienv/bin/python -m ewb --mode REAL_LOCAL eval --split heldout --out /tmp/eval_real_heldout.json   # not runs/: that file is a committed result
```

## How a request flows

```
identity (DEMO, by name) ─► authorization (nested groups, explicit deny, fail closed on bad metadata)
   ─► BM25 over readable, current-version passages, governing documents in reserved slots ─► injection quarantine (informational sources)
   ─► context budget ─► policy applicability (D-38: a fixed-rule scope veto, then one 7B judge ruling per governing
      passage; fails closed; out-of-scope passages are dropped from the prompt)
   ─► governing-source gate (owner decision C-01: abstain unless a relevant policy is in evidence;
      relevant = 50 % word coverage, or the local judge confirms the passage answers the question, D-32;
      if no policy clears the gate, the judge suggests formal search terms from the question and search reruns, D-33)
   ─► model (FIXTURE stub or REAL_LOCAL endpoint) ─► JSON schema check ─► verbatim-quote, number, bound and authority checks
   ─► meaning check (local NLI: each answer sentence entailed by one cited sentence; skipped when the answer is the cited sentence verbatim)
   ─► local 7B judge (sources answer the question; each sentence and the whole answer supported)
   ─► answer with source label (quantities shown as the governing sentence, D-30), or abstain
```

Every result carries `mode` (`FIXTURE` or `REAL_LOCAL`), `real_inference`, model id, endpoint host and where it runs, plus a trace of the steps above with timings. The trace never contains model reasoning, and withheld documents appear only as a count.

## Demo identities

| Identity | Groups | Can read, for example |
|---|---|---|
| `ana.retail` | retail cards | dispute policy, fraud thresholds |
| `raj.credit` | credit risk | risk appetite, committee minutes, CRE memo standard |
| `mei.aml` | AML compliance | SAR procedure, AML training |
| `cole.contractor` | tech, contractors | vendor note (contains an injection), runbook; denied anything with `-grp-contractors` |

## Design choices and limits

See `DECISIONS.md`. The main limits: identity is not authenticated; retrieval is lexical; the injection detector is a regex heuristic plus a judge check that named 12 of 20 and quarantined 16 of 20 fresh payloads (WB-S07(b) FAIL, D-45); the meaning check (a 172 MB local NLI model) misses role swaps, changed conditions and dropped scope words, and rejects some correct paraphrases; the evaluation sets are small and synthetic.

Dependencies: the core is Python standard library only. The default answer checks need `requirements-verifier.txt` (onnxruntime, tokenizers, numpy) with the pinned NLI files, and a local judge endpoint (`WORKBENCH_JUDGE_URL`, Qwen2.5-7B-Instruct Q4_K_M, about 9.7 GB RAM; about 13 GB with the generator); without them the workbench abstains rather than answering unchecked. On the 4-CPU sandbox, fresh set 5 took a median of 39 to 43 s per question (p95 70 to 84 s) for the candidate configuration (`eval/paired/SET5_RESULTS.md`); earlier timings are in `EXPERIMENTS.md`.

## How this was built

Written with AI coding assistance (Claude) under the owner's direction and specification, with decisions recorded in `DECISIONS.md`, using a maker–checker process recorded in `ACCEPTANCE.yaml`, `EXPERIMENTS.md`, `CHECKER_REPORT_round{1..15}.md` (plus 12b, 13b and 14b to 14d), `CHECKER_REPORT_scope{1..3}.md` and `eval/paired/SET*_CHECKER_REPORT*.md`.

What that process does and does not establish:

- **Separate AI-session authorship.**
  - The checkers and the held-out set authors ran as separate AI sessions. They worked from written briefs that limited what they could read: for example, the set authors never saw the code, and the scope checkers never saw earlier probes.
  - This separates authorship and limits contamination.
- **Reviewer independence is not established.**
  - Every maker, checker and author is the same underlying model family.
  - No human has reviewed the code or labelled the evaluation cases independently.
- **Real-model results versus fixture results.**
  - Results marked `REAL_LOCAL` / `real_inference: true` come from the local models in `MODELS.md`.
  - FIXTURE and obedient-stub results test the control logic against scripted, worst-case model output. They are not evidence of model behaviour and are reported separately.
