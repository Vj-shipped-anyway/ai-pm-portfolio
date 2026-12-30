"""Prompt Shrinker. The engine cuts a long prompt down; the body proves no rule was lost and prices the saving."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, load, number

PRICE = json.loads(load(__file__, "budget.json"))["prices_usd_per_1k_tokens"]["model-a"]["input"]
LONG = """You are a helpful, friendly, professional and courteous assistant that works for our bank and helps our valued customers with their many questions about cards. Please always remember that it is really very important to be polite at all times.
You must never state an account balance in chat, under any circumstances whatsoever, because chat is not a signed-in channel.
When a customer reports a lost card, you should tell them in a clear way that they can block it right away in the app or by calling, and that a replacement card costs $15 and takes 5 business days.
If a customer disputes a charge that is older than 60 days, do not promise a refund. Hand the conversation to a person instead.
Please try to keep your answers nice and short, ideally no more than 80 words in length."""

NO = r"\b(never|not|don't|no)\b"


@app(__file__, emoji="🗜️", name="Prompt Shrinker", group="AI cost and cloud",
     line="Cuts the words you pay for on every call, and shows where each rule went",
     engine_does="Rewrites the prompt shorter and lists each rule it kept",
     body_does="Checks that every number survived and every must and never still says so, then prices the saving over a year",
     system="You shorten prompts for language models. Keep every rule, number, limit and prohibition. Cut politeness, repetition and filler. Do not add rules. Every number in the old prompt must appear in the short one. Write plain commands.",
     inputs={"prompt": "Prompt to shorten", "calls": "Calls per month"},
     samples={"Card support assistant": {"prompt": LONG, "calls": "400000"},
              "Already short": {"prompt": "Classify the complaint as card, loan or account. Reply with one word. Never guess: reply unsure.", "calls": "50000"}})
def run(x, engine, body):
    calls = number(x.calls)
    old = len(x.prompt.split())
    firm = {"R%d" % i: s for i, s in enumerate((s.strip() for s in re.split(r"(?<=[.!?])\s+", x.prompt) if re.search(r"\bmust\b|" + NO, s, re.I)), 1)}

    def test(a):
        new = a["short_prompt"]
        before, after = (set(re.findall(r"\d+(?:\.\d+)?", p)) for p in (x.prompt, new))
        body.check("Every number survived", before <= after, ", ".join(sorted(before - after)))
        body.check("No new number appeared", after <= before, ", ".join(sorted(after - before)))
        now = a["firm_rules"]
        for name, rule in firm.items():
            words = now.get(name, "")
            same = {w for w in re.findall(r"[a-z]{5,}", rule.lower())} & set(re.findall(r"[a-z]{5,}", words.lower()))
            strict = re.search(NO + r"|\b(under|at most|up to|max\w*|within|limit)\b", words, re.I) or not re.search(NO, rule, re.I)
            body.check("Rule kept: " + rule, cite(words, new) and strict and same, words or "missing")
        body.check("It is shorter", len(new.split()) < old, "%d words, was %d" % (len(new.split()), old))
    a = engine.until("Shorten this prompt:\n%s\n\nThese rules are firm. After you write the short prompt, copy the words in it that keep each one:\n%s" % (x.prompt, "\n".join("%s %s" % r for r in firm.items())),
                     {"short_prompt": str, "firm_rules": {r: str for r in firm} or {"none": str}}, test)
    saved = old - len(a["short_prompt"].split())
    body.fact("Saving", "about %d words a call, near $%s a year at $%s per 1,000 tokens (4 tokens for 3 words)" % (saved, "{:,.0f}".format(saved * 4 / 3 / 1000 * PRICE * calls * 12), PRICE))
    body.finish("%d%% shorter" % round(100 * saved / old), a["short_prompt"], held="Keep the old prompt")
