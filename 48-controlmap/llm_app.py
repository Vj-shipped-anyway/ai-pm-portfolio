"""Obligation Reader. The engine splits a paragraph of regulation into duties; the body finds the control and evidence for each."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, cite, load, printed, project, rows

cmap = project(__file__, "controlmap")
CONTROLS, TERMS = load(__file__, "example_controls.csv"), load(__file__, "example_terms.csv")
THEMES = tuple(dict.fromkeys(r["theme"] for r in rows(TERMS))) + ("something else",)
USES = ("credit_decision", "fraud_scoring", "customer_chat", "internal_copilot", "doc_summary")


@app(__file__, emoji="📜", name="Obligation Reader", group="Governance and audit",
     line="Paste a paragraph of a rule and see which duties you can already prove, and which you cannot",
     engine_does="Splits the text into separate duties and names the theme of each",
     body_does="Matches each duty to an active control with fresh evidence, and flags the gaps",
     system="You read regulation. One duty is one thing someone must do. Quote the words that create it. Do not add duties the text does not state. Choose 'something else' when no theme fits.",
     inputs={"text": "Rule text", "use": "Your use of AI (credit_decision, fraud_scoring, customer_chat, internal_copilot or doc_summary)"},
     samples={"Two duties for credit models": {"text": "A bank should keep an inventory entry with a named owner for each AI system used in credit decisions. It should watch the system's performance after release and act when results drift.", "use": "credit_decision"},
              "People and incidents": {"text": "Customers must be able to have an automated answer reviewed by a trained person. The institution shall maintain a written plan to respond to failures.", "use": "customer_chat"}})
def run(x, engine, body):
    if x.use.strip() not in USES:
        return body.hold("Unknown use", "Pick one of " + ", ".join(USES))
    def test(a):
        body.check("At least one duty was found", bool(a["duties"]))
        for d in a["duties"]:
            body.check("The rule says this", cite(d["quote"], x.text), d["quote"])
    a = engine.until("Rule text:\n" + x.text, {"duties": [{"quote": str, "duty": str, "theme": THEMES}]},
                     test)
    if not a["duties"]:
        return body.hold("No duty found in this text", "Read it yourself before you rely on that.")
    table = "obligation_id,theme,statement,applies_to\n" + "".join('D-%d,%s,"%s",%s\n' % (i, d["theme"], d["duty"].replace('"', "'").replace("\n", " "), x.use.strip()) for i, d in enumerate(a["duties"], 1))
    report = printed(cmap.main, ["check", as_file(table, "obligations.csv"), as_file(CONTROLS, "controls.csv"), "--terms", as_file(TERMS, "terms.csv"), "--as-of", "2026-06-30", "--fail-on", "never"])
    body.fact("Matched against the control library", report)
    gaps = [l for l in report.splitlines() if l.startswith("D-") and "COVERED " not in l.replace("UNCOVERED", "GAP")]
    for l in gaps:
        body.check(l.split()[0] + " can be proved today", False, " ".join(l.split()[1:]))
    body.finish("Every duty can be proved", [d["duty"] for d in a["duties"]], held="%d of %d duties cannot be proved yet" % (len(gaps), len(a["duties"])) if gaps else "Check the duties against the rule")
