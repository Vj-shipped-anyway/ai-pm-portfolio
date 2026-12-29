"""Agent Access Desk. The engine turns a job description into permissions; the body refuses anything broader."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, rows

CATALOG = {r["scope"]: r for r in rows(load(__file__, "scope_catalog.csv"))}
SPECIFIC = [s for s, r in CATALOG.items() if r["kind"] == "specific"]
RISK = {"money_movement": "moves money", "external_message": "writes to people outside the bank"}


def words(text):
    """The first letters of each longer word, so that "transactions" meets "transaction"."""
    return {w[:6] for w in re.findall(r"[a-z]{4,}", text.lower())} - {"that", "with", "this", "need", "needs", "agent"}


@app(__file__, emoji="🔑", name="Agent Access Desk", group="Agents and tools",
     line="Grants a new agent the few permissions its job needs, and questions the rest",
     engine_does="Reads the job in plain words and picks the exact permissions it takes",
     body_does="Knows every permission and its risk, spells out what a wildcard really covers, and sends risky ones to a person",
     system="You decide which permissions an AI agent needs for its job. Pick the fewest that work. If the job does not say it, the agent does not need it.",
     inputs={"job": "What the agent will do", "asked_for": "Permissions the team asked for (comma separated)"},
     samples={"Asked for everything": {"job": "Tells customers where their payment is. It looks up the payment and the case, then writes a draft email that a person sends.", "asked_for": "payments:*, cases:read, messages:*"},
              "Asked for the right things": {"job": "Reads a customer's transactions and opens a dispute case.", "asked_for": "accounts:read_transactions, cases:create"}})
def run(x, engine, body):
    asked = [s.strip() for s in x.asked_for.split(",") if s.strip()]
    covers = {a: {s for s in SPECIFIC if s == a or (a.endswith("*") and s.startswith(a[:-1]))} for a in asked}
    unknown = [a for a, found in covers.items() if not found]
    if unknown or not asked:
        return body.hold("Not in the permission catalog", ", ".join(unknown) or "Name at least one permission.")
    reach = set().union(*covers.values())
    body.fact("The request reaches %d permissions" % len(reach), ", ".join(sorted(reach)))
    def test(a):
        body.check("Each reason is in the job description", all(words(n["because"]) & words(x.job) for n in a["needed"]), "; ".join(n["because"] for n in a["needed"]))
        body.check("Every action in the job has a permission", len(a["needed"]) >= len(a["every_action_in_the_job"]), "%d actions, %d permissions" % (len(a["every_action_in_the_job"]), len(a["needed"])))
    a = engine.until("Job: %s\n\nPermissions to choose from:\n%s\n\nFirst list every action in the job, one by one. Then pick the permission each action needs, and quote the part of the job that needs it."
                   % (x.job, "\n".join(sorted(reach))), {"every_action_in_the_job": [str], "needed": [{"permission": tuple(sorted(reach)), "because": str}]}, test)
    needed = {n["permission"]: n["because"] for n in a["needed"]}
    if not needed:
        return body.hold("Nothing to grant", "The engine found no permission this job needs. Describe the job in more detail.")
    if body.failed:
        return body.hold("A person reads this request")
    extra = sorted(reach - set(needed))
    if extra:
        body.finding("%d permissions the job does not need" % len(extra), ", ".join(extra))
    risky = ["%s %s" % (s, RISK.get(CATALOG[s]["impact"], "needs a person's approval")) for s in needed if CATALOG[s]["needs_human_approval"] == "yes"]
    if risky:
        body.finding("Needs a person's approval", risky)
    grant = "Grant:\n" + "\n".join("%s, because %s" % n for n in needed.items())
    if risky:
        return body.hold("A person must approve the risky ones", grant)
    if extra:
        return body.release("Granted, but smaller than the request", grant)
    body.release("Granted as asked", grant)
