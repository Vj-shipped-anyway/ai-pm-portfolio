"""Shadow AI Triage. The body finds the traffic; the engine works out what it is and writes a note people will act on."""
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project

scan = project(__file__, "step_04_with_shadowscan")
DATA = scan.load_all()
ITEMS = {i["domain"]: i for i in scan.analyze(DATA)["items"]}


@app(__file__, emoji="🔦", name="Shadow AI Triage", group="Guardrails and security",
     line="Turns a line in the network log into a friendly note that points staff to the approved AI tool",
     engine_does="Judges from the paths and sizes whether this is really an AI tool, and writes the note to the team",
     body_does="Counts sessions and bytes from the logs and names the approved alternative. The engine cannot order a block",
     system="You help a bank's security team with unapproved AI tools. You are practical and never accuse anyone.",
     inputs={"domain": "Web address seen in the logs"},
     samples={"A chat tool nobody approved": {"domain": "quickai-u03.example"}, "Looks like AI, may be file storage": {"domain": "filevault-f01.example"}})
def run(x, engine, body):
    item = ITEMS.get(x.domain.strip().lower())
    if not item:
        return body.hold("Not in the scan", "This address was not flagged in the sample logs. Try quickai-u03.example.")
    paths = collections.Counter(s["path"] for s in scan.visible_sessions(DATA) if s["domain"] == item["domain"] and s["src"] == "proxy")
    dept, tool = DATA["depts"][item["owner"]]["name"], scan.alternative(DATA, item["category"])
    facts = {"sessions": item["sessions"], "people": item["users"], "sent out": "%.1f MB" % item["mb_out"], "most used by": dept, "how it was flagged": item["evidence"],
             "listed as": item["category"] or "no category in the feed", "approved tool for that job": tool or "none"}
    body.fact("From the logs", facts)
    body.fact("Most used pages", dict(paths.most_common(6)))
    a = engine.ask("Address: %s\n%s\nMost used pages: %s\n\nIs this an AI tool, or ordinary software such as file storage or reports? Then write a three sentence note to %s: "
                   "what we saw, why it matters for client data, and what to use instead (only the approved tool above, or ask security if there is none)."
                   % (item["domain"], "\n".join("%s: %s" % kv for kv in facts.items()), ", ".join("%s (%d)" % p for p in paths.most_common(6)), dept),
                   {"what_it_is": ("AI tool", "ordinary software", "cannot tell"), "why": str, "note": str})
    if a["what_it_is"] != "AI tool":
        return body.hold("The rules say AI, the engine disagrees. A person decides", a["why"])
    names = [c["tool"] for c in DATA["catalog"] if c["tool"].split(" ", 1)[1].lower() in a["note"].lower()]
    body.check("The note recommends the approved tool and no other" if tool else "The note sends them to security", all(n == tool for n in names) and (names if tool else "security" in a["note"].lower()), names or "no approved tool named")
    body.finish("Note ready to send", a["note"], held="Security rewrites the note")
