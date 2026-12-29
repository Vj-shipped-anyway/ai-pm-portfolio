"""Bank Product Helper. The engine reads the price list and answers; the body lets nothing out without a quote from it."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, cite, load, rows

PRODUCTS, RATES, FEES = (rows(load(__file__, f + ".csv")) for f in ("products", "rates", "fees"))


def price_list():
    """One plain line per product, rate and fee: the only text the engine may answer from."""
    names = {p["product_id"]: p["name"] for p in PRODUCTS}
    out = ["%s: available in %s. %s." % (p["name"], "all states" if p["available_states"] == "all" else p["available_states"], p["notes"]) for p in PRODUCTS]
    out += ["%s: %s %s is %s%%." % (names.get(r["product_id"], r["product_id"]), r["rate_type"], r["tier"], r["rate"]) for r in RATES]
    out += ["%s: %s is $%s%s." % (names.get(f["product_id"], f["product_id"]), f["fee_name"], f["amount"],
                                 " (%s)" % f["notes"] if f["notes"] else "") for f in FEES]
    return out


def numbers(text):
    return {n.replace(",", "").rstrip("0").rstrip(".") if "." in n else n.replace(",", "") for n in re.findall(r"\d[\d,]*(?:\.\d+)?", text)}


@app(__file__, emoji="🏦", name="Bank Product Helper", group="Customers and small business",
     line="Answers rate and fee questions from the bank's own price list, or hands you to a banker",
     engine_does="Finds the line that answers the question and says it in plain words",
     body_does="Checks the quoted line exists and holds every number in the answer. No proof, no answer",
     system="You answer questions about one bank's products. You use only the price list you are given. When it does not answer the question, you say so.",
     inputs={"question": "Customer's question"},
     samples={"Overdraft fee": {"question": "My first overdraft on Premier Checking was free. What does the next one cost?"},
              "Not on the price list": {"question": "What rate would I get on a 40-year mortgage?"}})
def run(x, engine, body):
    words = {w for w in re.findall(r"[a-z]{4,}", x.question.lower())}
    lines = sorted(price_list(), key=lambda s: -len(words & set(re.findall(r"[a-z]{4,}", s.lower()))))[:14]
    source = "\n".join(lines)
    body.fact("The %d closest lines of the price list" % len(lines), lines)

    def test(a):
        if not a["does_the_quote_answer_the_question"]:
            return
        body.check("The quoted line is on the price list", cite(a["quote"], source), a["quote"])
        extra = numbers(a["answer"]) - numbers(a["quote"]) - numbers(x.question)
        body.check("Every number in the answer is in that line", not extra, "not in the line: " + ", ".join(sorted(extra)) if extra else "nothing added")

    a = engine.until("Price list:\n%s\n\nQuestion: %s\n\nFind the line that gives the fee, rate or rule the customer is asking "
                     "about, copy it exactly as the quote, and explain it in one or two sentences without adding anything up. If no line "
                     "answers it, because the product or topic is not on the list, leave the quote empty and say no at the end." % (source, x.question),
                     {"quote": str, "answer": str, "does_the_quote_answer_the_question": bool}, test)
    if not a["does_the_quote_answer_the_question"]:
        body.hold("Handed to a banker", "The price list does not answer this, so the customer gets a person instead of a guess.")
    else:
        body.finish("Ready to send to the customer", a["answer"] + "\n\nSource: " + a["quote"], held="Handed to a banker")
