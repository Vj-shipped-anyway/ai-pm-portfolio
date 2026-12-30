"""Small Business Help Desk. The engine drafts a reply; the project's answer gate decides if it may be sent."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

gate = project(__file__, "smb_faq_abstain")
KB = gate.load_kb(str(Path(__file__).parent / "data" / "kb.csv"))


@app(__file__, emoji="🛎️", name="Small Business Help Desk", group="Customers and small business",
     line="Drafts replies to small business owners and sends only the ones a source can prove",
     engine_does="Turns a dense product passage into a short, friendly reply",
     body_does="Finds the passage, then checks every number, yes or no, and state against it. Advice always goes to a banker",
     system="You write replies for a bank's small business help desk. Two sentences at most. Use only the passage you are given.",
     inputs={"question": "Owner's question"},
     samples={"Waiving a monthly fee": {"question": "How do I get the monthly fee waived on Business Checking Plus?"},
              "Asking for advice": {"question": "Should I take out a line of credit or use my savings to buy a truck?"}})
def run(x, engine, body):
    ranked = gate.retrieve(x.question, KB)
    score, fact = ranked[0]
    body.fact("Closest passage: %s (covers %.0f%% of the question)" % (fact.product, 100 * score), fact.text)

    def test(d):
        r = gate.evaluate(x.question, d["reply"], KB)
        body.check("The answer gate serves this reply", r["decision"] == "SERVE", r["detail"])

    d = engine.until("Passage about %s:\n%s\n\nOwner asks: %s\n\nWrite the reply. If the passage does not answer it, say a banker will call back."
                     % (fact.product, fact.text, x.question), {"reply": str}, test)
    body.finish("Reply ready to send", d["reply"], held="A banker calls back")
