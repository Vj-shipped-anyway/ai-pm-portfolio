"""Cloud Bill Detective. Nobody owns this line on the bill; the engine works out who probably does and the body tests the guess."""
import csv
import io
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, as_file, load, printed, project, rows

charge = project(__file__, "tag_chargeback")
DATA = Path(__file__).parent / "data"
BILL = load(__file__, "example_bill.csv")
CENTERS = {r["cost_center"]: r for r in rows(load(__file__, "cost_centers.csv"))}
ACCOUNTS = {r["account_id"]: r for r in rows(load(__file__, "accounts.csv"))}
OPEN = {c: "%s, %s" % (r["name"], r["owner_team"]) for c, r in CENTERS.items() if r["active"] == "true"}


def unowned(lines):
    out = io.StringIO()
    w = csv.DictWriter(out, lines[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(lines)
    report = printed(charge.main, ["report", as_file(out.getvalue(), "bill.csv"), "--policy", str(DATA / "policy.json"), "--cost-centers", str(DATA / "cost_centers.csv"), "--accounts", str(DATA / "accounts.csv")])
    return report.splitlines()[-1]


@app(__file__, emoji="🧾", name="Cloud Bill Detective", group="AI cost and cloud",
     line="Finds the likely owner of a cloud charge nobody claims, and drafts the question that confirms it",
     engine_does="Weighs the broken tags, the account name and a colleague's hint to name one owner",
     body_does="Allows only open cost centers, shows what the bill would look like and asks a person before any money moves",
     system="You trace unowned cloud costs. Weigh every clue. A closed or unknown cost center can never be the owner. A misspelt tag is a strong clue. If the clues do not point to one team, choose NOBODY_YET.",
     inputs={"resource": "Resource on the bill", "hint": "Anything people have said about it"},
     samples={"A misspelt tag": {"resource": "res-demo-10", "hint": "Nothing yet"},
              "The cost center has closed": {"resource": "res-demo-06", "hint": "The portal moved to the cards team, team-cards, when its old department closed in January."}})
def run(x, engine, body):
    lines = rows(BILL)
    mine = [l for l in lines if l["resource_id"] == x.resource.strip()]
    if not mine:
        return body.hold("Not on this bill", "Try res-demo-05, 06, 07, 08 or 10.")
    m, acct = mine[0], ACCOUNTS.get(mine[0]["account_id"], {})
    clues = ["%s, %s, $%s" % (m["service"], m["usage_type"], m["cost_usd"]), "tags: " + m["tags_json"], "account: %s, default cost center %s" % (acct.get("account_name", "unknown"), acct.get("default_cost_center") or "none"), "people say: " + x.hint]
    body.fact("Clues", clues)
    before = unowned(lines)
    asks = lambda a: (body.check("The question can be sent as it is", "?" in a["question_to_confirm"] and len(a["question_to_confirm"].split()) >= 6, a["question_to_confirm"]),
                      body.check("The question is about this charge", about(a["question_to_confirm"], "\n".join(clues), OPEN.get(a["owner"], ""))))
    a = engine.until("Clues:\n%s\n\nOpen cost centers:\n%s\n\nPick the owner. Then write the question you would send that team, naming the app and the amount." % ("\n".join(clues), "\n".join("%s %s" % kv for kv in OPEN.items())),
                   {"owner": tuple(OPEN) + ("NOBODY_YET",), "question_to_confirm": str}, asks)
    if body.failed:
        return body.hold("A person traces this one", clues)
    if a["owner"] == "NOBODY_YET":
        return body.hold("Owner still unknown", a["question_to_confirm"])
    names = [a["owner"].lower()] + re.findall(r"team-\w+", OPEN[a["owner"]].lower())
    proof = [c for c in clues[1:] if any(n in c.lower() for n in names)]
    body.check("A clue names that owner", proof, proof or "none does")
    if not proof:
        return body.hold("No clue names %s. A person traces this one" % OPEN[a["owner"]], clues)
    for l in mine:
        tags = {k: v for k, v in json.loads(l["tags_json"]).items() if k.lower().replace("-", "").replace("_", "") not in ("costcenter", "costcentre")}
        l["tags_json"] = json.dumps(dict(tags, **{"cost-center": a["owner"]}))
    body.fact("The bill before, and with this owner", [before, unowned(lines)])
    body.hold("Probably %s. Confirm before you move the charge" % OPEN[a["owner"]], ["Because: " + proof[0], "Ask: " + a["question_to_confirm"]])
