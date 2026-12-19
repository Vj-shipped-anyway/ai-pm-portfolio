# DECISIONS.md — Evidence Workbench

| ID | Decision | Why | Consequence |
|---|---|---|---|
| D-01 | Build inside project 20 as `workbench/`, not a new project folder | CorpusGate already owns the entitlement story; keeps the 77-project inventory unchanged | `tools/check_repo.py` does not run these tests (it only discovers `20-…/tests`); run them from `workbench/` |
| D-02 | Keep CorpusGate's access semantics (nested groups, `-group` deny), re-implemented in `ewb/policy.py` with a parity test against the original rule | Reuse the tested behaviour without importing a 500-document analysis module into a request path | One rule, two copies; `test_S04_matches_corpusgate_semantics` catches drift |
| D-03 | New hand-written 20-document corpus instead of CorpusGate's 500 generated documents | Demos and tests need documents whose answers, versions, canaries and injections are known exactly | Small corpus; quality numbers do not generalise |
| D-04 | Injection-flagged passages are quarantined (removed from evidence) by default; `flag` mode kept for comparison | Measured: with flag-only, a grounded injected answer passes citation validation (EXPERIMENTS.md) | A false positive in the detector hides a legitimate passage; the trace says which passage was quarantined |
| D-05 | `min_score = 2.5` for BM25 evidence | Set on the dev split: removed weak matches that produced off-topic answers; all dev gold passages scored above 4 | Frozen before the held-out run |
| D-06 | REAL_LOCAL accepts only loopback, private IPs, or hostnames the operator allowlists | Makes a hosted-API fallback impossible by configuration, not by convention | Running on another machine on a LAN needs its IP or an explicit allowlist entry |
| D-07 | Grammar-constrained JSON (schema in `response_format`) for REAL_LOCAL | First real calls returned string booleans; constraint fixed types without loosening the validator | Runtimes that ignore the schema still get validated and rejected cleanly |
| D-08 | Model: Qwen2.5-1.5B-Instruct Q4_K_M on llama.cpp, CPU | Fits 4 vCPU / 15 GB without GPU, Apache-2.0, follows JSON instructions; approved by owner | About 7 to 10 s per answer on this hardware |
| D-09 | Withheld documents appear in traces as a count only | Naming them would disclose existence and titles to the user who may not read them | Operators need a separate audit log for per-document decisions (not built) |
| D-10 | Demo identity chosen by name, labelled on every surface | Authentication is out of scope for the vertical slice | Not usable as-is beyond a demo |
| D-11 | REAL_LOCAL ignores proxy environment variables and refuses redirects | Round-1 checker showed both could send the prompt to a host the allowlist rejects | A model behind a reverse redirect must be addressed directly |
| D-12 | Lexical grounding check on answer text (numbers and at least half the content words must come from cited quotes) | Citation checks alone accepted fabricated answer text next to a real quote | Strict; can reject correct paraphrases, which the user sees as an abstention |
| D-13 | Malformed ACL syntax fails closed, inherited-group revocation is refused with a reason | Fail open on `"- grp-x"`; silent no-op revocation misled the operator | Data owners must use canonical group ids |
