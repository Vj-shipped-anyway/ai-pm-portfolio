"""Agent Permission Trimmer. The body finds permissions nobody used; the engine spots the ones that are only seasonal."""
import re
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
     body_does="Compares 90 days of calls with every grant and confirms none of those calls would be refused. A cut needs both the engine and a word match to agree that no work uses it",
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
    jobs = [j.strip() for j in re.split(r"(?<=[.!?])\s+", x.jobs) if j.strip()]
    said = {i: tuple(j for j in jobs if i.split()[0] in j) for i in ids}
    unknown = [i for i in ids if not said[i]]
    if unknown:
        return body.hold("Say what every agent does", ["No job description for " + i for i in unknown])
    a = engine.ask("Agents: %s\n\nUnused for 90 days:\n%s\n\nFor each permission: is there work in that agent's job that uses it, even once a year? If yes, name that work in the words of the job. If no, write none."
                   % (x.jobs, "\n".join(ids)), {i: {"work_that_uses_it": str, "how_often": ("every day", "month end", "quarter end", "year end", "never")} for i in ids})
    keep, cut = [], []
    for i, d in a.items():
        job, need = " ".join(said[i]), d["work_that_uses_it"]
        words = [w for w in re.split(r"[:_\W]+", i.split()[1].lower()) if len(w) > 3]
        shared = [w for w in words if re.search(r"\b%s" % re.escape(w.rstrip("s")), job, re.I)]
        named = d["how_often"] != "never" or not re.match(r"\W*(none|no|nothing)\b", need, re.I)   # an empty or unclear answer keeps the permission
        body.fact(i, "job words that match it: %s. The engine says: %s" % (", ".join(shared) or "none", need))
        if named or shared:   # either signal is enough to stop a cut; it takes both to allow one
            keep.append("ASK FIRST: %s. The job says: %s" % (i, job))
        else:
            cut.append("REMOVE: %s. Unused for 90 days, and neither the engine nor a word match found work that needs it." % i)
    body.check("None of the last 90 days of calls would be refused", not res["denied_after"], "%d calls. These are the calls that chose the cuts, so this does not test the future" % len(calls))
    text = "\n".join(keep + cut)
    if keep and not body.failed:
        return body.hold("%d to remove, %d to ask the owner about" % (len(cut), len(keep)), text)
    body.finish("%d permissions to remove" % len(cut), text, held="The access team decides")
