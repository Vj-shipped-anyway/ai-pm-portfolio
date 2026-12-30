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
     system="You fill a bank's AI intake form from an email. advisory informs a person, assisted drafts for a person, automated acts alone. If a customer sees the result, customer-facing is yes; if the email does not say, answer unsure. Personal credit data is restricted. 1m_10m means 1 to 10 million a year and 10m_50m means 10 to 50 million. For the sentence that shows who decides, pick the one that says what the AI does or what a person does with its answer. vendor_model is self_hosted when the bank runs the model itself, vendor_api when a supplier runs it, none when no model is mentioned. Declared tier is the tier the sender believes it is, 1 to 4; use 1 if they do not say.",
     inputs={"email": "The email"},
     samples={"An idea sent on a Friday": {"email": "Hi! Quick one before the weekend. Cards Operations would like the model we host ourselves to draft replies to dispute letters. An agent reads every draft before it goes out. It works off d_card_disputes, which is just internal stuff I think. Maybe 4 million a year in disputes. Probably tier 2? Thanks, Joss"},
              "A bigger ask": {"email": "Retail Lending wants a vendor's API to approve small personal loans on its own, using d_credit_bureau_pulls. About 20 million a year. Customers get the answer on screen. We would call it tier 2."}})
def run(x, engine, body):
    said = tuple(s.strip() for s in re.split(r"(?<=[.!?])\s+", x.email) if s.strip())
    named = tuple(dict.fromkeys(re.findall(r"\b[a-z]+(?:_[a-z0-9]+)+\b", x.email))) + ("not named",)   # anything written_like_this
    shape = {k.lower().replace(" ", "_").replace("-", "_"): v for k, v in ORDER}

    def test(a):
        body.check("The dataset is named in the email", a["dataset_name"] != "not named", a["dataset_name"])
        level = a["decision_autonomy"]
        proof = {"advisory": r"inform|only|answer|suggest|advis|show", "assisted": r"review|approv|reads|sends|sign|check|edit|draft", "automated": r"on its own|itself|without|automatic|alone|directly"}[level]
        body.check("The autonomy level fits the sender's own words", re.search(proof, a["sentence_that_shows_who_decides"], re.I), "%s, from: %s" % (level, a["sentence_that_shows_who_decides"]))
        hint = "self_hosted" if re.search(r"host(ed)? (it )?ourselves|self.hosted|in.house", x.email, re.I) else "vendor_api" if re.search(r"\bvendor|\bAPI\b", x.email) else a["vendor_model"]
        body.check("Who runs the model matches the email", a["vendor_model"] == hint, "%s, the email points to %s" % (a["vendor_model"], hint))

        lending = re.search(r"\bloans?\b|credit (decision|line|limit)|lend", x.email, re.I)
        body.check("Lending falls under fair lending rules", not lending or a["regulatory_scope"] == "fair_lending", "%s, the email says %s" % (a["regulatory_scope"], lending.group(0) if lending else "nothing about lending"))

    a = engine.until("Email:\n" + x.email, dict(shape, dataset_name=named, sentence_that_shows_who_decides=said), test)
    form = "\n\n".join("### %s\n\n%s" % (k, a[k.lower().replace(" ", "_").replace("-", "_")]) for k, _ in ORDER) + "\n"
    report = printed(intake.main, ["check", as_file(form, "issue.md"), "--catalog", str(DATA / "catalog.csv")])
    body.fact("Checked by rule", report)
    done = body.check("The form is complete", "decision: TIERED" in report)
    for label, found in (("Data class", re.search(r"; using (\w+)", report)), ("Declared tier", re.search(r"recomputed tier (\d)", report))):
        if found:   # the rule's value wins, and the ticket says so
            said = a[label.lower().replace(" ", "_")]
            if str(said) != found.group(1):
                form = form.replace("### %s\n\n%s" % (label, said), "### %s\n\n%s (corrected by rule, the email suggested %s)" % (label, found.group(1), said))
    body.finish("Ticket ready", form.replace("### ", "").replace("\n\n", "\n"), held="Ask the sender" if not done else "Check the ticket")
