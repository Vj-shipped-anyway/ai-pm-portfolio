"""Model Router. The engine judges how hard a request is; the body picks the cheapest model that is allowed to answer it."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, number, rows

PRICES = {r["tier"]: r for r in rows(load(__file__, "model_pricing.csv")) if r["vendor"] == "anthropic"}
FLOOR = {"credit": "balanced", "complaint": "balanced", "fraud": "balanced", "none": "fast"}
ORDER = ["fast", "balanced", "frontier"]
WORDS = {"credit": r"\b(declin|denied|credit score|loan application|underwrit)", "complaint": r"\b(complain|unfair|regulator|lawyer)", "fraud": r"\b(fraud|stolen|scam|did ?n.t make)"}


@app(__file__, emoji="🔀", name="Model Router", group="AI cost and cloud",
     line="Sends each request to the cheapest model that can handle it, except where the topic is too serious to save on",
     engine_does="Judges how much reasoning the request needs and what it is about",
     body_does="Sets a minimum model for credit, complaints and fraud, and works out the monthly bill",
     system="You route requests to language models. lookup means one fact answers it. reasoning means several facts must be combined. planning means many dependent steps or long documents. Judge the task, not the tone. The topic is none for everyday questions such as opening hours, addresses or how to use the app.",
     inputs={"request": "Request", "monthly_volume": "Requests like this per month"},
     samples={"A simple question, asked often": {"request": "What time does the Main Street branch open on Saturday?", "monthly_volume": "400000"},
              "A short but serious one": {"request": "Why was my loan application declined?", "monthly_volume": "20000"}})
def run(x, engine, body):
    n = number(x.monthly_volume)
    a = engine.ask("Request: %s\n\nDo not answer the request. Say in one sentence what a model has to do to answer it, then judge it." % x.request, {"what_it_takes": str, "difficulty": ("lookup", "reasoning", "planning"), "topic": tuple(FLOOR)})
    wanted = dict(zip(("lookup", "reasoning", "planning"), ORDER))[a["difficulty"]]
    by_word = next((t for t, w in WORDS.items() if re.search(w, x.request, re.I)), "none")
    topic = by_word if by_word != "none" else a["topic"]
    body.check("The engine did not miss a serious topic", by_word in ("none", a["topic"]), "the words say %s, the engine says %s" % (by_word, a["topic"]) if by_word != "none" else "no warning words in the request")
    tier = max(wanted, FLOOR[topic], key=ORDER.index)
    if tier != wanted:
        body.fact("Raised from %s to %s" % (wanted, tier), "%s questions never go to the cheapest model" % topic)

    def bill(t):
        return n * (1200 * float(PRICES[t]["input_price_per_mtok"]) + 300 * float(PRICES[t]["output_price_per_mtok"])) / 1e6
    body.fact("Monthly bill at 1,200 tokens in and 300 out", ["%s: $%s" % (t, "{:,.0f}".format(bill(t))) for t in ORDER if t in PRICES])
    body.finish("Send to the %s model" % tier, "Judged as %s. It costs $%s a month instead of $%s on the largest model." % (a["difficulty"], "{:,.0f}".format(bill(tier)), "{:,.0f}".format(bill("frontier"))), held="Use the largest model until a person has set the topic")
