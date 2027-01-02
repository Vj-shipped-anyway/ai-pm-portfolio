<div align="center">

# LLM apps for banks, risk teams and real estate

**Ordinary code is the outer body. A language model is the engine. You can swap the engine.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/body-engine-dark.svg">
  <img alt="Your text goes into the body. The body looks up facts, asks the engine, checks the answer, and then releases it, marks what you should read, or holds it for a person." src="assets/body-engine-light.svg" width="100%">
</picture>

**[Watch the apps run](https://vj-shipped-anyway.github.io/ai-pm-portfolio/apps/)** · [How they are built](engine/README.md) · [The projects behind them](PORTFOLIO.md) · [The AI-native bank](https://vj-shipped-anyway.github.io/ai-pm-portfolio/explorer/)

[![Verify the projects](https://github.com/Vj-shipped-anyway/ai-pm-portfolio/actions/workflows/verify.yml/badge.svg)](https://github.com/Vj-shipped-anyway/ai-pm-portfolio/actions/workflows/verify.yml)

</div>

## Run one now

You need Python 3.9 or newer and a model. There is nothing else to install.

```bash
ollama pull qwen2.5:7b        # any local model works; get Ollama at ollama.com
git clone https://github.com/Vj-shipped-anyway/ai-pm-portfolio && cd ai-pm-portfolio
python3 run.py                # opens every app in your browser
```

One app in the terminal: `python3 run.py 36 --cli`. Another engine: `python3 run.py --engine claude`, with your own key. If nothing is connected, the apps say so. There is no pretend model.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/app-dark.png">
  <img alt="The Returned Payment Investigator. On the left, the case number. On the right, the result held for a person, with the engine's own words marked, and each step below it." src="assets/app-light.png" width="100%">
</picture>

A real run on a small local model. The underlined sentences are the model's own words. Code tested the figures in them, not the meaning, so you know where to look.

## Start with these six

| App | Give it | What the body will not let through |
| --- | --- | --- |
| 🏗️ [CRE Deal Screener](10-dealsentry-cre-underwriting/) | An investment memo | A "pursue" on a memo whose comparable sales cannot be found |
| 🔧 [Payment Repair Agent](36-payment-repair/) | A rejected cross-border payment | A guessed account number or name |
| 📖 [Credit Policy Navigator](67-credit-policy-needle/) | One applicant's question, in any words | An answer that misses the exception in another section |
| ✉️ [Decline Letter Writer](70-fairlens/) | An applicant number from the sample file | A letter when the real reason is the applicant's postcode |
| 🌩️ [Outage What-If](45-concentration-register/) | A cloud provider that fails | A fix that does not survive the same outage |
| 🥊 [Guardrail Stress Test](38-injection-pack/) | Your own prompt filter | Shipping a filter that a reworded attack walks past |

## All the apps

<!-- apps:start (written by tools/build_gallery.py) -->

### Lending (7)

- 📐 [**Fair Lending Explainer**](17-fairlens-credit-model-fairness/): Runs six fairness tests on a credit score and explains the result to a committee in one minute
- 📝 [**Credit Memo Writer**](51-memo-tieout/): Writes the financial section of a credit memo and ties every figure back to the spread
- 📖 [**Credit Policy Navigator**](67-credit-policy-needle/): Ask in your own words what one applicant can get. It finds the exception buried in another section
- ✉️ [**Decline Letter Writer**](70-fairlens/): Writes the letter that tells an applicant why they were declined, unless the reason is their postcode
- 🧮 [**Financial Statement Reader**](77-spread-extraction-eval/): Pulls an income statement out of plain text, whatever the borrower calls each line
- ✅ [**Disbursement Release Check**](expansion/ag05-stale-approval/): Reads an officer's approval to pay out a loan and refuses the payment if the loan record changed after the approval
- ✉️ [**Adverse Action Letter**](expansion/fs02-adverse-action/): Writes the reasons in a credit decline letter, one sentence per reason the decision gave, and holds any sentence that strays from its reason

### Commercial real estate (2)

- 🏬 [**Lease Reader**](03-leaseguard-cre-lease-verification/): Pulls the terms that move value out of a commercial lease, each with the sentence that proves it
- 🏗️ [**CRE Deal Screener**](10-dealsentry-cre-underwriting/): Reads an investment memo, rechecks its comps and cap rate, and says pursue, reprice or pass

### Customers and small business (6)

- 🏦 [**Bank Product Helper**](01-halluguard-bank-chatbot-safety/): Answers rate and fee questions from the bank's own price list, or hands you to a banker
- 👓 [**Second Reader**](08-oversightops-hitl-workflow/): Reads a new customer's file before seeing the first decision, so a rubber stamp gets caught
- 📈 [**Adoption Coach**](21-adoptionpulse-ai-enablement-funnel/): You bought the licences and usage is flat: finds where the team drops off and what to do on Monday
- 📞 [**Call Notes to Tasks**](63-call-notes-actions/): Turns a banker's call notes into follow-up tasks, each pinned to the sentence that promised it
- 🏢 [**Business Owner Finder**](68-kyb-packet-check/): Reads a new business customer's packet and names the people who own 25% or more
- 🛎️ [**Small Business Help Desk**](69-smb-faq-abstain/): Drafts replies to small business owners and sends only the ones a source can prove

### Payments and treasury (5)

- 🧭 [**Returned Payment Investigator**](27-agentkit-reference-agent-and-playbook/): Finds out why a payment bounced and proposes the fix, with a person holding the send button
- 💬 [**Pay by Chat**](30-payment-mandate-check/): Pays a bill from a chat message, but only inside the limits the customer signed
- 🔧 [**Payment Repair Agent**](36-payment-repair/): Works a rejected cross-border payment field by field and refuses to guess an account or a name
- ⚖️ [**Reconciliation Agent**](57-recon-agent/): Matches a bank line to the right book entries, even when a fee or a batch hides the match
- 🏷️ [**Payment Address Structurer**](73-iso20022-map-check/): Turns old free-form payment addresses into the structured fields ISO 20022 asks for

### Fraud and disputes (5)

- 🕵️ [**Suspicious Activity Writer**](41-narrative-trace/): Drafts the narrative of a suspicious activity report with every sentence tied to a transaction
- ⏱️ [**Dispute Intake**](49-dispute-clock/): Reads a customer's complaint, opens the dispute and starts every deadline
- 📵 [**Scam Call Interrupter**](72-scam-friction-sim/): Steps in when a customer is being talked into a payment, with a message that breaks the spell
- 📦 [**Chargeback Packet Builder**](75-chargeback-packet/): Reads a merchant's order files and builds the evidence packet, or says what is missing
- 🪪 [**Name Screening Analyst**](76-name-match-eval/): Works a watchlist hit: is this customer the listed person, or someone with a similar name?

### Agents and tools (14)

- 🚨 [**Runaway Agent Reporter**](05-agentwatch-agent-observability/): Finds what an agent did wrong from its call log and writes the handover to its owner
- 🪧 [**Tool Description Writer**](15-schemawatch-tool-schema-drift/): Writes the description an agent reads before it calls your tool, and tests it with a real call
- 🚑 [**AI Incident Triage**](19-incidentledger-ai-incident-response/): Reads a messy incident report, sets the severity by rule and tells you which clocks just started
- 🔑 [**Agent Access Desk**](23-scopekeeper-agent-permission-review/): Grants a new agent the few permissions its job needs, and questions the rest
- 🧯 [**Fallback Drill Writer**](25-killswitch-ai-fallback-drills/): Writes a surprise drill for the day your AI goes down, built from what went wrong last time
- 🔭 [**Automation Scout**](26-stepscout-task-mining-agent-candidates/): Reads how someone does their job and shows which steps an agent should take, and which it must not
- 🧬 [**Tool Call Migrator**](28-tool-schema-drift/): A tool changed under your agent: rewrites the old calls, or says which ones have no honest translation
- 👥 [**Shadow Mode Analyst**](33-shadow-score/): Answers "is this agent ready to go live?" from its record of working next to people
- 🔬 [**Agent Run Judge**](42-trajectory-eval/): Judges how an agent did the work, not only whether the final answer looks right
- 🔌 [**Agent Circuit Breaker**](43-agent-breaker/): Stops an agent that keeps failing, sends its work to people, and explains the outage
- 📟 [**Runbook Writer**](54-runbook-dryrun/): Turns "here is how I fix it" into a runbook that is safe to follow at 3 a.m.
- ✂️ [**Agent Permission Trimmer**](59-scopekeeper/): Takes back permissions an agent has not used, without breaking the job it does once a year
- 💥 [**Crash Restart Check**](expansion/ag01-crash-safe-wire/): Reads the alert from a payment worker that died mid-wire and replays that crash on a reference worker, to show whether a plain restart would pay twice
- 🧮 [**Exposure Booker**](expansion/ag06-shared-record/): Reads new facilities from several desks' credit memos and test-books them on a copy of one borrower's exposure record, to show none is lost

### Guardrails and security (10)

- 🛡️ [**Prompt Injection Guard**](06-promptshield-prompt-injection-defense/): Checks a message or document for hidden orders before your assistant reads it
- 🔐 [**Permission-Aware Search**](20-corpusgate-rag-entitlements/): Answers from company documents, using only the ones this person is allowed to open
- 🔦 [**Shadow AI Triage**](22-shadowscan-unsanctioned-ai-discovery/): Turns a line in the network log into a friendly note that points staff to the approved AI tool
- 🐤 [**Leak Hunter**](37-entitlement-canary/): Tries to get a search system to show one person another team's documents, before a real person does
- 🥊 [**Guardrail Stress Test**](38-injection-pack/): Finds the wording your prompt filter misses, before you ship the filter
- 📋 [**Prompt Change Reviewer**](52-prompt-diff-risk/): Reads an edit to a system prompt like a code reviewer and repairs the rule it weakened
- 🧪 [**Control Test Writer**](56-aigf-checks/): Turns a line in the risk register into ten live tests, and shows what your control really stops
- 🧹 [**Tool Permission Linter**](61-mcp-scope-lint/): Reads a tool server's manifest and finds permissions no tool needs
- 🗞️ [**Attack Report Writer**](62-atlas-case-study/): Turns an agent's trace into an incident report you can share outside the company
- 📎 [**Pasted-Document Reply**](expansion/rx08-instruction-hierarchy/): Answers a customer by quoting the lines of a pasted fee document that apply, and holds any document that is not a plain list of fees

### Evals and releases (11)

- 📉 [**Drift Diagnosis**](02-driftsentinel-model-drift-monitoring/): The overall numbers look fine, but one group of customers is being scored differently: finds it and why
- 🧑‍⚖️ [**Answer Grader**](04-evalforge-llm-eval-platform/): Grades a chatbot's answer against a written rubric, and says when its own grade should not be trusted
- 🔁 [**Model Swap Brief**](13-swapbrief-model-migration/): Should you move to the vendor's new model? Reads 600 simulated test answers and writes the decision on one page
- 🪡 [**Fine Print Tester**](14-policyneedle-long-context-fidelity/): Asks your model a policy question whose answer is changed by a footnote or a later amendment
- 🧷 [**Evidence-Backed Summary**](39-claims-check/): Writes the highlights of a test run, then refuses to publish any number the run did not print
- 🚦 [**Eval Failure Explainer**](40-eval-gate/): Your release was blocked by its test set: says what broke, in one pattern instead of thirty rows
- ↩️ [**Rollback Plan Writer**](47-swapbrief/): Writes the alerts that send traffic back to the old model, before the new one goes live
- 🤝 [**Data Contract Writer**](53-feature-contract/): Turns notes about a data feed into checks, and catches the day someone sends percent instead of a ratio
- 🌱 [**Test Data Planner**](58-plant/): Builds test data your filter has not seen: bad rows that hide well, and good rows that look guilty
- 🔬 [**Eval Gate Power Check**](expansion/ev04-probe-power/): Reads how a team gates a model release and says whether that many test questions can see the drop the team wants to catch
- 🔀 [**Metamorphic Answer Check**](expansion/ev13-metamorphic-rag/): Changes the passages in a way that must not change the answer, and shows by code whether the answer held (not whether it is right)

### AI cost and cloud (7)

- 🔀 [**Model Router**](07-inferencelens-inference-finops/): Sends each request to the cheapest model that can handle it, except where the topic is too serious to save on
- 💸 [**AI Benefit Claim Checker**](12-valueledger-ai-benefit-tracking/): "Our AI tool saves $2 million a year." Recomputes the claim and asks what the money was
- 🪟 [**Terraform Plan Reviewer**](46-plan-guard/): Reads a Terraform plan before you apply it and explains what a stranger could reach afterwards
- 🗜️ [**Prompt Shrinker**](64-cost-gate/): Cuts the words you pay for on every call, and shows where each rule went
- 🪂 [**Failover Drill Reader**](65-failover-scorecard/): "The failover test went well." Reads the write-up and says whether it proves anything
- 🌇 [**Model Retirement Planner**](66-deprecation-impact/): Your vendor is switching a model off: finds every system that breaks and writes the first ticket
- 🧾 [**Cloud Bill Detective**](71-tag-chargeback/): Finds the likely owner of a cloud charge nobody claims, and drafts the question that confirms it

### Governance and audit (17)

- 🏛️ [**Decision Explainer**](09-lineagelog-ai-decision-audit/): An examiner asks why the AI made one decision: rebuilds what it knew and says what was never recorded
- 🗂️ [**Use-Case Intake Interviewer**](11-tiergate-ai-usecase-intake/): Describe your AI idea in a sentence or two and get its risk tier and the paperwork it will need
- 🧩 [**Control Matcher**](16-controlmap-ai-obligation-crosswalk/): Finds the control that meets a regulatory duty, even when neither uses the other's words
- 🔎 [**Vendor Evidence Reader**](18-vendorlens-ai-vendor-due-diligence/): Your AI vendor answered yes to everything: finds which answers its own documents support
- 🚥 [**Steering Note Checker**](24-portfolioboard-ai-program-portfolio/): Compares what a program's status note says with what its evidence shows, before the steering meeting
- 📑 [**AI Contract Gap Finder**](29-tprm-gap-map/): Checks an AI vendor's contract for the five clauses that standard contracts leave out
- 📨 [**Email to Intake Ticket**](31-intake-tier-action/): Turns "quick question about an AI idea" into a complete intake ticket with the right risk label
- 🗳️ [**Change Record Filler**](32-evidence-gate/): Fills in the evidence record for an AI change from your notes, and blocks the merge if proof is missing
- ⛓️ [**Audit Trail Q&A**](34-audit-chain/): Answers an auditor's question from an agent's log, but only if nobody has altered the log
- 🙋 [**Risk Tier Appeal**](35-tiergate/): "This should not be tier 3." Separates new facts from complaints and rescores only the facts
- 📇 [**Inventory Record Builder**](44-inventory-check/): Builds the official record of an AI system from emails and notes, and leaves a gap where nobody knew
- 🌩️ [**Outage What-If**](45-concentration-register/): What goes dark if this cloud provider fails? Proposes one standby and shows how many services it would keep running
- 📜 [**Obligation Reader**](48-controlmap/): Paste a paragraph of a rule and see which duties you can already prove, and which you cannot
- 🧑‍💻 [**Review Desk Planner**](50-review-capacity/): How many people does it take to check the AI's work? Describe the desk and get a number you can defend
- 🥷 [**Model Challenger**](55-challenge-pack/): Reads a model's write-up like a sceptical validator and asks the questions its owner hopes nobody asks
- 🧱 [**Operating Review Writer**](60-ai-ops-operating-model/): "We are in production." Checks the evidence stage by stage and writes the honest status
- 🧵 [**Report Number Explainer**](74-report-trace/): Someone points at a number in a regulatory report and asks where it came from: answers from the source rows

<!-- apps:end -->

## What is inside one app

One short file, `llm_app.py`, in the project's own folder. This is the shape, with a call-notes app as the example ([the full one](63-call-notes-actions/llm_app.py) also checks dates and owners):

```python
def run(x, engine, body):
    a = engine.until("Notes:\n" + x.notes, {"tasks": [{"task": str, "quote": str}]},                # the engine answers in this shape
                     lambda a: [body.check("A task was found", a["tasks"])] +                       # the body tests it
                               [body.check("The notes say this", cite(t["quote"], x.notes)) for t in a["tasks"]])
    body.finish("Tasks ready", [t["task"] for t in a["tasks"]], held="Check the notes yourself")    # released, marked to read first, or held
```

If a check fails, most apps tell the engine why and give it one more try. If it still fails, a person decides. To add your own app, copy one and follow [the guide](engine/README.md).

## What is real here, and what is not

- **Real:** every run in the [gallery](https://vj-shipped-anyway.github.io/ai-pm-portfolio/apps/) is an unedited recording of a 7-billion-parameter open model (Qwen2.5-7B-Instruct, 4-bit) on an ordinary 4-core computer with no graphics card. The author read earlier runs and improved the prompts and checks, so these are the last runs, not the first. Answers that were still poor are left in.
- **Made up:** the customers, banks, payments and documents in the samples. One project can also fetch a public loan log.
- **Three endings.** *Released* means code proved the result without taking the engine's word, for example by running the outage again. Only 6 of the 154 recorded runs end this way. *Read first* means every check passed, but the result rests on what the engine understood or wrote, or on fixed rules that see only what they were written to see. Its own sentences are marked. Code can test a figure or a quote, not a meaning. *Held* means a person must decide.
- **Attacked:** three different AI models tried to get wrong answers through. The attacks that worked are now [a test](tools/attack_apps.py) that runs on every change. It covers what they found, not everything there is to find.
- **Not tried yet:** the Claude, GPT and Gemini connections follow the providers' documentation, but the author has not run them.
- **Not measured:** two samples per app show how it works. They do not show how often the engine is right. The [measured results](PORTFOLIO.md) belong to the project scripts, which use no language model.
- **Not advice:** nothing here is legal, credit or investment advice, and none of it has run in a bank.

[How AI was used to build this repository](catalog/AI_ASSISTANCE.md) · [Ten results that surprised me](SURPRISES.md) · [An operating model for AI in bank operations](OPERATING_MODEL.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

---

Built by **Vijay Saharan** · [LinkedIn](https://www.linkedin.com/in/vijaysaharan/) · [MIT licence](LICENSE)
