"""Terraform Plan Reviewer. The body finds what a cloud change would expose; the engine explains it and writes the fix."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project

guard = project(__file__, "plan_guard")
PLAN = json.loads(load(__file__, "example_plan.json"))


OPEN = re.compile(r"0\.0\.0\.0/0|::/0|public-read|protocol\s*=\s*\"HTTP\"|publicly_accessible\s*=\s*true|(encrypted|block_\w+|restrict_\w+)\s*=\s*false", re.I)


def keep(*types):
    return json.dumps(dict(PLAN, resource_changes=[r for r in PLAN["resource_changes"] if r["type"] in types]))


@app(__file__, emoji="🪟", name="Terraform Plan Reviewer", group="AI cost and cloud",
     line="Reads a Terraform plan before you apply it and explains what a stranger could reach afterwards",
     engine_does="Explains each risk as a consequence and writes the corrected setting",
     body_does="Finds the risks with fixed rules, and checks each fix names the right resource and does not repeat the open setting",
     system="You review cloud changes. For each finding say what someone on the internet could do, in one sentence that starts with 'A stranger could' and names the harm, not the fix. Then give the whole corrected resource block, starting with its resource line. Do not mention resources without a finding.",
     inputs={"plan": "terraform show -json output"},
     samples={"An open door and a public bucket": {"plan": keep("aws_security_group", "aws_s3_bucket")}, "Plain HTTP and an unknown database": {"plan": keep("aws_lb_listener", "aws_db_instance")}})
def run(x, engine, body):
    report = printed(guard.main, ["check", as_file(x.plan, "plan.json"), "--fail-on", "never"])
    found = re.findall(r"^\s*\[(\w+)\s*\] (PG\d+) \S+\s+(\S+): (.+)$", report, re.M)
    body.fact("Rules that fired", report)
    if not found:
        return body.release("Nothing to stop this plan", "No rule fired. The rules cover access, encryption and public exposure.")
    where = tuple(dict.fromkeys(f[2] for f in found))

    def test(a):
        for name, r in a.items():
            r["corrected_terraform"] = re.sub(r"```\w*\n?", "", r["corrected_terraform"]).strip()
            body.check("The risk in %s is explained" % name, re.match(r"(A stranger|Anyone|Someone)\b.*\b(could|can)\b", r["what_a_stranger_could_do"]) and len(r["what_a_stranger_could_do"].split()) >= 7, r["what_a_stranger_could_do"])
            fix = r["corrected_terraform"]
            still = None if re.search(r'type\s*=\s*"redirect"', fix) and "HTTPS" in fix else OPEN.search(fix)   # port 80 is fine when all it does is send people to HTTPS
            body.check("The fix for %s does not repeat an open setting" % name, not still, still.group(0) if still else fix)
            kind, label = name.split(".", 1)
            body.check("The fix is for %s" % name, re.search(r'resource\s+"%s"\s+"%s"' % (re.escape(kind), re.escape(label)), fix), fix)
    a = engine.until("Findings:\n" + "\n".join("%s: %s" % (f[2], f[3]) for f in found), {w: {"what_a_stranger_could_do": str, "corrected_terraform": str} for w in where}, test)
    text = ["%s: %s\n%s" % (name, r["what_a_stranger_could_do"], r["corrected_terraform"]) for name, r in a.items()]
    (body.hold if "BLOCK" in report or body.failed else body.release)("Do not apply. %d things to fix" % len(found) if "BLOCK" in report else "Review before you apply", "\n\n".join(text))
