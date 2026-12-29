<div align="center">

# LLM apps for banks, risk teams and real estate

**Ordinary code is the outer body. A language model is the engine. You can swap the engine.**

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/body-engine-dark.svg">
  <img alt="Your text goes into the body. The body looks up facts, asks the engine, checks the answer, and releases it or holds it for a person." src="assets/body-engine-light.svg" width="100%">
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

### Lending (4)

- 📐 [**Fair Lending Explainer**](17-fairlens-credit-model-fairness/): Runs six fairness tests on a credit score and explains the result to a committee in one minute
- 📝 [**Credit Memo Writer**](51-memo-tieout/): Writes the financial section of a credit memo and ties every figure back to the spread
- 📖 [**Credit Policy Navigator**](67-credit-policy-needle/): Ask in your own words what one applicant can get. It finds the exception buried in another section
- ✉️ [**Decline Letter Writer**](70-fairlens/): Writes the letter that tells an applicant why they were declined, unless the reason is their postcode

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

### Payments and treasury (3)

- 🧭 [**Returned Payment Investigator**](27-agentkit-reference-agent-and-playbook/): Finds out why a payment bounced and proposes the fix, with a person holding the send button
- 💬 [**Pay by Chat**](30-payment-mandate-check/): Pays a bill from a chat message, but only inside the limits the customer signed
- 🔧 [**Payment Repair Agent**](36-payment-repair/): Works a rejected cross-border payment field by field and refuses to guess an account or a name

### Agents and tools (7)

- 🚨 [**Runaway Agent Reporter**](05-agentwatch-agent-observability/): Finds what an agent did wrong from its call log and writes the handover to its owner
- 🪧 [**Tool Description Writer**](15-schemawatch-tool-schema-drift/): Writes the description an agent reads before it calls your tool, and tests it with a real call
- 🚑 [**AI Incident Triage**](19-incidentledger-ai-incident-response/): Reads a messy incident report, sets the severity by rule and tells you which clocks just started
- 🔑 [**Agent Access Desk**](23-scopekeeper-agent-permission-review/): Grants a new agent the few permissions its job needs, and questions the rest
- 🧯 [**Fallback Drill Writer**](25-killswitch-ai-fallback-drills/): Writes a surprise drill for the day your AI goes down, built from what went wrong last time
- 🔭 [**Automation Scout**](26-stepscout-task-mining-agent-candidates/): Reads how someone does their job and shows which steps an agent should take, and which it must not
- 🧬 [**Tool Call Migrator**](28-tool-schema-drift/): A tool changed under your agent: rewrites the old calls, or says which ones have no honest translation

### Guardrails and security (4)

- 🛡️ [**Prompt Injection Guard**](06-promptshield-prompt-injection-defense/): Checks a message or document for hidden orders before your assistant reads it
- 🔐 [**Permission-Aware Search**](20-corpusgate-rag-entitlements/): Answers from company documents, using only the ones this person is allowed to open
- 🔦 [**Shadow AI Triage**](22-shadowscan-unsanctioned-ai-discovery/): Turns a line in the network log into a friendly note that points staff to the approved AI tool
- 🥊 [**Guardrail Stress Test**](38-injection-pack/): Finds the wording your prompt filter misses, before you ship the filter

### Evals and releases (4)

- 📉 [**Drift Diagnosis**](02-driftsentinel-model-drift-monitoring/): The overall numbers look fine, but one group of customers is being scored differently: finds it and why
- 🧑‍⚖️ [**Answer Grader**](04-evalforge-llm-eval-platform/): Grades a chatbot's answer against a written rubric, and says when its own grade should not be trusted
- 🔁 [**Model Swap Brief**](13-swapbrief-model-migration/): Should you move to the vendor's new model? Reads 600 simulated test answers and writes the decision on one page
- 🪡 [**Fine Print Tester**](14-policyneedle-long-context-fidelity/): Asks your model a policy question whose answer is changed by a footnote or a later amendment

