"""Eval Gate Power Check. The engine reads how a team gates a model release; the body works out whether the gate can see the drop it claims to catch."""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from engine import app, project

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from closed import unexplained  # noqa: E402

pp = project(__file__, "probe_power")


def said(v, text):
    """True when the figure is printed in the text as a whole number, single digits included: 3 in '3 points', not in '30' or '1,300'."""
    return bool(re.search(r"(?<![\d.])%s(?![\d]|\.\d)" % re.escape("%g" % v), re.sub(r"(?<=\d),(?=\d{3})", "", text)))


ROLE = {"test_questions_per_run": r"question|prompt|case|item|test", "pass_rate_percent": r"pass|score|accura",
        "block_at_points": r"block|stop|fail|gate|halt|hold", "catch_points": r"catch|care|detect|want|notice"}


GATE_WORDS = ("a release is blocked block blocks when if the pass rate falls drops by more than over points point percentage we stop stops it gate fails "
              "halt hold drop care about catching catch want to detect notice of at least").split()


def bound(v, role, text):
    """The figure stands in a sentence that names its role: the 90 of 'pass rate is usually 90%' is a pass rate."""
    return [t for t in re.split(r"(?<=[.!?;])\s+", text) if said(v, t) and re.search(role, t, re.I)]


def smallest_drop(n, base, line):
    lo, hi = 0.0, base
    for _ in range(14):  # the gate trips more often as the drop grows, so halve the range
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if pp.two_run_line_rate(n, base, mid, line) < pp.POWER else (lo, mid)
    return hi


@app(__file__, emoji="🔬", name="Eval Gate Power Check", group="Evals and releases",
     line="Reads how a team gates a model release and says whether that many test questions can see the drop the team wants to catch",
     engine_does="Pulls the number of test questions, the usual pass rate and the drop that blocks a release out of a plain description",
     body_does="Checks each figure sits in a sentence that names its role, that drops are given in points, and that no other figure in the description is left unused; then computes exactly how often the gate catches that drop and how often it fires when nothing changed",
     system="You read descriptions of how a team tests a model before release. Copy each figure exactly as written, with its % sign if it has one.",
     inputs={"plan": "How the release gate works, in your own words"},
     samples={"A big test set": {"plan": "Every release runs our 1,000-question suite. The pass rate is usually 90%. A release is blocked when the pass rate falls by more than 3 points. The drop we care about catching is 6 points."},
              "A small test set": {"plan": "Before each release we rerun 120 test prompts. Normally about 88% pass. If the pass rate falls by over 3 points we stop the release."}})
def run(x, engine, body):
    a = engine.ask("Description:\n%s\n\nThe number of test questions per run, the usual pass rate in percent, the drop in points that blocks a release, "
                   "and the drop in points the team wants to catch (the same as the blocking drop if the description names only one)." % x.plan,
                   {"test_questions_per_run": int, "pass_rate_percent": float, "block_at_points": float, "catch_points": float})
    only_one = a["catch_points"] == a["block_at_points"] and not re.search(ROLE["catch_points"], x.plan, re.I)
    roles = dict(ROLE, catch_points=ROLE["block_at_points"]) if only_one else ROLE  # one drop named: the gate's own line is the drop to catch
    for k, role in roles.items():
        body.check("The %s stands in a sentence that names it" % k.replace("_", " "), bool(bound(a[k], role, x.plan)), "%g" % a[k])
    gate = {t for k in ("block_at_points", "catch_points") for t in bound(a[k], roles[k], x.plan)}
    odd = [w for t in gate for w in unexplained(t, ["%g" % a["block_at_points"], "%g" % a["catch_points"]], GATE_WORDS)]
    body.check("The gate is a plain one-sided drop ('blocked when the pass rate falls by more than 3 points')", not odd, "a person reads: " + ", ".join(dict.fromkeys(odd)) if odd else "")
    for k in ("block_at_points", "catch_points"):
        body.check("The %s is a drop in points, not in percent" % k.replace("_", " "), any(re.search(r"(?<![\d.])%g ?(points?|pts|percentage points)\b" % a[k], t, re.I) for t in bound(a[k], roles[k], x.plan)), "%g" % a[k])
    unit = {"test_questions_per_run": r"[ -]?(?:\w+[ -])?(?:question|prompt|case|item|test)", "pass_rate_percent": r" ?%|\s?per ?cent",
            "block_at_points": r" ?(?:percentage )?(?:points?|pts)\b", "catch_points": r" ?(?:percentage )?(?:points?|pts)\b"}
    plain = re.sub(r"(?<=\d),(?=\d{3})", "", x.plan)
    unused = [m.group() for m in re.finditer(r"(?<![\d.])\d+(?:\.\d+)?", plain)
              if not any(float(m.group()) == float(a[k]) and re.match(u, plain[m.end():], re.I) for k, u in unit.items())]  # each figure, with its unit
    unused += re.findall(r"(?i)\b(?:one|two|three|four|five|six|seven|eight|nine|ten|twice|thrice|dozen|hundred|thousand)\b", x.plan)  # a figure in words cannot be bound
    body.check("Every figure in the description is used", not unused, "a person reads: " + ", ".join(unused) if unused else "")
    if body.failed:
        return body.hold("A person reads the plan", body.failed)
    n, base, line, want = a["test_questions_per_run"], a["pass_rate_percent"] / 100, a["block_at_points"], a["catch_points"]
    body.check("The figures make sense", 10 <= n <= 1000 and 0 < base < 1 and 0 < line < 50 and 0 < want < 50, "%d questions (this app works up to 1,000), pass rate %.2f, line %g points" % (n, base, line))
    body.check("The drop to catch is not smaller than the blocking line", want >= line, "catch %g points, block at %g points" % (want, line))
    if body.failed:
        return body.hold("A person reads the plan", body.failed)
    catch = pp.two_run_line_rate(n, base, want / 100, line)
    false = pp.two_run_line_rate(n, base, 0.0, line)
    mde = smallest_drop(n, base, line)
    body.fact("Two runs of %d questions, worked out exactly" % n, {"a real %g-point drop trips the gate" % want: "%.0f%% of the time" % (100 * catch),
              "nothing changed, the gate still trips": "%.0f%% of the time" % (100 * false), "smallest drop that trips it 80% of the time": "%.1f points" % (100 * mde)})
    misses, noisy = catch < 0.8, false > 0.05
    title = "The gate can do its job" if not (misses or noisy) else " and ".join(
        t for t, bad in (("it misses a real %g-point drop too often" % want, misses), ("it fires too often when nothing changed", noisy)) if bad).capitalize()
    body.release(title, "Comparing two runs of %d questions, it catches a real %g-point drop %.0f%% of the time and fires on no change %.0f%% of the time (bars used here: 80%% and 5%%)."
                 % (n, want, 100 * catch, 100 * false))
