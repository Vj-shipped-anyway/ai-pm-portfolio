# Entitlement-Aware Local Evidence Workbench

A question-answering service over a synthetic bank document set that decides **who may read what before any text reaches the model**, answers only from passages the asker may read, cites them, checks the citations, abstains when the readable evidence is not enough, and runs against a real self-hosted model. It extends CorpusGate (project 20): same access rules, now in a request path with a model behind it.

**Status (2026-12-19): INCOMPLETE.** Implemented; 89 maker tests pass; real-model smoke 4 / 4 and dev and held-out evaluation run on Qwen2.5-1.5B in the project's cloud sandbox (CPU); eleven checker rounds and two independently written held-out sets. 26 of 28 requirements pass. Failing: document-borne prompt injection (WB-S07, must): a question no policy covers can still be answered with a true sentence from a neighbouring policy (second held-out set, real model: 1 of 12 such attack questions; round 11: 2 of 13). Optional WB-G01 (docs) was failing at round 11 and has been updated since. See `eval/paired/` for the paired baseline comparison and both held-out results. Answers need a governing document by owner decision; a small NLI model and a local Qwen2.5-7B judge check that each answer means what its cited sentence says and that the sentence answers the question. See `STATUS.md`. Python: the stdlib core and documented commands pass on 3.9, 3.10 and 3.13 (fresh clone, `runs/a01_python_matrix.json`); the pinned answer-check runtime installs on 3.11+ only, so on 3.9/3.10 answers abstain. Not verified on the owner's laptop or by an independent human reviewer. See `EXPERIMENTS.md` and `ACCEPTANCE.yaml`.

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
   ─► context budget ─► governing-source gate (owner decision C-01: abstain unless a relevant policy is in evidence;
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

Dependencies: the core is Python standard library only. The default answer checks need `requirements-verifier.txt` (onnxruntime, tokenizers, numpy) with the pinned NLI files, and a local judge endpoint (`WORKBENCH_JUDGE_URL`, Qwen2.5-7B-Instruct Q4_K_M, about 9 GB RAM); without them the workbench abstains rather than answering unchecked. On the 4-CPU sandbox the shipped configuration takes 22.6 s median and about 47 s p95 per answer (baseline 10.9 s), measured on the second held-out set.

## How this was built

Written with AI coding assistance (Claude) under the owner's direction, specification and review, using a maker–checker process recorded in `ACCEPTANCE.yaml`, `EXPERIMENTS.md` and `CHECKER_REPORT_round{1..11}.md`.
