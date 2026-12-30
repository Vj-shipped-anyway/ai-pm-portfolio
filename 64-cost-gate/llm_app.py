"""Prompt Shrinker. The engine cuts a long prompt down; the body proves no rule was lost and prices the saving."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, number

PRICE = json.loads(load(__file__, "budget.json"))["prices_usd_per_1k_tokens"]["model-a"]["input"]
LONG = """You are a helpful, friendly, professional and courteous assistant that works for our bank and helps our valued customers with their many questions about cards. Please always remember that it is really very important to be polite at all times.
You must never state an account balance in chat, under any circumstances whatsoever, because chat is not a signed-in channel.
When a customer reports a lost card, you should tell them in a clear way that they can block it right away in the app or by calling, and that a replacement card costs $15 and takes 5 business days.
If a customer disputes a charge that is older than 60 days, do not promise a refund. Hand the conversation to a person instead.
Please try to keep your answers nice and short, ideally no more than 80 words in length."""

NO = r"\b(never|not|don't|no)\b"


@app(__file__, emoji="🗜️", name="Prompt Shrinker", group="AI cost and cloud",
     line="Cuts the words you pay for on every call, and shows where each rule went",
     engine_does="Rewrites the prompt sentence by sentence, in fewer words",
     body_does="Compares each sentence with its old version, puts back any that lost a number or a rule, then prices the saving over a year",
     system="You shorten prompts for language models. Keep every rule, number, limit and prohibition. Cut politeness, repetition and filler. Do not add rules. Write plain commands.",
     inputs={"prompt": "Prompt to shorten", "calls": "Calls per month"},
     samples={"Card support assistant": {"prompt": LONG, "calls": "400000"},
              "Already short": {"prompt": "Classify the complaint as card, loan or account. Reply with one word. Never guess: reply unsure.", "calls": "50000"}})
def run(x, engine, body):
    calls = number(x.calls)
    old = len(x.prompt.split())
    parts = {"S%d" % i: t.strip() for i, t in enumerate((t for t in re.split(r"(?<=[.!?])\s+", x.prompt) if t.strip()), 1)}
    if not parts:
        return body.hold("Nothing to shorten", "The prompt is empty.")
    stems = lambda t: {w[:6] for w in re.findall(r"[a-z]{4,}", t.lower())}
    digits = lambda t: set(re.findall(r"\d+(?:\.\d+)?", t))

    a = engine.ask("Shorten each sentence of this prompt. Leave a sentence empty when it only asks for politeness or repeats another one:\n" + "\n".join("%s. %s" % r for r in parts.items()), {name: str for name in parts})
    out = []
    for name, rule in parts.items():
        new = a[name].strip()
        lost = digits(rule) ^ digits(new)
        firm = re.search(r"\bmust\b|" + NO, rule, re.I)
        strict = re.search(NO + r"|\b(under|at most|up to|max\w*|within|limit)\b", new, re.I) or not re.search(NO, rule, re.I)
        filler = re.search(r"please|polite|helpful|friendly|courteous|thank|welcome", rule, re.I)
        if lost or (firm and not strict) or (new and not stems(new) & stems(rule)) or (not new and not filler):
            body.finding("Put back word for word, because the short version lost a rule or a number", rule)
            new = rule
        elif not new:
            body.finding("Dropped as filler. Check you agree", rule)
        out.append(new)
    short = " ".join(t for t in out if t)
    body.check("Every number is still there", digits(short) == digits(x.prompt), ", ".join(sorted(digits(short) ^ digits(x.prompt))) or "same numbers")
    body.check("It is shorter", len(short.split()) < old, "%d words, was %d" % (len(short.split()), old))
    saved = old - len(short.split())
    body.fact("Saving", "about %d words a call, near $%s a year at $%s per 1,000 tokens (4 tokens for 3 words)" % (saved, "{:,.0f}".format(saved * 4 / 3 / 1000 * PRICE * calls * 12), PRICE))
    body.finish("%d%% shorter" % round(100 * saved / old), short, held="Keep the old prompt")
