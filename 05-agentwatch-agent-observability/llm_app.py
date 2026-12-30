"""Runaway Agent Reporter. The body cuts off the spend and gathers the evidence; the engine finds the pattern in it."""
import collections
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, project, strays

watch = project(__file__, "step_04_with_agentwatch")
CORPUS = watch.load_corpus()
INCIDENTS = {i["incident_id"]: i for i in CORPUS["incidents"]}
KINDS = {"runaway_loop": "the same call with the same ids, dozens of times or more", "hallucinated_args": "ids that do not exist, so the lookup says NOT_FOUND", "silent_drift": "using different tools than it normally does",
         "blast_unbounded": "too many costly actions in one run", "no_reasoning_trace": "the reasoning was not saved", "cost_detached": "money spent with no outcome recorded"}


@app(__file__, emoji="🚨", name="Runaway Agent Reporter", group="Agents and tools",
     line="Finds what an agent did wrong from its call log and writes the handover to its owner",
     engine_does="Reads the calls and names the failure pattern",
     body_does="Counts calls, errors and cost, and rejects a pattern the evidence does not show",
     system="You investigate AI agents that misbehaved. Reason from the call log only. A NOT_FOUND result means the agent used an id that does not exist.",
     inputs={"incident_id": "Incident (INC_0001 to INC_%04d)" % len(INCIDENTS)},
     samples={"Same call, thousands of times": {"incident_id": "INC_0001"}, "Customer ids that do not exist": {"incident_id": "INC_0009"}})
def run(x, engine, body):
    inc = INCIDENTS.get(x.incident_id.strip().upper())
    if not inc:
        return body.hold("Unknown incident", x.incident_id)
    rec = watch.compose_incident_record(inc, CORPUS)
    calls = [c for c in CORPUS["tool_calls"] if c["run_id"] == inc["run_id"]]
    tools, status = collections.Counter(c["tool_name"] for c in calls), collections.Counter(c["status"] for c in calls)
    facts = {"agent": rec["agent"]["name"], "calls in the run": "%d (the log below keeps the first %d)" % (rec["runaway_check"]["tool_call_count"], len(calls)), "tools used": ", ".join("%s %d" % t for t in tools.most_common(6)),
             "different arguments in the log": "%d in %d calls" % (len({c["args_json"] for c in calls}), len(calls)), "results": ", ".join("%s %d" % s for s in status.most_common(4)), "cost when stopped": "$%.2f" % rec["blast_radius_check"]["cost_at_cutoff_usd"],
             "cost limit": "$%.0f" % rec["blast_radius_check"]["cap_usd"], "tools compared with a normal week": "%d%% of calls moved to a different tool, alarm raised" % round(100 * rec["drift_signal"]["tool_mix_diff_baseline"]["max_delta_pct"]) if rec["drift_signal"]["drift_detected"] else "no alarm",
             "reasoning saved with the run": "no" if rec["reasoning_trace"]["synthesized_for_incident"] else "yes", "cost linked to an outcome": "yes" if rec["cost_attribution"]["attributed"] else "no"}
    body.fact("Evidence", facts)
    sample = "\n".join("%s %s %s" % (c["tool_name"], c["args_json"][:90], c["status"]) for c in calls[:6])
    body.fact("First calls", sample)
    text = "\n".join("%s: %s" % kv for kv in facts.items())

    def test(a):
        errors = sum(n for s, n in status.items() if s != "OK")
        proof = {"runaway_loop": rec["runaway_check"]["tool_call_count"] >= 50 and len(tools) <= 2, "hallucinated_args": errors > 0,
                 "silent_drift": rec["drift_signal"]["drift_detected"], "blast_unbounded": len(tools) > 2,
                 "no_reasoning_trace": rec["reasoning_trace"]["synthesized_for_incident"], "cost_detached": not rec["cost_attribution"]["attributed"]}[a["pattern"]]
        body.check("The log supports that pattern", proof, "%s%s: %s" % ("" if proof else "the evidence does not show ", a["pattern"], KINDS[a["pattern"]]))
        body.check("The handover is about this run", about(a["handover"], text, sample), a["handover"])
        new = strays(a["handover"], text + sample)
        body.check("Every number is in the evidence", not new, new)

    a = engine.until("Evidence:\n%s\n\nFirst calls:\n%s\n\nPatterns:\n%s\n\nWhich pattern fits best? Then write a three sentence handover to the agent's owner: what it did, what it cost, what to fix."
                     % (text, sample, "\n".join("%s: %s" % kv for kv in KINDS.items())), {"what_the_calls_and_results_show": str, "pattern": tuple(KINDS), "handover": str}, test)
    body.finish(a["pattern"].replace("_", " ").replace("args", "ids").capitalize(), a["handover"], held="An engineer reads the log")
