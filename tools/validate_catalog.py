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
              inference without naming a recorded run; a stand-in model mention has a reviewed
              label; a model client found in code is classified by hand
  fresh       rebuilding the manifest from the repo gives the same content (build_catalog --check)
  lab         the in-progress section is dated, sourced, says it is incomplete and uses no readiness wording
  featured    the front page's selected work names known projects and results, once each, and types no counts;
              each run excerpt comes from a recorded run (tools/record_runs.py) that exited 0
              by hand (digits, or number words before a counted noun)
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


# Curated prose in the featured path may not type a count by hand: the explorer adds test counts and
# dependants from the manifest. Allowed numbers: project references ("project 13", "projects 13 and 20")
# that name real projects and are not followed by a counted noun, and named identifiers below.
COUNT_NOUN = r"(?:unit\s+)?(?:tests?|checks?|projects?|cases?|steps?|scripts?|items?|records?|rules?|users?|documents?|queries|lines?|files?|pages?|minutes?|seconds?|hours?|days?)\b"
NUMBER_WORD = (r"(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|"
               r"sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|"
               r"hundreds?|thousands?|dozens?|several|many)(?:-(?:one|two|three|four|five|six|seven|eight|nine))?")
IDENTIFIERS = [r"\bISO\s+\d+", r"\bPython\s+\d+(?:\.\d+)*", r"\bSR\s+\d+-\d+", r"\bBCBS\s+\d+"]


def check_run(iid: str, run: dict, p: dict) -> None:
    """A selected project's run excerpt must come from a recorded, successful run of a script that exists."""
    if not (ROOT / p["slug"] / run.get("script", "")).is_file():
        fail("featured", f"featured {iid}: run script {run.get('script')!r} not in {p['slug']}")
        return
    f = ROOT / "catalog" / "evidence" / "runs" / f"{iid}-{Path(run['script']).stem}.txt"
    if not f.is_file():
        fail("featured", f"featured {iid}: no recorded run {f.name}; run tools/record_runs.py")
        return
    lines = f.read_text(encoding="utf-8").splitlines()
    head = {}
    while lines and lines[0].startswith("# "):
        k, _, v = lines.pop(0)[2:].partition(": ")
        head[k] = v
    if head.get("exit") != "0":
        fail("featured", f"featured {iid}: recorded run exit {head.get('exit')!r}, not 0")
    for k in ("command", "commit", "date", "python", "seconds"):
        if not head.get(k):
            fail("featured", f"featured {iid}: recorded run has no {k}")
    n = sum(x.startswith(run.get("from") or "\0") for x in lines)
    if n != 1:
        fail("featured", f"featured {iid}: run excerpt start {run.get('from')!r} matches {n} lines, not one")
    if not isinstance(run.get("lines"), int) or run["lines"] < 1:
        fail("featured", f"featured {iid}: run excerpt needs a positive line count")


def check_stat(iid: str, st: dict, p: dict) -> None:
    """An episode's big numbers: each must appear, as a whole number, in the measured result it names."""
    for k in ("before", "after", "label", "before_label", "after_label", "before_from", "after_from"):
        if not str(st.get(k) or "").strip():
            fail("featured", f"featured {iid}: stat has no {k}")
            return
    for side, keys in (("before_from", ("before", "of")), ("after_from", ("after", "of"))):
        hits = [x for x in p["results"] if x["text"].startswith(st[side])]
        if len(hits) != 1:
            fail("featured", f"featured {iid}: stat {side} {st[side]!r} matches {len(hits)} results, not one")
            continue
        if hits[0]["evidence"] != "measured":
            fail("featured", f"featured {iid}: stat {side} names a result that is not measured")
        for k in keys:
            v = st.get(k)
            if v is None:
                continue
            if not re.search(r"(?<![\d,.])" + re.escape(str(v)) + r"(?![\d,]\d|\.\d)", hits[0]["text"]):
                fail("featured", f"featured {iid}: stat {k} {v!r} is not in the result it names")
    for k in ("label", "before_label", "after_label"):
        if re.search(r"\d", st[k]):
            fail("featured", f"featured {iid}: stat {k} types a number")