### AI cost and cloud (2)

- 🔀 [**Model Router**](07-inferencelens-inference-finops/): Sends each request to the cheapest model that can handle it, except where the topic is too serious to save on
- 💸 [**AI Benefit Claim Checker**](12-valueledger-ai-benefit-tracking/): "Our AI tool saves $2 million a year." Recomputes the claim and asks what the money was

### Governance and audit (8)

- 🏛️ [**Decision Explainer**](09-lineagelog-ai-decision-audit/): An examiner asks why the AI made one decision: rebuilds what it knew and says what was never recorded
- 🗂️ [**Use-Case Intake Interviewer**](11-tiergate-ai-usecase-intake/): Describe your AI idea in a sentence or two and get its risk tier and the paperwork it will need
- 🧩 [**Control Matcher**](16-controlmap-ai-obligation-crosswalk/): Finds the control that meets a regulatory duty, even when neither uses the other's words
- 🔎 [**Vendor Evidence Reader**](18-vendorlens-ai-vendor-due-diligence/): Your AI vendor answered yes to everything: finds which answers its own documents support
- 🚥 [**Steering Note Checker**](24-portfolioboard-ai-program-portfolio/): Compares what a program's status note says with what its evidence shows, before the steering meeting
- 📑 [**AI Contract Gap Finder**](29-tprm-gap-map/): Checks an AI vendor's contract for the five clauses that standard contracts leave out
- 📨 [**Email to Intake Ticket**](31-intake-tier-action/): Turns "quick question about an AI idea" into a complete intake ticket with the right risk label
- 🌩️ [**Outage What-If**](45-concentration-register/): What goes dark if this cloud provider fails? Proposes one standby and shows how many services it would keep running

<!-- apps:end -->

## What is inside one app

One short file, `llm_app.py`, in the project's own folder. This is the shape, with a call-notes app as the example ([the full one](63-call-notes-actions/llm_app.py) also checks dates and owners):

```python
def run(x, engine, body):
    a = engine.until("Notes:\n" + x.notes, {"tasks": [{"task": str, "quote": str}]},                # the engine answers in this shape
                     lambda a: [body.check("A task was found", a["tasks"])] +                       # the body tests it
                               [body.check("The notes say this", cite(t["quote"], x.notes)) for t in a["tasks"]])
    body.finish("Tasks ready", [t["task"] for t in a["tasks"]], held="Check the notes yourself")    # released, or held for a person
```

If a check fails, most apps tell the engine why and give it one more try. If it still fails, a person decides. To add your own app, copy one and follow [the guide](engine/README.md).

## What is real here, and what is not

- **Real:** every run in the [gallery](https://vj-shipped-anyway.github.io/ai-pm-portfolio/apps/) is an unedited recording of a 7-billion-parameter open model (Qwen2.5-7B-Instruct, 4-bit) on an ordinary 4-core computer with no graphics card. The author read earlier runs and improved the prompts and checks, so these are the last runs, not the first. Answers that were still poor are left in.
- **Made up:** the customers, banks, payments and documents in the samples. One project can also fetch a public loan log.
- **What "released" means:** the decision passed every check that code can make. Sentences in the engine's own words are marked, because code can test a figure or a quote but not a meaning. Read those before you use them.
- **Not tried yet:** the Claude, GPT and Gemini connections follow the providers' documentation, but the author has not run them.
- **Not measured:** two samples per app show how it works. They do not show how often the engine is right. The [measured results](PORTFOLIO.md) belong to the project scripts, which use no language model.
- **Not advice:** nothing here is legal, credit or investment advice, and none of it has run in a bank.

[How AI was used to build this repository](catalog/AI_ASSISTANCE.md) · [Ten results that surprised me](SURPRISES.md) · [An operating model for AI in bank operations](OPERATING_MODEL.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

---

Built by **Vijay Saharan** · [LinkedIn](https://www.linkedin.com/in/vijaysaharan/) · [MIT licence](LICENSE)
