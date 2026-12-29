"""Outage What-If. The body works out what one provider's outage takes down; the engine proposes a fix and the body tests it."""
import csv
import io
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import about, app, as_file, load, printed, project, rows

reg = project(__file__, "concentration_register")
SERVICES, DEPS = load(__file__, "example_services.csv"), load(__file__, "example_deps.csv")


def report(services):
    out = io.StringIO()
    w = csv.DictWriter(out, services[0].keys(), lineterminator="\n")
    w.writeheader()
    w.writerows(services)
    return printed(reg.main, ["check", as_file(out.getvalue(), "services.csv"), "--deps", as_file(DEPS, "deps.csv")])


def falls_with(sid):
    """Every service that stops when this one stops, following hard dependencies all the way."""
    out, todo = set(), [sid]
    while todo:
        one = todo.pop()
        new = {d["service_id"] for d in rows(DEPS) if d["kind"] == "hard" and d["depends_on"] == one} - out
        out |= new
        todo += new
    return out


def lost(text, provider):
    line = next((l for l in text.splitlines() if l.split()[:1] == ["P:" + provider]), "")
    return line.strip()


@app(__file__, emoji="🌩️", name="Outage What-If", group="Governance and audit",
     line="What goes dark if this cloud provider fails? Proposes one standby and shows how many services it would keep running",
     engine_does="Picks the one service whose standby would protect the most others, and says where to put it",
     body_does="Follows every dependency through an outage, then runs the same outage with the fix in place",
     system="You plan resilience for a bank's systems. Prefer fixing the shared service many others depend on. The standby must be with a different provider than the primary.",
     inputs={"provider": "Provider that fails (CP-1, CP-2 or CP-3)"},
     samples={"The provider behind sign-in fails": {"provider": "CP-2"}, "The card provider fails": {"provider": "CP-1"}})
def run(x, engine, body):
    services, p = rows(SERVICES), x.provider.strip().upper()
    homes = sorted({(s["provider"], s["region"]) for s in services if s["provider"]})
    if p not in {h[0] for h in homes}:
        return body.hold("Unknown provider", "Pick CP-1, CP-2 or CP-3.")
    before = lost(report(services), p)
    body.fact("If %s fails today: direct view, then with dependencies" % p, before)
    down = [s for s in services if s["provider"] == p and s["resilience"] == "single"]
    if not down:
        return body.release("Nothing to add", "Every service on %s already has a standby." % p)
    def test(a):
        where = a["standby"].split("/")
        fixed = [dict(s, resilience="active_active", standby_provider=where[0], standby_region=where[1]) if s["service_id"] == a["service_id"] else s for s in services]
        after = lost(report(fixed), p)
        body.fact("The same outage with a standby for %s in %s" % (a["service_id"], a["standby"]), after)
        body.check("The reason is about these services", about(a["why"], [s["name"] for s in services], "service provider depend standby region fail outage"), a["why"])
        body.check("The fix changes the outcome", after != before, "a standby for %s protects nothing that others depend on" % a["service_id"] if after == before else "")
        body.check("Losses are now under the limit", "OVER" not in after, after)
    a = engine.until("Services on %s with no standby:\n%s\n\nProviders and regions in use: %s"
                   % (p, "\n".join("%s %s, %s. Services that fail with it: %s" % (s["service_id"], s["name"], s["criticality"], ", ".join(sorted(falls_with(s["service_id"]))) or "none") for s in down), ", ".join("%s/%s" % h for h in homes)),
                   {"service_id": tuple(s["service_id"] for s in down), "standby": tuple("%s/%s" % h for h in homes if h[0] != p), "why": str}, test)
    body.finish("Add one standby: %s in %s" % (a["service_id"], a["standby"]), a["why"], held="That standby is not enough")
