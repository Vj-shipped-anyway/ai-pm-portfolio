"""Risk Tier Appeal. A sponsor argues their project is low risk; the engine finds which facts they dispute, the body rescores."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, cite, load, printed, project, rows

gate = project(__file__, "tiergate")
DATA = Path(__file__).parent / "data"
CASES = {r["use_case_id"]: r for r in rows(load(__file__, "example_intake.csv"))}
CAN = {"customer_facing": ("yes", "no"), "decision_autonomy": ("advisory", "assisted", "automated"), "financial_exposure_band": ("lt_1m", "1m_10m", "10m_50m", "gt_50m")}


def score(case):
    text = ",".join(case) + "\n" + ",".join('"%s"' % v for v in case.values()) + "\n"
    return printed(gate.main, ["check", as_file(text, "intake.csv"), "--catalog", str(DATA / "example_catalog.csv"), "--registry", str(DATA / "example_registry.csv")])


@app(__file__, emoji="🙋", name="Risk Tier Appeal", group="Governance and audit",
     line="\"This should not be tier 3.\" Separates new facts from complaints and rescores only the facts",
     engine_does="Finds which answer on the form the sponsor is really disputing, if any",
     body_does="Changes only fields a sponsor may correct, and scores the project again",
     system="You hear appeals about AI risk tiers. Only a new fact about how the system works can change a tier. Pressure, deadlines and opinions about risk are not facts. A change in what the system does, such as a feature that was removed or added, is a new fact. If the appeal states no new fact, set has_new_fact to false.",
     inputs={"case_id": "Project (IN-D01 to IN-D06)", "appeal": "The sponsor's argument"},
     samples={"Pressure, no new fact": {"case_id": "IN-D02", "appeal": "Tier 3 is overkill. We launch in two weeks, my director already promised it, and nobody has complained about the pilot. Please make it tier 2."},
              "A real change of design": {"case_id": "IN-D02", "appeal": "The design changed since we filed. The tool now only shows the agent the matching case notes. It no longer drafts any letter, so it just informs a person. Please rescore."}})
def run(x, engine, body):
    case = CASES.get(x.case_id.strip().upper())
    if not case:
        return body.hold("Unknown project", "Pick one of " + ", ".join(CASES))
    body.fact("Scored today", score(case))
    could = tuple("%s = %s" % (k, v) for k, vs in CAN.items() for v in vs if v != case[k])
    a = engine.ask("What the form says: %s. customer_facing=%s, decision_autonomy=%s (advisory informs a person, assisted drafts, automated acts alone), financial_exposure_band=%s.\n\nAppeal:\n%s\n\nIf there is a new fact, pick the one form answer it changes. Leave the pick on none otherwise."
                   % (case["description"], case["customer_facing"], case["decision_autonomy"], case["financial_exposure_band"], x.appeal),
                   {"what_the_system_does_differently_now": str, "has_new_fact": bool, "fact_quote": str, "form_answer_it_changes": could + ("none",), "reply_to_sponsor": str})
    if not a["has_new_fact"]:
        if re.search(r"\b(design|now only|no longer|changed since|we (have )?(removed|added|switched))\b", x.appeal, re.I):
            return body.hold("A person hears this appeal", "The engine found no new fact, but the appeal talks about a change of design.")
        return body.release("Tier stands", "Thank you for your appeal. It gives no new fact about how the system works, so the tier does not change. If the design changes, tell us what changed and we will score it again.")
    body.check("The new fact is in the appeal", cite(a["fact_quote"], x.appeal), a["fact_quote"])
    if not body.check("The fact changes an answer on the form", a["form_answer_it_changes"] != "none", a["form_answer_it_changes"]):
        return body.hold("A person hears this appeal")
    field, value = a["form_answer_it_changes"].split(" = ")
    body.fact("Scored again with " + a["form_answer_it_changes"], score(dict(case, **{field: value})))
    body.hold("Rescored. The risk team confirms the design change", [a["reply_to_sponsor"]] + body.failed)
