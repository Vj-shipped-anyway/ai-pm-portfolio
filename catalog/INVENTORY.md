# Inventory reconciliation

Candidate: commit `9bf6d7a` (project folders), checked 2026-12-18. Generated facts below come from
`catalog/projects.json`; rerun `python3 tools/validate_catalog.py` to re-check them against the folders.

## Result

| Check | Expected | Found |
|---|---|---|
| Project folders (`NN-name/`) | 77 (migration packet, root README) | 77 |
| Number range | 01 to 77, no gaps | 01 to 77, gaps: none |
| Duplicate ids | none | none |
| Case studies (01-27) | 27 | 27 |
| Checks (28-77) | 50 | 50 |
| Listed in the root README tables | 77 | 77 |
| `tools/check_repo.py` result | all ok | 77 ok (02 needed numpy, pandas, scipy installed first; see the evidence log) |

No missing entries, duplicates or count differences. The expected count of 77 holds.

## Same name, different project

These share a name and are separate projects by design: the later one is a smaller tool that says in its README
that it extends the earlier one. They are counted once each, and each page links to the other.

| Name | Ids |
|---|---|
| tiergate | 11, 35 |
| swapbrief | 13, 47 |
| controlmap | 16, 48 |
| fairlens | 17, 70 |
| scopekeeper | 23, 59 |

Other "builds on" links (a check that extends a case study or another check) are in the table below and on each page.

## Categories

Case studies are grouped by the stage the root README assigns them; checks by the domain heading they sit under.

| Category | Projects |
|---|---|
| Test before launch | 6 |
| Watch and respond | 4 |
| Commercial real estate | 2 |
| Defend in production | 4 |
| Show it pays and is used | 3 |
| Keep the evidence | 2 |
| Govern the intake | 4 |
| Find the work and hand it off | 2 |
| AI operations: agents, evals and gates | 22 |
| Model risk and governance | 6 |
| Payments | 4 |
| Fraud, disputes and financial crime | 4 |
| Cloud and cost | 5 |
| Commercial and business banking | 7 |
| Data | 2 |

## All projects

