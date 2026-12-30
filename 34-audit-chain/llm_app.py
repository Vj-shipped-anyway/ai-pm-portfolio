"""Audit Trail Q&A. The body proves the log is intact first; only then does the engine answer from it."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, as_file, load, printed, project

chain = project(__file__, "audit_chain")
LOG = load(__file__, "example_log.jsonl")
END = json.loads(LOG.strip().splitlines()[-1])
ANCHOR = json.dumps({"version": 1, "seq": END["seq"], "hash": END["hash"]})


@app(__file__, emoji="⛓️", name="Audit Trail Q&A", group="Governance and audit",
     line="Answers an auditor's question from an agent's log, but only if nobody has altered the log",
     engine_does="Finds the events that answer the question and explains them",
     body_does="Checks the hash of every event before the engine starts, then checks each event it cites",
     system="You answer an auditor's questions from an agent's event log. Cite event numbers. If the log does not show it, say so.",
     inputs={"question": "Auditor's question", "log": "Event log (JSON lines)", "anchor": "Receipt for the last event, kept somewhere the agent cannot write"},
     samples={"Who approved the first case?": {"question": "Who approved case C0001, and what did the agent do straight after?", "log": LOG, "anchor": ANCHOR},
              "Same question, one event edited": {"question": "Who approved case C0001, and what did the agent do straight after?", "log": load(__file__, "example_log_edited.jsonl"), "anchor": ANCHOR}})
def run(x, engine, body):
    proof = printed(chain.main, ["verify", as_file(x.log, "log.jsonl"), "--anchor", as_file(x.anchor, "receipt.json")])
    if not body.check("The log is intact", "verdict: OK" in proof, proof.split("\n", 1)[-1]):
        return body.hold("The engine was not asked", "Somebody changed this log after it was written, so no answer from it can be trusted.")
    events = {e["seq"]: e for e in map(json.loads, x.log.strip().splitlines())}
    newer = max(events) - json.loads(x.anchor)["seq"]
    if newer > 0:
        body.fact("Not covered by the receipt", "The last %d events. If more were deleted after them, nobody would notice" % newer)
    lines = ["#%d %s %s %s by %s: %s" % (n, e["case_id"], e["step"] or "", e["kind"], e["actor"], ", ".join("%s=%s" % kv for kv in e["detail"].items())) for n, e in events.items()]

    def test(a):
        ids = set(a["event_numbers"])
        body.check("Every cited event exists", ids and ids <= set(events), ", ".join("#%d" % i for i in sorted(ids)))
        actors = {e["actor"] for e in events.values() if e["actor"] != "agent"}
        unnamed = [w for w in actors if w in a["answer"] and not any(events[i]["actor"] == w for i in ids if i in events)]
        body.check("The answer is about the cited events", about(a["answer"], "\n".join(lines), x.question), a["answer"])
        proof = "\n".join(ln for n, ln in zip(events, lines) if n in ids)
        loose = sorted({str(v) for e in events.values() for v in e["detail"].values() if len(str(v)) > 3 and str(v) in a["answer"] and str(v) not in proof})
        body.check("Every detail is from a cited event", not loose, loose)
        body.check("Every person named is in a cited event", not unnamed, unnamed)

    a = engine.until("Log:\n%s\n\nQuestion: %s\n\nAnswer in plain sentences and give the number of every event you used." % ("\n".join(lines), x.question), {"event_numbers": [int], "answer": str}, test)
    body.finish("Answer", a["answer"] + "\n\nFrom:\n" + "\n".join(lines[list(events).index(i)] for i in a["event_numbers"] if i in events), held="The auditor reads the log")
