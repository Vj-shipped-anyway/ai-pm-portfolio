"""Agent Permission Trimmer. The body finds permissions nobody used; the engine spots the ones that are only seasonal."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, project

scope = project(__file__, "scopekeeper")
D = Path(__file__).parent / "data"
GROUPS, AGENTS = scope.load_catalog(str(D / "example_catalog.csv")), scope.load_agents(str(D / "example_agents.csv"))
GRANTS, CALLS = load(__file__, "example_grants.csv"), load(__file__, "example_calls.csv")


@app(__file__, emoji="✂️", name="Agent Permission Trimmer", group="Agents and tools",
     line="Takes back permissions an agent has not used, without breaking the job it does once a year",
     engine_does="Reads what the agent is for and flags unused permissions it may still need at quarter end or year end",
     body_does="Compares 90 days of calls with every grant and confirms none of those calls would be refused. The engine can delay a cut but never add access",
     system="You review unused permissions of a bank's AI agents. Suggest keeping one only when the agent's job clearly needs it on a schedule that 90 days could miss.",
     inputs={"jobs": "What each agent does", "grants": "Permissions granted (CSV)"},
     samples={"One agent closes the books": {"jobs": "EX-01 answers balance questions. EX-02 pays approved bills. EX-03 tracks late payments and posts the year-end correction to the ledger.", "grants": GRANTS},
              "No seasonal work": {"jobs": "EX-01 answers balance questions. EX-02 pays approved bills. EX-03 tracks late payments every day.", "grants": GRANTS}})
def run(x, engine, body):
    grants, calls = scope.load_grants(as_file(x.grants, "grants.csv")), scope.load_calls(str(D / "example_calls.csv"))
    res = scope.analyze(grants, calls, GROUPS, AGENTS)
    cuts = [p for p in res["grants"] if p["action"] == "remove"]
    body.fact("Not used in 90 days", ["%s %s" % (p["agent_id"], p["scope"]) for p in cuts])
    ids = tuple("%s %s" % (p["agent_id"], p["scope"]) for p in cuts)
    a = engine.until("Agents: %s\n\nUnused for 90 days:\n%s\n\nFor each one: REMOVE, or ASK FIRST if the job description names work on a longer schedule that needs it. Then say in one full sentence what in the job needs it, or that nothing in the job does."
                   % (x.jobs, "\n".join(ids)), {i: {"decision": ("REMOVE", "ASK FIRST"), "why": str} for i in ids},
                     lambda a: [body.check("There is a reason for " + i, len(d["why"].split()) >= 5, d["why"]) for i, d in a.items()])
    seen = {i: dict(d, permission=i) for i, d in a.items()}
    body.check("None of the last 90 days of calls would be refused", not res["denied_after"], "%d calls. These are the calls that chose the cuts, so this does not test the future" % len(calls))
    wait = [d for d in seen.values() if d["decision"] == "ASK FIRST"]
    text = "\n".join("%s: %s. %s" % (d["decision"], d["permission"], d["why"]) for d in seen.values())
    if wait and not body.failed:
        return body.hold("%d to remove, %d to ask the owner about" % (len(seen) - len(wait), len(wait)), text)
    body.finish("%d permissions to remove" % len(seen), text, held="The access team decides")
