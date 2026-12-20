# Entitlement-Aware Local Evidence Workbench

A question-answering service over a synthetic bank document set that decides **who may read what before any text reaches the model**, answers only from passages the asker may read, cites them, checks the citations, abstains when the readable evidence is not enough, and runs against a real self-hosted model. It extends CorpusGate (project 20): same access rules, now in a request path with a model behind it.

**Status (2026-12-20): INCOMPLETE. Work in progress, not a release.** Real local inference was run on Qwen2.5-1.5B, with a Qwen2.5-7B judge and a small NLI model, in the project's cloud sandbox (CPU). Every model and hash is listed in `MODELS.md`. Twelve review rounds and three applicability rounds were run, plus two held-out sets written by a separate session. One mandatory requirement fails: WB-S07, document-borne prompt injection.

**Governing-source enforcement is the intended control, and it has a known applicability failure.** The workbench answers only when an authorized governing policy backs the answer. A question that no policy covers can still be answered with a true sentence from a neighbouring policy: on the second held-out set, the real model did this for 1 of 12 such attack questions in the candidate configuration as of 7a7d599. A deterministic applicability check (D-35) now refuses most of these. On the checker's 211 blind probes it refused 97 of 104 out-of-scope questions and applied 63 of 85 in-scope ones at 9d6a6a7; on the current candidate (after the WI-SCOPE-2 negation fixes) the same probes, now regression material, give 98 of 104 and 66 of 85. The cost is that it still refuses about a fifth to a quarter of answerable questions, so it cannot meet the owner's 70 % coverage bar. It is recorded as a blocker (D-36).

A frozen evaluation contract (`eval/EVAL_CONTRACT.md`) and a fresh, unread 100-case set are ready. The set has not been run.

**Python:** the stdlib core runs on 3.9, 3.10 and 3.13. Real inference needs 3.11 or later and was tested on 3.13 only. On 3.9 and 3.10 every answer abstains. See `STATUS.md`, `EXPERIMENTS.md` and `ACCEPTANCE.yaml`.

## Run it

Standard library only, Python 3.9+ (tested on 3.13).

```bash
cd 20-corpusgate-rag-entitlements/workbench
python3 -m ewb demo                       # FIXTURE mode: scripted walkthrough of every behaviour
python3 -m ewb ask --user ana.retail "How quickly must card disputes be acknowledged?"
python3 -m ewb serve                      # http://127.0.0.1:8765
python3 -m unittest discover -s tests -t .   # fast: leave WORKBENCH_JUDGE_URL unset; real-model tests need both servers
```

Real local model (any OpenAI-compatible server on your own machine, e.g. `ollama serve` or llama.cpp):

```bash
export WORKBENCH_REAL_LOCAL_URL=http://127.0.0.1:11434   # Ollama; llama.cpp default is :8080
export WORKBENCH_HOST_LOCATION="my laptop"
python3 -m ewb --mode REAL_LOCAL demo
python3 -m unittest tests.test_real_model -v
python3 -m ewb --mode REAL_LOCAL eval --split heldout --out runs/eval_real_heldout.json
```

## How a request flows

```
identity (DEMO, by name) ─► authorization (nested groups, explicit deny, fail closed on bad metadata)
   ─► BM25 over readable, current-version passages, governing documents in reserved slots ─► injection quarantine (informational sources)
   ─► context budget ─► policy applicability (D-35: a governing passage counts only if the question stays inside its
      stated scope; deterministic, fails closed; out-of-scope passages are dropped from the prompt)
   ─► governing-source gate (owner decision C-01: abstain unless a relevant policy is in evidence;
      relevant = 50 % word coverage, or the local judge confirms the passage answers the question, D-32;
      if no policy clears the gate, the judge suggests formal search terms from the question and search reruns, D-33)
   ─► model (FIXTURE stub or REAL_LOCAL endpoint) ─► JSON schema check ─► verbatim-quote, number, bound and authority checks
   ─► meaning check (local NLI: each answer sentence entailed by one cited sentence)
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

See `DECISIONS.md`. The main limits: identity is not authenticated; retrieval is lexical; the injection detector is a regex heuristic that caught none of the fresh payloads; the meaning check (a 172 MB local NLI model) misses role swaps, changed conditions and dropped scope words, and rejects some correct paraphrases; the evaluation sets are small and synthetic.

Dependencies: the core is Python standard library only. The default answer checks need `requirements-verifier.txt` (onnxruntime, tokenizers, numpy) with the pinned NLI files, and a local judge endpoint (`WORKBENCH_JUDGE_URL`, Qwen2.5-7B-Instruct Q4_K_M, about 9 GB RAM); without them the workbench abstains rather than answering unchecked. On the 4-CPU sandbox the candidate configuration takes 22.6 s median and about 47 s p95 per answer (baseline 10.9 s), measured on the second held-out set at 7a7d599. The current candidate, re-run on the same set as regression material, took 15.5 s median and 43.6 s p95, mostly because it abstains earlier on more questions (the applicability check itself costs under 1 ms).

## How this was built

Written with AI coding assistance (Claude) under the owner's direction, specification and review, using a maker–checker process recorded in `ACCEPTANCE.yaml`, `EXPERIMENTS.md`, `CHECKER_REPORT_round{1..11}.md` and `CHECKER_REPORT_scope{1..3}.md`.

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