| Id | Project | Kind | Category | Verification | Inference | Builds on |
|---|---|---|---|---|---|---|
| 01 | [HalluGuard](../01-halluguard-bank-chatbot-safety/) | case study | Test before launch | partially tested | fixture |  |
| 02 | [DriftSentinel](../02-driftsentinel-model-drift-monitoring/) | case study | Watch and respond | partially tested | none |  |
| 03 | [LeaseGuard](../03-leaseguard-cre-lease-verification/) | case study | Commercial real estate | partially tested | fixture |  |
| 04 | [EvalForge](../04-evalforge-llm-eval-platform/) | case study | Test before launch | partially tested | none |  |
| 05 | [AgentWatch](../05-agentwatch-agent-observability/) | case study | Watch and respond | partially tested | none |  |
| 06 | [PromptShield](../06-promptshield-prompt-injection-defense/) | case study | Defend in production | partially tested | none |  |
| 07 | [InferenceLens](../07-inferencelens-inference-finops/) | case study | Show it pays and is used | partially tested | none |  |
| 08 | [OversightOps](../08-oversightops-hitl-workflow/) | case study | Keep the evidence | partially tested | none |  |
| 09 | [LineageLog](../09-lineagelog-ai-decision-audit/) | case study | Keep the evidence | partially tested | none |  |
| 10 | [DealSentry](../10-dealsentry-cre-underwriting/) | case study | Commercial real estate | partially tested | none |  |
| 11 | [TierGate](../11-tiergate-ai-usecase-intake/) | case study | Govern the intake | partially tested | none |  |
| 12 | [ValueLedger](../12-valueledger-ai-benefit-tracking/) | case study | Show it pays and is used | partially tested | none |  |
| 13 | [SwapBrief](../13-swapbrief-model-migration/) | case study | Test before launch | partially tested | none |  |
| 14 | [PolicyNeedle](../14-policyneedle-long-context-fidelity/) | case study | Test before launch | partially tested | fixture |  |
| 15 | [SchemaWatch](../15-schemawatch-tool-schema-drift/) | case study | Test before launch | partially tested | none |  |
| 16 | [ControlMap](../16-controlmap-ai-obligation-crosswalk/) | case study | Govern the intake | partially tested | none |  |
| 17 | [FairLens](../17-fairlens-credit-model-fairness/) | case study | Test before launch | partially tested | none |  |
| 18 | [VendorLens](../18-vendorlens-ai-vendor-due-diligence/) | case study | Govern the intake | partially tested | none |  |
| 19 | [IncidentLedger](../19-incidentledger-ai-incident-response/) | case study | Watch and respond | partially tested | none |  |
| 20 | [CorpusGate](../20-corpusgate-rag-entitlements/) | case study | Defend in production | partially tested | none |  |
| 21 | [AdoptionPulse](../21-adoptionpulse-ai-enablement-funnel/) | case study | Show it pays and is used | partially tested | none |  |
| 22 | [ShadowScan](../22-shadowscan-unsanctioned-ai-discovery/) | case study | Defend in production | partially tested | none |  |
| 23 | [ScopeKeeper](../23-scopekeeper-agent-permission-review/) | case study | Defend in production | partially tested | none |  |
| 24 | [PortfolioBoard](../24-portfolioboard-ai-program-portfolio/) | case study | Govern the intake | partially tested | none |  |
| 25 | [KillSwitch](../25-killswitch-ai-fallback-drills/) | case study | Watch and respond | partially tested | none |  |
| 26 | [StepScout](../26-stepscout-task-mining-agent-candidates/) | case study | Find the work and hand it off | partially tested | none |  |
| 27 | [AgentKit](../27-agentkit-reference-agent-and-playbook/) | case study | Find the work and hand it off | verified for stated scope | fixture |  |
| 28 | [Tool Schema Drift](../28-tool-schema-drift/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 15 |
| 29 | [TPRM Gap Map](../29-tprm-gap-map/) | check | Model risk and governance | verified for stated scope | none | 18 |
| 30 | [Payment Mandate Check](../30-payment-mandate-check/) | check | Payments | verified for stated scope | none | 23, 27 |
| 31 | [Intake Tier Action](../31-intake-tier-action/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 11 |
| 32 | [Evidence Gate](../32-evidence-gate/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 11, 24 |
| 33 | [Shadow Score](../33-shadow-score/) | check | AI operations: agents, evals and gates | verified for stated scope | none |  |
| 34 | [audit-chain (hash-chained log)](../34-audit-chain/) | check | AI operations: agents, evals and gates | verified for stated scope | none |  |
| 35 | [TierGate Skill](../35-tiergate/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 11 |
| 36 | [payment-repair (AgentKit extension)](../36-payment-repair/) | check | Payments | verified for stated scope | none | 27 |
| 37 | [Entitlement Canary (leak test for retrieval)](../37-entitlement-canary/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 20, 28 |
| 38 | [Injection Pack](../38-injection-pack/) | check | AI operations: agents, evals and gates | verified for stated scope | none |  |
| 39 | [Claims Check](../39-claims-check/) | check | AI operations: agents, evals and gates | verified for stated scope | none |  |
| 40 | [Eval Gate](../40-eval-gate/) | check | AI operations: agents, evals and gates | verified for stated scope | none |  |
| 41 | [narrative-trace (citation check)](../41-narrative-trace/) | check | Fraud, disputes and financial crime | verified for stated scope | none | 39 |
| 42 | [Trajectory Eval (task suite)](../42-trajectory-eval/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 04, 27 |
| 43 | [agent-breaker](../43-agent-breaker/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 25, 27 |
| 44 | [Inventory Check](../44-inventory-check/) | check | Model risk and governance | verified for stated scope | none | 11, 16, 28 |
| 45 | [Concentration Register (VendorLens extension)](../45-concentration-register/) | check | Cloud and cost | verified for stated scope | none | 18 |
| 46 | [plan-guard (plan JSON policy checks)](../46-plan-guard/) | check | Cloud and cost | verified for stated scope | none | 28 |
| 47 | [SwapBrief CLI](../47-swapbrief/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 13 |
| 48 | [ControlMap CLI](../48-controlmap/) | check | Model risk and governance | verified for stated scope | none | 16 |
| 49 | [⏳ dispute-clock (Reg E style clocks)](../49-dispute-clock/) | check | Fraud, disputes and financial crime | verified for stated scope | none | 19 |
| 50 | [Review Capacity](../50-review-capacity/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 08 |
| 51 | [Memo Tieout](../51-memo-tieout/) | check | Commercial and business banking | verified for stated scope | none | 39 |
| 52 | [prompt-diff-risk (PR check)](../52-prompt-diff-risk/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 04, 13, 28 |
| 53 | [feature-contract (schema check)](../53-feature-contract/) | check | Data | verified for stated scope | none | 15, 28 |
| 54 | [runbook-dryrun](../54-runbook-dryrun/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 19, 27 |
| 55 | [challenge-pack](../55-challenge-pack/) | check | Model risk and governance | verified for stated scope | none | 11, 16 |
| 56 | [aigf-checks](../56-aigf-checks/) | check | Model risk and governance | verified for stated scope | none | 16 |
| 57 | [recon-agent (match with evidence)](../57-recon-agent/) | check | Payments | verified for stated scope | none |  |
| 58 | [plant (synthetic data with answer keys)](../58-plant/) | check | AI operations: agents, evals and gates | verified for stated scope | none |  |
| 59 | [ScopeKeeper CLI](../59-scopekeeper/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 23 |
| 60 | [AI Ops Operating Model Review](../60-ai-ops-operating-model/) | check | AI operations: agents, evals and gates | verified for stated scope | none |  |
| 61 | [MCP Scope Lint](../61-mcp-scope-lint/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 23 |
| 62 | [ATLAS Case Study](../62-atlas-case-study/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 05 |
| 63 | [call-notes-actions (grounding check)](../63-call-notes-actions/) | check | Commercial and business banking | verified for stated scope | fixture |  |
| 64 | [Cost Gate](../64-cost-gate/) | check | Cloud and cost | verified for stated scope | none | 07, 13 |
| 65 | [Failover Scorecard (KillSwitch extension)](../65-failover-scorecard/) | check | Cloud and cost | verified for stated scope | none | 25 |
| 66 | [Deprecation Impact](../66-deprecation-impact/) | check | AI operations: agents, evals and gates | verified for stated scope | none | 07, 13 |
| 67 | [Credit Policy Needle](../67-credit-policy-needle/) | check | Commercial and business banking | verified for stated scope | fixture | 14 |
| 68 | [KYB Packet Check](../68-kyb-packet-check/) | check | Commercial and business banking | verified for stated scope | fixture |  |
| 69 | [smb-faq-abstain (HalluGuard re-skin)](../69-smb-faq-abstain/) | check | Commercial and business banking | verified for stated scope | fixture |  |
| 70 | [FairLens CLI](../70-fairlens/) | check | Model risk and governance | verified for stated scope | none | 17 |
| 71 | [Tag Chargeback](../71-tag-chargeback/) | check | Cloud and cost | verified for stated scope | none | 07 |
| 72 | [⏳ scam-friction-sim (real-time payments)](../72-scam-friction-sim/) | check | Fraud, disputes and financial crime | verified for stated scope | none |  |
| 73 | [ISO 20022 Map Check](../73-iso20022-map-check/) | check | Payments | verified for stated scope | none |  |
| 74 | [report-trace](../74-report-trace/) | check | Data | verified for stated scope | none | 09 |
| 75 | [chargeback-packet (merchant dispute evidence)](../75-chargeback-packet/) | check | Commercial and business banking | verified for stated scope | none | 49 |
| 76 | [name-match-eval](../76-name-match-eval/) | check | Fraud, disputes and financial crime | verified for stated scope | none |  |
| 77 | [spread-extraction-eval (synthetic statements)](../77-spread-extraction-eval/) | check | Commercial and business banking | verified for stated scope | fixture |  |
