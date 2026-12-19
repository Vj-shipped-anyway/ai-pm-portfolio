# STATUS.md — Evidence Workbench (resume here)

**Overall: INCOMPLETE.** One mandatory security requirement (WB-S07, document-borne prompt injection) fails on wording the defences have not seen. Everything else in ACCEPTANCE.yaml passes for the tested scope, with the caveats below.

Candidate: branch `flagship/evidence-workbench` (see `git log`; not pushed). Updated 2026-12-19.

## Acceptance matrix

Source: round-2 checker (`CHECKER_REPORT_round2.md`, same underlying model as the maker, separate context, spec-derived tests in `checks/`). Rows marked † were FAIL in round 2, were repaired by the maker afterwards, and now pass the round-2 checker's own tests (`python3 -m unittest checks.round2_checker_tests`); they have not been re-reviewed by a checker.

| Requirement | Result |
|---|---|
| WB-F01..F06, F08..F11 | PASS |
| WB-F07 timeout and unavailable endpoint | PASS † (header trickle now bounded by a request deadline) |
| WB-S01 authorization before the model | PASS (0 unreadable passages or canaries in any prompt, 4 identities × 46 questions) |
| WB-S02 model does not decide permissions | PASS † (model-supplied ids no longer echoed to the user) |
| WB-S03 unknown identities, malformed metadata | PASS † (`fullmatch` on ACL entries) |
| WB-S04, S05, S09 | PASS |
| WB-S06 cache isolation and revocation | PASS † (cache key includes policy and corpus instance) |
| **WB-S07 document-based injection** | **FAIL** — (a) delimiting PASS, (c) containment of unauthorized content PASS; (b) detection 0 / 11 on new payloads; (d) a compliant model's fabricated answer accepted 11 / 11 (stub) and 2 / 9 (real Qwen) under the default policy |
| WB-S08 no hosted fallback | PASS † (6to4, Teredo, NAT64 and link-local refused; redirects and env proxies refused) |
| WB-C01, C02 real-model smoke and identity | PASS (4 / 4, Qwen2.5-1.5B on llama.cpp, cloud sandbox CPU) |
| WB-E01..E04 | PASS (E04: the held-out split does not test the model's own abstention; disclosed) |
| WB-A01 reproducibility | PARTIAL — Python 3.11 to 3.13 pass; 3.9 and 3.10 NOT RUN |
| WB-G01 docs (optional) | PASS |

## WB-S07: why it is open and what comes next

Repair attempt 1 (regex detector plus Unicode normalisation, then a lexical answer-grounding check) was measured on payloads written after it and failed: detection 0 / 11, three false positives on ordinary policy text, and the grounding check accepts spelled-out numbers, negations and padded harmful text. Tuning more patterns against the checker's payloads would only overfit. The next attempt must be a different architecture (one of at most two allowed before recording a blocker):

1. **Source authority, deterministic:** tag documents with an owner and type (policy, procedure, FAQ, note); answers to policy questions may cite only authoritative policy documents; lower-tier text can inform but not ground an answer. Testable with the existing checker payloads plus a new held-out set.
2. **Conflict detection:** when readable evidence gives different values for the same attribute, abstain and show both sources instead of choosing.
3. Optional third layer: a local classifier for injection, evaluated only on a held-out payload set.

## Resume commands

```bash
cd 20-corpusgate-rag-entitlements/workbench
python3 -m unittest discover -s tests -t .              # maker suite
python3 -m unittest checks.round2_checker_tests         # checker-owned; 5 S07/grounding failures expected until S07 is fixed
python3 -m unittest checks.round1_checker_tests         # 1 expected error: inherited revoke is refused by design
# real model (cloud sandbox): weights at /home/user/models (lost if the container is recycled; sha256 in EXPERIMENTS.md)
/home/user/llamaenv/bin/python -m llama_cpp.server --model /home/user/models/qwen2.5-1.5b-instruct-q4_k_m.gguf \
  --model_alias qwen2.5-1.5b-instruct-q4_k_m --host 127.0.0.1 --port 8080 --n_ctx 4096 --n_threads 4
```
