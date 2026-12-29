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

## Start with these six

| App | Give it | What the body will not let through |
| --- | --- | --- |
| 🏗️ [CRE Deal Screener](10-dealsentry-cre-underwriting/) | An investment memo | A "pursue" on a memo whose comparable sales cannot be found |
| 🔧 [Payment Repair Agent](36-payment-repair/) | A rejected cross-border payment | A guessed account number or name |
| 📖 [Credit Policy Navigator](67-credit-policy-needle/) | One applicant's question | An answer that misses the exception in another section |
| ✉️ [Decline Letter Writer](70-fairlens/) | A declined application | A letter when the real reason is the applicant's postcode |
| 🌩️ [Outage What-If](45-concentration-register/) | A cloud provider that fails | A fix that does not survive the same outage |
| 🥊 [Guardrail Stress Test](38-injection-pack/) | Your own prompt filter | Shipping a filter that a reworded attack walks past |

## All the apps

<!-- apps:start (written by tools/build_gallery.py) -->

### Lending (1)

- 📖 [**Credit Policy Navigator**](67-credit-policy-needle/): Answers a policy question for one applicant, including the exception buried in another section

### Commercial real estate (1)

- 🏬 [**Lease Reader**](03-leaseguard-cre-lease-verification/): Pulls the terms that move value out of a commercial lease, each with the sentence that proves it

### Customers and small business (4)

- 🏦 [**Bank Product Helper**](01-halluguard-bank-chatbot-safety/): Answers rate and fee questions from the bank's own price list, or hands you to a banker
- 👓 [**Second Reader**](08-oversightops-hitl-workflow/): Reads a new customer's file before seeing the first decision, so a rubber stamp gets caught
- 🏢 [**Business Owner Finder**](68-kyb-packet-check/): Reads a new business customer's packet and names the people who own 25% or more
- 🛎️ [**Small Business Help Desk**](69-smb-faq-abstain/): Drafts replies to small business owners and sends only the ones a source can prove

### Payments and treasury (0)


### Fraud and disputes (0)


### Agents and tools (1)

- 🚨 [**Runaway Agent Reporter**](05-agentwatch-agent-observability/): Finds what an agent did wrong from its call log and writes the handover to its owner

### Guardrails and security (1)

- 🛡️ [**Prompt Injection Guard**](06-promptshield-prompt-injection-defense/): Checks a message or document for hidden orders before your assistant reads it

### Evals and releases (1)

- 🧑‍⚖️ [**Answer Grader**](04-evalforge-llm-eval-platform/): Grades a chatbot's answer against a written rubric, and says when its own grade should not be trusted

### AI cost and cloud (0)


### Governance and audit (0)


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

- **Real:** every run in the [gallery](https://vj-shipped-anyway.github.io/ai-pm-portfolio/apps/) is an unedited recording of a 7-billion-parameter open model (Qwen2.5-7B-Instruct, 4-bit) on an ordinary 4-core computer with no graphics card. Bad answers are left in.
- **Made up:** the customers, banks, payments and documents in the samples. One project can also fetch a public loan log.
- **Not tried yet:** the Claude, GPT and Gemini connections follow the providers' documentation, but the author has not run them.
- **Not measured:** two samples per app show how it works. They do not show how often the engine is right. The [measured results](PORTFOLIO.md) belong to the project scripts, which use no language model.
- **Not advice:** nothing here is legal, credit or investment advice, and none of it has run in a bank.

[How AI was used to build this repository](catalog/AI_ASSISTANCE.md) · [Ten results that surprised me](SURPRISES.md) · [An operating model for AI in bank operations](OPERATING_MODEL.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md)

---

Built by **Vijay Saharan** · [LinkedIn](https://www.linkedin.com/in/vijaysaharan/) · [MIT licence](LICENSE)
