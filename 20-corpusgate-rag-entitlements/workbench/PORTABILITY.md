# Portability and zero-recurring-cost plan (flagship workbench)

Status: **backlog, not started.** Requested by the owner on 2026-12-20. Nothing has been migrated. The current milestone is not interrupted for this work. A practical recommendation will be ready before any public launch. The static hosting of the portfolio website and project pages is covered in the showcase workstream's plan. This file covers the flagship's repository, its local models and its demos.

## Cost classes

These four classes are kept separate. Nothing here promises unlimited free inference or a free tier that lasts forever.

| Class | What falls in it for the flagship |
|---|---|
| **No additional subscription cost** | Source code, tests, documents and evaluation records kept in a git repository the owner already has. FIXTURE mode, which runs on Python's standard library with no model. |
| **Free tier with limits** | A public GitHub repository and GitHub Actions minutes for CI on a public repository. Both are subject to GitHub's current terms and limits, which can change. Static hosting of recorded demos (see the showcase plan). |
| **Runs on the owner's hardware** | Real inference: llama.cpp (via llama-cpp-python) with Qwen2.5-1.5B and Qwen2.5-7B, plus the ONNX NLI model. There is no service fee, but the owner pays for the hardware and electricity, and it needs about 13 GB of free RAM. |
| **Optional paid hosting or inference** | Not used and not planned. A hosted endpoint or an always-on server would need its own cost approval. |

## Backlog

| ID | Item | Done when |
|---|---|---|
| PORT-1 | **Repository portability.** Keep weights, caches and secrets out of git: model files are fetched by documented commands and checked against the SHA-256 values in `MODELS.md`. Keep every file well under GitHub's per-file limits. A git bundle is kept as an exportable backup. | The branch clones and passes the stdlib tests on a clean machine. A size check runs in a script. The bundle restores. |
| PORT-2 | **Owner-hardware runbook.** Step-by-step setup on the owner's own computer: Python 3.11 or later, llama-cpp-python, the model downloads with hash checks, server start commands, environment variables, and the real smoke test. Real inference has so far run only in the project cloud sandbox (Linux, CPU). macOS or Windows, and Metal or GPU builds, are **untested** until this item is done. | A REAL_LOCAL smoke run passes 4 of 4 on the owner's machine, recorded with that machine's description. |
| PORT-3 | **Configurable endpoints.** The workbench already reads `WORKBENCH_REAL_LOCAL_URL` and `WORKBENCH_JUDGE_URL` and checks the judge's model id. Document the OpenAI-compatible local servers that can stand behind these variables (llama.cpp server, llama-cpp-python), and keep the rule that there is no hosted fallback. | A test proves that an unreachable endpoint makes the workbench abstain instead of silently falling back. |
| PORT-4 | **Model licences and alternatives.** All current models are Apache-2.0 (`MODELS.md`). Record what a lower-RAM machine could run instead, for example a smaller judge. Any substitute needs its own calibration and a new evaluation before a claim can be made about it. | A table of options with RAM, licence and evidence status (measured or not measured). |
| PORT-5 | **Recorded public demo.** A static, clearly labelled "recorded run" page built from saved REAL_LOCAL rows and screenshots, giving the commit, date, host and models. It sits next to the live FIXTURE demo and the instructions for real local execution. It needs no running inference. | The page states "recorded, not live". Its numbers match the evidence files. The visual check passes. |
| PORT-6 | **Reproducible environment.** Pin dependency versions (`requirements-verifier.txt` plus a llama-cpp-python pin). Record the supported Python versions: 3.11 or later for inference; 3.9 and 3.10 abstain only. | A fresh environment built from the pins passes the maker suite. |

## Recommendation (draft, to be finalised before launch)

Keep the code and evidence in the existing GitHub repository, which is free for a public repository within GitHub's limits. Publish only recorded demos and FIXTURE mode publicly. Run real inference only on the owner's own computer, following the PORT-2 runbook. This avoids paid hosting and paid inference entirely. Its costs are the limits of the free tier and the owner's own hardware.