def check_featured(fp: dict, by_id: dict, data_journeys: list = ()) -> None:
    seen = set()
    entries = [("about", fp.get("about") or ""), ("opening", (fp.get("opening") or "").replace("{projects}", "")),
               ("next build", " ".join(str(v) for v in (fp.get("next_build") or {}).values()))]
    if fp.get("opening") and "{projects}" not in fp["opening"]:
        fail("featured", "featured opening: name the project count as {projects}, not by hand")
    risks = {"low", "medium", "high"}
    for j in data_journeys:
        for k in ("goal", "customer"):
            if not (j.get(k) or "").strip():
                fail("journeys", f"journey missing {k}")
            entries.append(("journey", j.get(k) or ""))
        for st in j.get("steps") or []:
            if st.get("risk") not in risks:
                fail("journeys", f"step {st.get('name')!r}: risk must be low, medium or high")
            b = st.get("built")
            if b and str(b) not in by_id:
                fail("journeys", f"step {st.get('name')!r}: built names unknown project {b}")
            for k in ("name", "today", "pain", "ai_fit", "risk_why"):
                if not (st.get(k) or "").strip():
                    fail("journeys", f"step {st.get('name')!r}: no {k}")
                entries.append(("journey", st.get(k) or ""))
            for c in st.get("checks") or []:
                entries.append(("journey", (c.get("item") or "") + " " + (c.get("why") or "")))
    for r in fp.get("roles") or []:
        entries.append(("roles", (r.get("who") or "") + " " + (r.get("does") or "")))
    if fp.get("thread"):
        entries.append(("thread", fp["thread"]))
    for it in fp.get("items", []):
        iid = str(it.get("id"))
        if iid not in by_id:
            fail("featured", f"featured path names unknown id {iid}")
        if iid in seen:
            fail("featured", f"featured path lists {iid} twice")
        seen.add(iid)
        if not (it.get("why") or "").strip():
            fail("featured", f"featured {iid}: no text")
        for k in ("process", "built", "map_label"):
            if it.get(k):
                entries.append((iid, it[k]))
        ex = it.get("example")
        if ex and iid in by_id:
            readme = (ROOT / by_id[iid]["slug"] / "README.md").read_text(encoding="utf-8") if (ROOT / by_id[iid]["slug"] / "README.md").exists() else ""
            have = set(re.findall(r"\d[\d,.]*\d|\d", readme))
            for tok in re.findall(r"\d[\d,.]*\d|\d", ex):
                if tok not in have:
                    fail("featured", f"featured {iid}: example number {tok} does not appear in the project's README")
        if not (it.get("question") or "").strip():
            fail("featured", f"featured {iid}: no question")
        entries.append((iid, it.get("question") or ""))
        for c in it.get("concepts") or []:
            entries.append((iid, (c.get("term") or "") + " " + (c.get("plain") or "")))
        for c in it.get("reviewed") or []:
            entries.append((iid, (c.get("item") or "") + " " + (c.get("why") or "")))
        for k in ("promise", "ai_here"):
            if not (it.get(k) or "").strip():
                fail("featured", f"featured {iid}: no {k}")
            entries.append((iid, it.get(k) or ""))
        for k in ("then", "breaks", "fix"):
            v = (it.get("flow") or {}).get(k)
            if not (v or "").strip():
                fail("featured", f"featured {iid}: flow has no {k}")
            entries.append((iid, v or ""))
        for k in ("capability", "why", "limit"):
            if not (it.get(k) or "").strip():
                fail("featured", f"featured {iid}: no {k}")
            entries.append((iid, it.get(k) or ""))
        for key in ("result_starts", "miss_starts"):
            rs = it.get(key)
            if rs is not None and iid in by_id:
                n = sum(x["text"].startswith(rs) for x in by_id[iid]["results"])
                if n != 1:
                    fail("featured", f"featured {iid}: {key} {rs!r} matches {n} results, not one")
        st = it.get("stat")
        if st is not None and iid in by_id:
            check_stat(iid, st, by_id[iid])
            entries.append((iid, st.get("label") or ""))
            entries.append((iid, st.get("unit") or ""))
        run = it.get("run")
        if run is not None and iid in by_id:
            check_run(iid, run, by_id[iid])
    for where, text in entries:
        rest = text
        for m in re.finditer(r"\b[Pp]rojects?\s+(\d\d(?:(?:,\s*|\s+and\s+)\d\d)*)\b(?!\s+" + COUNT_NOUN + ")", text):
            for ref in re.findall(r"\d\d", m.group(1)):
                if ref not in by_id:
                    fail("featured", f"featured {where}: names unknown project {ref}")
            rest = rest.replace(m.group(0), " ")
        for pat in IDENTIFIERS:
            rest = re.sub(pat, " ", rest)
        for n in re.findall(r"\d+", rest):
            fail("featured", f"featured {where}: hand-typed number {n}; let the explorer add it from the manifest")
        for m in re.finditer(r"\b(" + NUMBER_WORD + r")\s+(?:\w+\s+){0,2}?" + COUNT_NOUN, rest, re.I):
            fail("featured", f"featured {where}: hand-typed count '{m.group(0)}'")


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

    check_featured(data.get("featured_path", {}), by_id, data.get("journeys") or [])
    gpath = ROOT / "catalog" / "bank_guide.json"
    if gpath.exists():
        # Sourced content from the bank thread. Numbers are allowed only in a labelled worked example and its method;
        # every step names known projects and resolvable sources.
        guide = json.loads(gpath.read_text(encoding="utf-8"))
        srcs = guide.get("sources") or {}
        for gl in guide.get("goals") or []:
            nar = gl.get("narrative") or {}
            if (nar.get("example") or {}).get("text") and not (nar["example"].get("label") or "").strip():
                fail("guide", f"goal {gl.get('id')}: worked example has no label")
            for st in (gl.get("steps") or []) + (gl.get("helpers") or []):
                name = st.get("step") or st.get("name")
                if st.get("risk") not in ("low", "medium", "high"):
                    fail("guide", f"{name}: risk must be low, medium or high")
                for ref in (st.get("built") or {}).get("projects") or []:
                    if str(ref) != "blindspot" and str(ref) not in by_id:
                        fail("guide", f"{name}: unknown project {ref}")
                for x in st.get("sources") or []:
                    if x not in srcs:
                        fail("guide", f"{name}: source {x} not listed")
                texts = [st.get(k) or "" for k in ("step", "name", "who_today", "pain", "ai_fit", "what", "risk_reason")]
                texts += [c.get(k) or "" for c in st.get("checks") or [] for k in ("what", "why", "comes_from")]
                for t in texts:
                    if re.search(r"\d", t):
                        fail("guide", f"{name}: numeral outside a worked example: {t[:60]!r}")
        # The whole-bank landscape: every place a goal claims exists, sources resolve, and no figures are quoted
        # (the earnings source is dated, so its numbers must not appear as current).
        land = guide.get("landscape") or {}
        known = {b.get("id") for b in (land.get("bank") or []) + (land.get("lending") or []) + (land.get("payments") or []) + (land.get("deposits") or [])}
        for gl in guide.get("goals") or []:
            for x in gl.get("place") or []:
                if land and x not in known:
                    fail("guide", f"goal {gl.get('id')}: unknown place {x}")
        for x in land.get("sources") or []:
            if x not in srcs:
                fail("guide", f"landscape: source {x} not listed")
        for b in (land.get("bank") or []) + (land.get("lending") or []) + (land.get("payments") or []) + (land.get("deposits") or []):
            for k in ("name", "does", "earns", "wrong", "from", "backup", "speed", "undo"):
                if re.search(r"\d", b.get(k) or ""):
                    fail("guide", f"landscape {b.get('id')}: numeral in {k}")
    for piece in data.get("ecosystem") or []:
        for k in ("piece", "needs", "why"):
            if not (piece.get(k) or "").strip():
                fail("ecosystem", f"ecosystem piece missing {k}")
        for ref in piece.get("shown_by") or []:
            if ref not in ("lab", "loandesk") and ref not in by_id:
                fail("ecosystem", f"ecosystem {piece.get('piece')!r}: unknown reference {ref}")
        text = " ".join(str(piece.get(k) or "") for k in ("piece", "needs", "why", "gap"))
        if re.search(r"\d", text):
            fail("ecosystem", f"ecosystem {piece.get('piece')!r}: hand-typed number")
    lab = data.get("lab")
    if lab:
        # The in-progress section is dated, sourced prose about work outside the catalog. It must say it is
        # incomplete and may not use readiness words anywhere, whatever else it says.
        keys = ("state", "as_of", "source", "name", "purpose", "real_model", "status", "tradeoff", "needed")
        for k in keys:
            if not isinstance(lab.get(k), str) or not lab[k].strip():
                fail("lab", f"lab section missing {k}")
        if isinstance(lab.get("as_of"), str) and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", lab["as_of"]):
            fail("lab", "lab as_of is not a date")
        if lab.get("state") not in ("evaluation incomplete", "in progress"):
            fail("lab", f"lab state {lab.get('state')!r} is not an in-progress state")
        if isinstance(lab.get("status"), str) and not re.search(r"\bincomplete\b", lab["status"], re.I):
            fail("lab", "lab status does not say the evaluation is incomplete")
        ready = re.compile(r"\b(production[- ]ready|ready for (?:production|release)|release[- ]ready|passed all|all (?:mandatory )?(?:criteria|requirements) pass|"
                           r"(?<!not a )release candidate(?! (?:check|round))|fully (?:tested|validated)|validated)\b", re.I)
        for k in keys:
            v = lab.get(k)
            if isinstance(v, str):
                for m in ready.finditer(v):
                    fail("lab", f"lab {k}: readiness wording '{m.group(0)}'")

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
