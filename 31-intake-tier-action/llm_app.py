"""Email to Intake Ticket. The engine turns a rambling email into the intake form; the body parses it, corrects it and labels it."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, printed, project

intake = project(__file__, "intake_tier_action")
DATA = Path(__file__).parent / "data"
ORDER = [("Use case summary", str), ("Sponsor unit", str), ("Dataset name", str), ("Customer-facing", ("yes", "no", "unsure")),
         ("Decision autonomy", ("advisory", "assisted", "automated")), ("Data class", ("public", "internal", "confidential", "restricted")),
         ("Vendor model", ("none", "self_hosted", "vendor_api")), ("Regulatory scope", ("none", "privacy", "aml", "udaap", "fair_lending")),
         ("Financial exposure band", ("lt_1m", "1m_10m", "10m_50m", "gt_50m")), ("Declared tier", int)]


@app(__file__, emoji="📨", name="Email to Intake Ticket", group="Governance and audit",
     line="Turns \"quick question about an AI idea\" into a complete intake ticket with the right risk label",
     engine_does="Finds the ten answers the form needs in an ordinary email",
     body_does="Fills the form, corrects the data class from the catalog and recomputes the risk tier",
     system="You fill a bank's AI intake form from an email. advisory informs a person, assisted drafts for a person, automated acts alone. If the email does not say whether customers see it, answer unsure. Copy the dataset name exactly. Declared tier is the tier the sender believes it is, 1 to 4; use 1 if they do not say.",
     inputs={"email": "The email"},
     samples={"An idea sent on a Friday": {"email": "Hi! Quick one before the weekend. Cards Operations would like the model we host ourselves to draft replies to dispute letters. An agent reads every draft before it goes out. It works off d_card_disputes, which is just internal stuff I think. Maybe 4 million a year in disputes. Probably tier 2? Thanks, Joss"},
              "A bigger ask": {"email": "Retail Lending wants a vendor's API to approve small personal loans on its own, using d_credit_bureau_pulls. About 20 million a year. Customers get the answer on screen. We would call it tier 2."}})
def run(x, engine, body):
    a = engine.ask("Email:\n" + x.email, dict({k.lower().replace(" ", "_").replace("-", "_"): v for k, v in ORDER}, sentence_that_shows_who_decides=tuple(s.strip() for s in re.split(r"(?<=[.!?])\s+", x.email) if s.strip())))
    form = "\n\n".join("### %s\n\n%s" % (k, a[k.lower().replace(" ", "_").replace("-", "_")]) for k, _ in ORDER) + "\n"
    body.check("The dataset is the one in the email", a["dataset_name"].strip() and a["dataset_name"].strip() in x.email, a["dataset_name"])
    level = a["decision_autonomy"]
    proof = {"advisory": r"inform|only|answer|suggest|advis|show", "assisted": r"review|approv|reads|sends|sign|check|edit|draft", "automated": r"on its own|itself|without|automatic|alone|directly"}.get(level, r"$^")
    body.check("The autonomy level fits the sender's own words", re.search(proof, a["sentence_that_shows_who_decides"], re.I), "%s, from: %s" % (level, a["sentence_that_shows_who_decides"]))
    report = printed(intake.main, ["check", as_file(form, "issue.md"), "--catalog", str(DATA / "catalog.csv")])
    body.fact("Checked by rule", report)
    done = body.check("The form is complete", "decision: TIERED" in report)
    body.finish("Ticket ready", form.replace("### ", "").replace("\n\n", "\n"), held="Ask the sender" if not done else "Check the ticket")
