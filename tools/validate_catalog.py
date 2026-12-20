#!/usr/bin/env python3
"""Validate catalog/projects.json against the repository. Standard library only.

    python3 tools/validate_catalog.py

Checks:
  coverage    every NN-name/ folder has exactly one entry, and every entry has a folder
  ids         ids are unique two-digit strings matching the folder prefix
  fields      required fields are present and status values come from the allowed sets
  paths       every artifact path in the manifest exists
  related     every related id names a project in the manifest
  counts      the counts block equals a recount of the entries
  evidence    the verification log named in the manifest exists, and every project marked
              verified or partially tested has an "ok" line in it
  inference   a fixture or model label carries evidence text; no project claims real
              inference without naming a recorded run
  fresh       rebuilding the manifest from the repo gives the same content (build_catalog --check)
  featured    the Start here reading order names known ids and types no counts by hand
  site        when explorer/ exists: one page per project, and every local link on it resolves

Exit 0 when every check passes.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse, unquote

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = ROOT / "catalog" / "projects.json"
SITE = ROOT / "explorer"

ALLOWED = {
    "implementation": {"concept", "partial", "implemented"},
    "verification": {"not run", "failed", "partially tested", "verified for stated scope"},
    "inference": {"none", "fixture", "real self-hosted model", "hosted model API", "unclassified"},
    "demo": {"unavailable", "recorded", "interactive"},
}
REQUIRED = ["id", "slug", "name", "kind", "category", "tagline", "problem", "product_as_designed",
            "results", "workflow", "technology", "inference", "inference_evidence", "artifacts",
            "links", "status", "related"]

failures: list[str] = []


def fail(check: str, msg: str) -> None:
    failures.append(f"{check:10} {msg}")


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs: list[str] = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.refs.append(v)


def main() -> int:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    projects = data["projects"]
    folders = sorted(p.name for p in ROOT.iterdir() if p.is_dir() and re.match(r"\d\d-", p.name))
    slugs = [p["slug"] for p in projects]
    for f in folders:
        if slugs.count(f) != 1:
            fail("coverage", f"{f}: {slugs.count(f)} manifest entries")
    for s in slugs:
        if s not in folders:
            fail("coverage", f"{s}: in manifest, no such folder")
    ids = [p["id"] for p in projects]
    if len(ids) != len(set(ids)):
        fail("ids", "duplicate ids")
    by_id = {p["id"]: p for p in projects}
    for p in projects:
        pid = p.get("id", "?")
        if not re.fullmatch(r"\d\d", pid) or not p["slug"].startswith(pid + "-"):
            fail("ids", f"{pid}: id does not match slug {p['slug']}")
        for k in REQUIRED:
            if p.get(k) in (None, "", []) and k != "results":
                fail("fields", f"{pid}: {k} missing")
        for k, allowed in ALLOWED.items():
            if p["status"].get(k) not in allowed:
                fail("fields", f"{pid}: status.{k}={p['status'].get(k)!r}")
        for k, v in p["artifacts"].items():
            if isinstance(v, str) and not (ROOT / v).exists():
                fail("paths", f"{pid}: {k} -> {v} missing")
        for step in p["workflow"]["steps"]:
            if not (ROOT / p["slug"] / step["file"]).exists():
                fail("paths", f"{pid}: {step['file']} missing")
        rel = p["related"]
        for key in ("builds_on", "built_on_by", "cross_referenced", "same_category"):
            for r in rel.get(key, []):
                if r not in by_id:
                    fail("related", f"{pid}: {key} names unknown id {r}")
        if p["inference"] != "none" and not p["inference_evidence"]:
            fail("inference", f"{pid}: {p['inference']} without evidence")
        if p["inference"] in ("real self-hosted model", "hosted model API") and "run:" not in p["inference_evidence"]:
            fail("inference", f"{pid}: real inference claimed without a recorded run")
        if p.get("inference_review_needed"):
            fail("inference", f"{pid}: README or src/ mentions a stand-in model component; add a reviewed label to catalog/overrides.json")
        if p["inference"] == "unclassified":
            fail("inference", f"{pid}: model client found in code; classify by hand")

    fp = data.get("featured_path", {})
    number_words = r"\b(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozen|hundred)\b"
    for where, text in [("about", fp.get("about") or "")] + [(it["id"], it["why"]) for it in fp.get("items", [])]:
        if where != "about" and where not in by_id:
            fail("featured", f"featured path names unknown id {where}")
        # Curated prose may name a project as "project NN"; any other number must come from the manifest.
        for n in re.findall(r"\d+", re.sub(r"\b[Pp]roject (\d\d)\b", "", text)):
            if True:
                fail("featured", f"featured {where}: hand-typed number {n}; let the explorer add it from the manifest")
        for w in re.findall(number_words, text, re.I):
            fail("featured", f"featured {where}: hand-typed count '{w}'")

    c = data["counts"]
    recount = {
        "projects": len(projects),
        "implemented": sum(p["status"]["implementation"] == "implemented" for p in projects),
        "verified_for_stated_scope": sum(p["status"]["verification"] == "verified for stated scope" for p in projects),
        "partially_tested": sum(p["status"]["verification"] == "partially tested" for p in projects),
        "failed_or_not_run": sum(p["status"]["verification"] in ("failed", "not run") for p in projects),
        "demo_interactive": sum(p["status"]["demo"] == "interactive" for p in projects),
        "real_model_inference": sum(p["inference"] in ("real self-hosted model", "hosted model API") for p in projects),
    }
    for k, v in recount.items():
        if c.get(k) != v:
            fail("counts", f"{k}: manifest says {c.get(k)}, recount {v}")

    run = data.get("verification_run")
    if run:
        log = ROOT / run["log"]
        if not log.exists():
            fail("evidence", f"{run['log']} missing")
        else:
            ok = set(re.findall(r"^ok\s+(\d\d)-", log.read_text(encoding="utf-8"), re.M))
            for p in projects:
                if p["status"]["verification"] in ("verified for stated scope", "partially tested") and p["id"] not in ok:
                    fail("evidence", f"{p['id']}: marked {p['status']['verification']} but no ok line in log")

    r = subprocess.run([sys.executable, str(ROOT / "tools" / "build_catalog.py"), "--check"],
                       capture_output=True, text=True)
    if r.returncode != 0:
        fail("fresh", r.stdout.strip() or r.stderr.strip())

    if SITE.exists():
        pages = {p.name for p in (SITE / "p").glob("*.html")}
        for p in projects:
            if f"{p['slug']}.html" not in pages:
                fail("site", f"no page for {p['slug']}")
        for page in [SITE / "index.html", *sorted((SITE / "p").glob("*.html"))]:
            parser = Links()
            parser.feed(page.read_text(encoding="utf-8"))
            for ref in parser.refs:
                u = urlparse(ref)
                if u.scheme or ref.startswith("#") or ref.startswith("mailto:"):
                    continue
                target = (page.parent / unquote(u.path)).resolve()
                if not target.exists():
                    fail("site", f"{page.relative_to(ROOT)}: broken local link {ref}")

    for f in failures:
        print("FAIL", f)
    print(f"{len(projects)} projects, {len(failures)} problem(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
