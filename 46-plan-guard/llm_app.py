"""Terraform Plan Reviewer. The body finds what a cloud change would expose; the engine explains it and writes the fix."""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, as_file, load, printed, project

guard = project(__file__, "plan_guard")
PLAN = json.loads(load(__file__, "example_plan.json"))


KNOWN = {"aws_security_group", "aws_security_group_rule", "aws_vpc_security_group_ingress_rule", "aws_s3_bucket", "aws_s3_bucket_acl", "aws_s3_bucket_public_access_block",
         "aws_s3_bucket_policy", "aws_ebs_volume", "aws_db_instance", "aws_efs_file_system", "aws_lb_listener", "aws_alb_listener"}   # what the rules can read
FOUND = re.compile(r"^\s*\[(\w+)\s*\] (PG\d+) \S+\s+(\S+): (.+)$", re.M)


def review(plan):
    return printed(guard.main, ["check", as_file(json.dumps(plan), "plan.json"), "--fail-on", "never"])


def settings(value, path=""):
    """Every setting of a resource as a dotted path, such as ingress.0.cidr_blocks."""
    if isinstance(value, dict) or (isinstance(value, list) and any(isinstance(v, dict) for v in value)):
        out = {}
        for k, v in value.items() if isinstance(value, dict) else enumerate(value):
            out.update(settings(v, "%s.%s" % (path, k) if path else str(k)))
        return out
    return {path: value}


def patched(plan, address, path, value):
    """The same plan with one setting changed."""
    plan = json.loads(json.dumps(plan))
    change = next(r for r in plan["resource_changes"] if r["address"] == address)["change"]
    old = settings(change["after"]).get(path)
    text = value.strip().strip("\"'[]")
    new = [v.strip(" \"'") for v in text.split(",")] if isinstance(old, list) else {"true": True, "false": False}.get(text.lower(), int(text) if text.isdigit() else text)
    at, keys = change["after"], path.split(".")
    for k in keys[:-1]:
        at = at[int(k)] if isinstance(at, list) else at[k]
    at[keys[-1]] = new
    if len(keys) == 1:
        change.get("after_unknown", {}).pop(path, None)
    return plan, old, new


def keep(*types):
    return json.dumps(dict(PLAN, resource_changes=[r for r in PLAN["resource_changes"] if r["type"] in types]))


@app(__file__, emoji="🪟", name="Terraform Plan Reviewer", group="AI cost and cloud",
     line="Reads a Terraform plan before you apply it and explains what a stranger could reach afterwards",
     engine_does="Explains each risk as a consequence and picks the setting that closes it",
     body_does="Finds the risks with fixed rules, applies each fix to a copy of the plan and runs the rules again",
     system="You review cloud changes. For each finding say what someone on the internet could do, in one sentence that starts with 'A stranger could' and names the harm, not the fix. Missing disk encryption matters when a disk or a backup is copied. Do not mention resources without a finding.",
     inputs={"plan": "terraform show -json output"},
     samples={"An open door and a public bucket": {"plan": keep("aws_security_group", "aws_s3_bucket")}, "Plain HTTP and an unknown database": {"plan": keep("aws_lb_listener", "aws_db_instance")}})
def run(x, engine, body):
    plan = json.loads(x.plan)
    report = review(plan)
    found = FOUND.findall(report)
    body.fact("Rules that fired", report)
    if not found:
        unread = sorted({r["address"] for r in plan["resource_changes"] if r["type"] not in KNOWN})
        text = json.dumps([r["change"]["after"] for r in plan["resource_changes"]])
        wide = re.findall(r"\b[\d.]+/[0-7]\b|::/\d\b", text) + re.findall(r'"Principal[^,}]*\*', text)
        if wide:
            return body.hold("No rule fired, but this is open to half the internet or more", sorted(set(wide)))
        if unread:
            return body.hold("No rule fired, but no rule covers part of this plan", ["Read this one yourself: " + r for r in unread])
        return body.release("No rule fired", "The rules look at access, encryption and public exposure. They do not look at cost or names.")
    where = tuple(dict.fromkeys(f[2] for f in found))
    change = {r["address"]: r["change"] for r in plan["resource_changes"]}
    now = {w: dict({k: "not known yet" for k, v in change[w].get("after_unknown", {}).items() if v is True and k not in ("id", "arn")}, **settings(change[w]["after"])) for w in where}

    def test(a):
        for name, r in a.items():
            harm = re.sub(r"^(a stranger|anyone|someone)\b.*?\b(could|can)\s+", "", r["what_a_stranger_could_do"].strip(), flags=re.I)
            r["risk"] = "A stranger could " + harm.rstrip(".") + "."
            body.check("The risk in %s is explained" % name, len(harm.split()) >= 4, r["risk"])
            fixed, old, new = patched(plan, name, r["setting"], r["new_value"])
            left = [f for f in FOUND.findall(review(fixed)) if f[2] == name]
            r["change"] = "%s: change %s from %s to %s" % (name, r["setting"], json.dumps(old) if old is not None else "not known yet", json.dumps(new))
            if r["setting"] == "protocol":
                body.check("The new protocol is encrypted", new in ("HTTPS", "TLS"), new)
            body.check("With %s changed, the rules pass %s" % (r["setting"], name), not left, ["%s: %s" % (f[1], f[3]) for f in left] or r["change"])

    a = engine.until("Findings:\n%s\n\nSettings today:\n%s\n\nFor each resource say what a stranger could do. Then pick the one setting to change and its new value. For an open address range use 10.0.0.0/8, for a web listener use HTTPS."
                     % ("\n".join("%s: %s" % (f[2], f[3]) for f in found), "\n".join("%s: %s" % (w, json.dumps(now[w])) for w in where)),
                     {w: {"what_a_stranger_could_do": str, "setting": tuple(now[w]), "new_value": str} for w in where}, test)
    text = "\n\n".join("%s\n%s" % (r["change"], r["risk"]) for r in a.values())
    if "BLOCK" in report or body.failed:
        return body.hold("Do not apply. %d %s to fix" % (len(found), "thing" if len(found) == 1 else "things"), text)
    body.release("Two small changes and the plan passes" if len(a) == 2 else "Change this and the plan passes", text)
