"""Use-Case Intake Interviewer. The engine fills the intake form from a plain description; the body scores the risk tier."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project, rows

gate = project(__file__, "step_04_with_tiergate")
CATALOG = {r["dataset_name"]: r["catalog_class"] for r in rows(load(__file__, "data_catalog.csv"))}
NEEDS = rows(load(__file__, "evidence_checklist.csv"))
FIELDS = {"customer_facing": ("yes", "no", "unsure"), "decision_autonomy": tuple(gate.PTS_AUTONOMY), "data_class": tuple(gate.CLASS_ORDER),
          "vendor_model": tuple(gate.VENDOR_ORDER), "regulatory_scope": tuple(gate.PTS_REG), "financial_exposure_band": tuple(gate.PTS_EXPOSURE)}


@app(__file__, emoji="🗂️", name="Use-Case Intake Interviewer", group="Governance and audit",
     line="Describe your AI idea in a sentence or two and get its risk tier and the paperwork it will need",
     engine_does="Fills the intake form from plain words and asks about anything you left out",
     body_does="Looks up the data's real class, scores the tier and lists the evidence for it",
     system="You interview people at a bank about their AI idea and fill in the intake form. advisory means it only informs a person. assisted means it drafts and a person acts. automated means it acts alone. regulatory_scope: udaap for complaints and disputes, fair_lending for credit decisions, aml for money laundering, privacy for personal data only, none when no customer is involved. financial_exposure_band is the money at stake in a year: $3 million is 1m_10m, and no money at stake is lt_1m. When something important is left out, add a question about it. Never ask what the text already says.",
     inputs={"idea": "Your idea", "dataset": "Data it uses (name in the catalog)"},
     samples={"Draft dispute replies": {"idea": "We want a vendor's model to read card dispute letters and draft the reply. An agent reviews and sends it. About 3 million dollars of disputes a year.", "dataset": "d_card_authorisations"},
              "Branch hours assistant": {"idea": "A small assistant for our own staff that answers what time each branch opens. It runs on our servers and only gives information.", "dataset": "d_public_rate_sheets"}})
def run(x, engine, body):
    if x.dataset.strip() not in CATALOG:
        return body.hold("Unknown data", "%s is not in the data catalog. Ask the data steward to register it first." % x.dataset)
    said = tuple(s.strip() for s in re.split(r"(?<=[.!?])\s+", x.idea) if s.strip())

    def test(a):
        proof = {"advisory": r"inform|only|answer|suggest|advis|show", "assisted": r"review|approv|sends|sign|check|edit|decide", "automated": r"without|itself|automatic|alone|on its own|no (human|person|one)|directly"}[a["decision_autonomy"]]
        body.check("The autonomy level fits the person's own words", re.search(proof, a["sentence_that_shows_who_decides"], re.I),
                   "%s, from: %s" % (a["decision_autonomy"], a["sentence_that_shows_who_decides"]))
    a = engine.until("The idea:\n%s" % x.idea, dict(FIELDS, sentence_that_shows_who_decides=said, questions_to_ask=[str]), test)
    form = dict({k: a[k] for k in FIELDS}, dataset_name=x.dataset.strip(), use_case_id="NEW", title="", description=x.idea, self_declared_tier=1)
    r = gate.recompute(form, CATALOG, {})
    for flag in (f for f in r["flags"] if "declared tier" not in f["reason"]):
        body.fact("Corrected", flag["reason"])
    body.fact("Risk score", "%s points, tier %s of 4" % (r["score"], r["tier"]))
    body.finish("Tier %s" % r["tier"], ["Bring: " + n["evidence_item"] for n in NEEDS if int(n["tier"]) == int(r["tier"])] + ["Answer: " + q for q in a["questions_to_ask"]], held="Ask the sponsor again")
