#!/usr/bin/env python3
"""Build catalog/projects.json, the manifest that drives the project explorer.

Standard library only. From the repo root:

    python3 tools/build_catalog.py                  # rebuild catalog/projects.json
    python3 tools/build_catalog.py --check          # exit 1 if the committed manifest is stale

Every field is read from the repository itself; nothing is typed in by hand
except catalog/overrides.json (tags and notes a person decided). Where a field
cannot be found in the source it is left null, and the explorer shows it as
"not documented" instead of filling it in.

Sources, per project folder NN-name/:
  README.md            name, tagline, "Built for" line, executive summary
                       (Problem / Product / measured bullets), known limits
  src/*.py             step scripts and their docstrings, third-party imports,
                       whether a model is called, mocked or absent
  tests/, data/, ...   which artifacts exist
  ../README.md         the category or stage each project is listed under,
                       and the one-line summary in that table
  catalog/evidence/    the latest tools/check_repo.py log, for verification status
"""
from __future__ import annotations

import ast
import json
import re
import sys
import sys as _sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CATALOG = ROOT / "catalog"
OUT = CATALOG / "projects.json"
OVERRIDES = CATALOG / "overrides.json"
EVIDENCE = CATALOG / "evidence"
REPO_URL = "https://github.com/Vj-shipped-anyway/ai-pm-portfolio"
PAGES_URL = "https://vj-shipped-anyway.github.io/ai-pm-portfolio"

GREEN, YELLOW, RED = "\U0001F7E2", "\U0001F7E1", "\U0001F534"
TAG_NAMES = {GREEN: "measured", YELLOW: "modeled", RED: "hypothetical"}


def _stdlib_names() -> set[str]:
    """Standard-library module names. Python 3.10+ lists them; on 3.9, read the stdlib folder."""
    names = set(getattr(_sys, "stdlib_module_names", ()))
    if not names:
        import pkgutil
        import sysconfig
        names = set(_sys.builtin_module_names)
        for path in {sysconfig.get_paths()["stdlib"], sysconfig.get_paths()["platstdlib"]}:
            names |= {m.name for m in pkgutil.iter_modules([path])}
            names |= {m.name for m in pkgutil.iter_modules([str(Path(path) / "lib-dynload")])}
    return names | {"__future__"}


STDLIB = _stdlib_names()

# A model client in code means real inference could happen. None is expected in
# this repo; the scan exists so the manifest cannot claim "none" without looking.
MODEL_CLIENT = re.compile(
    r"^\s*(?:import|from)\s+(openai|anthropic|transformers|llama_cpp|ollama|vllm|"
    r"google\.generativeai|mistralai|cohere|boto3|sentence_transformers|torch)\b", re.M)


def emoji_strip(s: str) -> str:
    s = re.sub(r"[\U0001F000-\U0001FFFF\u2300-\u23FF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200d]", "", s)
    return re.sub(r"\s+", " ", s).strip()


def md_plain(s: str) -> str:
    """Markdown inline to plain text: drop links' targets, emphasis and code ticks."""
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = s.replace("**", "").replace("__", "").replace("`", "")
    s = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def tagged(text: str) -> tuple[str | None, str]:
    for t, name in TAG_NAMES.items():
        if t in text:
            return name, emoji_strip(text.replace(t, "")).strip()
    return None, emoji_strip(text)


def section(md: str, heading_re: str) -> str | None:
    m = re.search(rf"^##\s+[^\n]*{heading_re}[^\n]*\n(.*?)(?=^##\s|\Z)", md, re.M | re.S | re.I)
    return m.group(1) if m else None


def bullets(block: str | None) -> list[str]:
    if not block:
        return []
    out, cur = [], None
    for line in block.splitlines():
        if re.match(r"^- ", line):
            if cur:
                out.append(cur)
            cur = line[2:].strip()
        elif cur is not None and line.startswith("  ") and line.strip():
            cur += " " + line.strip()
        elif cur is not None and not line.strip():
            out.append(cur)
            cur = None
    if cur:
        out.append(cur)
    return out


def labelled_para(block: str | None, label: str) -> str | None:
    if not block:
        return None
    m = re.search(rf"^\*\*{label}\.?\*\*\.?\s*(.+?)(?=\n\s*\n|\Z)", block, re.M | re.S)
    return md_plain(m.group(1)) if m else None


def tag_words(s: str | None) -> str | None:
    """Spell the README's colour tags as words so they survive plain-text display."""
    if not s:
        return s
    for t, name in TAG_NAMES.items():
        s = re.sub(rf"\s*{t}\s*", f" [{name}] ", s)
    return re.sub(r"\s+", " ", s).strip()


def first_sentences(s: str | None, n: int = 2) -> str | None:
    if not s:
        return None
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9🟢])", s)
    return " ".join(parts[:n]).strip()


def master_index(md: str) -> dict[str, dict]:
    """Map NN -> {category, group, summary, form} from the root README tables."""
    info: dict[str, dict] = {}
    h2 = h3 = None
    for line in md.splitlines():
        if line.startswith("## "):
            h2, h3 = emoji_strip(line[3:]), None
            continue
        if line.startswith("### "):
            h3 = emoji_strip(line[4:])
            continue
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        links = re.findall(r"\]\(\./(\d\d)-[^)/]+/?\)", line)
        if not links:
            continue
        if h2 and h2.startswith("How the twenty-seven fit together"):
            stage = md_plain(cells[0])
            for nn in links:
                info.setdefault(nn, {})["stage"] = stage
            continue
        nn = links[0]
        d = info.setdefault(nn, {})
        if h2 and "Fifty checks" in h2:
            d.update(group=h3, form=md_plain(cells[1]), summary=md_plain(cells[2]),
                     table_result=md_plain(cells[3]) if len(cells) > 3 else None)
        elif h2 and "Twenty-Seven Flagships" in h2:
            d.update(group=("Commercial real estate" if h3 and "another domain" in h3 else None),
                     summary=md_plain(cells[1]), table_result=md_plain(cells[2]))
            live = re.findall(r"\[([^\]]*?)\]\((https?://[^)]+)\)", cells[3]) if len(cells) > 3 else []
            d["external_demos"] = [{"label": md_plain(l), "url": u} for l, u in live
                                   if "github.io" not in u]
    return info


# Tags are assigned by these visible keyword rules on the name, tagline and summary,
# so a reader can see why a project carries a tag. Order is display order.
TAG_RULES = [
    ("retrieval", r"\bretriev|\bRAG\b|corpus|index"),
    ("access control", r"entitle|permission|least-privilege|access list|scope"),
    ("prompt injection", r"injection|jailbreak"),
    ("agents", r"\bagents?\b|tool call|tool-use|MCP"),
    ("evaluation", r"\beval|probe|benchmark|bootstrap|scor(e|ing) (against|by)"),
    ("model risk", r"model risk|SR 26-2|SR 11-7|validation|drift"),
    ("fairness", r"fair|adverse impact"),
    ("audit trail", r"audit|lineage|evidence"),
    ("incident response", r"incident|kill switch|fallback|failover|runbook"),
    ("cost", r"cost|FinOps|chargeback|spend"),
    ("payments", r"payment|ISO 20022|mandate|wire"),
    ("fraud and disputes", r"fraud|scam|dispute|chargeback"),
    ("credit", r"credit|underwrit|spread"),
    ("KYC and KYB", r"\bKYC\b|\bKYB\b|name match|sanction"),
    ("vendor risk", r"vendor|third-party|TPRM|concentration"),
    ("commercial real estate", r"\bCRE\b|lease|real estate"),
    ("adoption and value", r"adoption|benefit|value|portfolio of|enablement"),
    ("human review", r"human-in-the-loop|HITL|reviewer|approval|oversight"),
    ("data contracts", r"schema|contract|feature"),
    ("CI gate", r"GitHub Action|pull request|\bCI\b|merge"),
]


def tags_for(text: str) -> list[str]:
    return [t for t, rx in TAG_RULES if re.search(rx, text, re.I)]


def step_docs(src: Path) -> list[dict]:
    steps = []
    for f in sorted(src.glob("step_0*.py")):
        try:
            doc = ast.get_docstring(ast.parse(f.read_text(encoding="utf-8"))) or ""
        except SyntaxError:
            doc = ""
        first = next((l.strip() for l in doc.splitlines() if l.strip()), "")
        steps.append({"file": f"src/{f.name}", "summary": first or None})
    return steps


def imports(src: Path, app: bool = False) -> set[str]:
    """Third-party imports of the step scripts and tool (app=False) or of the Streamlit app (app=True)."""
    mods: set[str] = set()
    local = {p.stem for p in src.rglob("*.py")} | {p.name for p in src.iterdir() if p.is_dir()}
    files = [src / "app.py"] if app else [f for f in src.rglob("*.py") if f.name not in ("app.py", "_build_demo.py")]
    for f in files:
        if not f.exists():
            continue
        try:
            tree = ast.parse(f.read_text(encoding="utf-8"))
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                mods |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                mods.add(node.module.split(".")[0])
    return {m for m in mods if m not in STDLIB and m not in local and not m.startswith("_")}


def inference_mode(folder: Path, md: str, override: dict | None) -> tuple[str, str]:
    """none / fixture / real self-hosted model / hosted model API, with the evidence.

    The code scan runs first and wins: if a model client is imported, no override can
    hide it. Otherwise a person's classification in overrides.json (with a quoted
    sentence from the README as evidence) is used, and failing that "none" when the
    README states that no model is called.
    """
    code = "\n".join(p.read_text(encoding="utf-8", errors="replace")
                     for p in (folder / "src").rglob("*.py"))
    m = MODEL_CLIENT.search(code)
    if m:
        return "unclassified", f"src/ imports model client '{m.group(1)}': review by hand"
    if override:
        return override["mode"], override["evidence"]
    s = re.search(r"[^.\n]*\bno model (?:call|is (?:used|called))[^.\n]*", md, re.I)
    if s:
        return "none", "no model client imported in src/; README: \"" + md_plain(s.group(0)).strip() + "\""
    return "none", "no model client imported in src/ (README has no explicit statement)"


def count_tests(folder: Path) -> int:
    n = 0
    for f in (folder / "tests").glob("test_*.py"):
        n += len(re.findall(r"^\s*def test_", f.read_text(encoding="utf-8"), re.M))
    return n


def latest_check() -> tuple[dict[str, dict], dict | None]:
    logs = sorted(EVIDENCE.glob("check_repo-*.txt"))
    if not logs:
        return {}, None
    log = logs[-1]
    meta_m = re.match(r"check_repo-(\d{4}-\d{2}-\d{2})-([0-9a-f]{7,40})\.txt", log.name)
    meta = {"log": str(log.relative_to(ROOT)), "date": meta_m.group(1) if meta_m else None,
            "candidate": meta_m.group(2) if meta_m else None}
    res: dict[str, dict] = {}
    cur = None
    for line in log.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^(ok|FAIL|WARN)\s+(\d\d)-\S+", line)
        if m:
            cur = m.group(2)
            res[cur] = {"result": m.group(1), "notes": []}
        elif cur and line.startswith("   ") and line.strip():
            res[cur]["notes"].append(line.strip())
    return res, meta


def build() -> dict:
    root_md = (ROOT / "README.md").read_text(encoding="utf-8")
    idx = master_index(root_md)
    overrides = json.loads(OVERRIDES.read_text(encoding="utf-8")) if OVERRIDES.exists() else {}
    checks, check_meta = latest_check()
    folders = sorted(p for p in ROOT.iterdir() if p.is_dir() and re.match(r"\d\d-", p.name))
    by_nn = {p.name[:2]: p for p in folders}
    projects = []
    for folder in folders:
        nn = folder.name[:2]
        md = (folder / "README.md").read_text(encoding="utf-8")
        h1 = re.search(r"^# (.+)$", md, re.M).group(1)
        name = emoji_strip(h1)
        short = re.split(r"\s+[—:-]\s+|:\s", name, maxsplit=1)[0].strip()
        tag_m = re.search(r"^\*\*(.+?)\*\*", md, re.M | re.S)
        tagline = md_plain(tag_m.group(1)) if tag_m else None
        built_for = re.search(r"_Built for (.+?)\._", md, re.S)
        exec_sum = section(md, r"Executive summary")
        perf = None
        if exec_sum:
            pm = re.search(r"^\*\*[^*\n]*performance[^*\n]*\*\*[^\n]*\n(.*?)(?=^\*\*[A-Z]|^🔴 \*\*|\Z)",
                           exec_sum, re.M | re.S)
            perf = pm.group(1) if pm else None
        results = []
        for b in bullets(perf):
            kind, text = tagged(b)
            results.append({"evidence": kind, "text": md_plain(text)})
        limits = [md_plain(tagged(b)[1]) for b in bullets(section(md, r"What it still gets wrong"))]
        if not limits:
            limits = [r["text"] for r in results
                      if re.search(r"known (limit|miss)", r["text"], re.I)]
            not_show = labelled_para(exec_sum, "What this does not show")
            if not_show:
                limits.append(not_show)
            for seg in re.split(r";\s*", idx.get(nn, {}).get("table_result") or ""):
                if re.search(r"known (limit|miss)", seg, re.I):
                    seg = md_plain(tagged(seg)[1])
                    if not any(seg[:40].lower() in l.lower() for l in limits):
                        limits.append(seg)
        src = folder / "src"
        tool_cmd = None
        run_now = section(md, r"Run one now")
        if run_now:
            cm = re.search(r"```(?:bash|sh)?\n(.+?)\n```", run_now, re.S)
            tool_cmd = cm.group(1).strip() if cm else None
        third_party = sorted(imports(src))
        app_imports = sorted(imports(src, app=True))
        reqs = []
        if (src / "requirements.txt").exists():
            reqs = [l.strip() for l in (src / "requirements.txt").read_text().splitlines()
                    if l.strip() and not l.startswith("#")]
        ov = overrides.get(nn, {})
        inf, inf_ev = inference_mode(folder, md, ov.get("inference"))
        n_tests = count_tests(folder)
        chk = checks.get(nn)
        steps = step_docs(src)
        if chk is None:
            verification = "not run"
        elif chk["result"] != "ok":
            verification = "failed"
        elif n_tests:
            verification = "verified for stated scope"
        else:
            verification = "partially tested"
        impl = "implemented" if len(steps) >= 4 else ("partial" if steps else "concept")
        demo_ext = idx.get(nn, {}).get("external_demos", [])
        demo = "interactive" if (folder / "demo.html").exists() else (
            "recorded" if any("arcade" in d["url"] for d in demo_ext) else "unavailable")
        head = md[:4000]
        builds_on = sorted({m for m in re.findall(
            r"(?:extends|follows|builds on|from|of)\s+(?:the [^\[\n]{0,60})?\[\d\d [^\]]+\]\(\.\./(\d\d)-", head)
            if m != nn and m in by_nn})
        xrefs = sorted({m for m in re.findall(r"\]\(\.\./(\d\d)-[^)]*\)", md) if m != nn and m in by_nn})
        info = idx.get(nn, {})
        kind_ = "case study" if int(nn) <= 27 else "check"
        category = info.get("group") or info.get("stage") or None
        projects.append({
            "id": nn,
            "slug": folder.name,
            "name": name,
            "short_name": short,
            "kind": kind_,
            "form": info.get("form") or ("Four-step walkthrough" + (" + Streamlit app" if (src / "app.py").exists() else "")),
            "category": category,
            "stage": info.get("stage"),
            "tags": sorted(set(tags_for(" ".join(filter(None, [name, tagline, info.get("summary")]))) + ov.get("tags", [])),
                           key=lambda t: [r[0] for r in TAG_RULES].index(t) if t in [r[0] for r in TAG_RULES] else 99),
            "tagline": tagline,
            "intended_user": ("Built for " + md_plain(built_for.group(1)).split(". ")[0].rstrip(".") + ".") if built_for else None,
            "problem": tag_words(labelled_para(exec_sum, "Problem")),
            "what_the_code_does": tag_words(labelled_para(exec_sum, "Product")),
            "summary": info.get("summary"),
            "results": results,
            "limitations": limits,
            "workflow": {"steps": steps, "tool_command": tool_cmd},
            "technology": {
                "language": "Python",
                "third_party_imports": third_party,
                "requirements_txt": reqs,
                "streamlit_app": (src / "app.py").exists(),
                "app_third_party_imports": app_imports,
            },
            "inference": inf,
            "inference_evidence": inf_ev,
            "data": "synthetic (seeded generator)" if (folder / "data" / "_generate.py").exists() else "committed files; generator not found in data/",
            "artifacts": {
                "readme": f"{folder.name}/README.md",
                "prd": f"{folder.name}/PRD.md" if (folder / "PRD.md").exists() else None,
                "architecture": f"{folder.name}/ARCHITECTURE.md" if (folder / "ARCHITECTURE.md").exists() else None,
                "demo_html": f"{folder.name}/demo.html" if (folder / "demo.html").exists() else None,
                "flow_svg": next((f"{folder.name}/assets/{p.name}" for p in sorted((folder / "assets").glob("*-flow.svg"))), None),
                "screenshot": f"{folder.name}/assets/demo-first-screen.png" if (folder / "assets" / "demo-first-screen.png").exists() else None,
                "github_action": f"{folder.name}/action" if (folder / "action").is_dir() else None,
                "agent_skill": f"{folder.name}/skill" if (folder / "skill").is_dir() else None,
                "tests": n_tests,
            },
            "links": {
                "source": f"{REPO_URL}/tree/main/{folder.name}",
                "static_demo": f"{PAGES_URL}/{folder.name}/demo.html" if (folder / "demo.html").exists() else None,
                "external_demos": demo_ext,
            },
            "status": {
                "implementation": impl,
                "verification": verification,
                "verification_scope": "tools/check_repo.py on synthetic data: step scripts exit 0, generator reproduces data, README green numbers appear in script output, demo JS parses, unit tests pass when present",
                "verification_notes": chk["notes"] if chk else [],
                "inference": inf,
                "demo": demo,
                "last_verified": check_meta["date"] if chk and check_meta else None,
                "candidate": check_meta["candidate"] if chk and check_meta else None,
            },
            "related": {"builds_on": builds_on, "cross_referenced": xrefs, "notes": ov.get("related_note")},
            "notes": ov.get("notes"),
        })
    # same-category neighbours, computed after all categories are known
    for p in projects:
        p["related"]["same_category"] = [q["id"] for q in projects
                                         if q is not p and q["category"] and q["category"] == p["category"]]
    for p in projects:
        p["related"]["built_on_by"] = [q["id"] for q in projects if p["id"] in q["related"]["builds_on"]]
    counts = {
        "projects": len(projects),
        "implemented": sum(p["status"]["implementation"] == "implemented" for p in projects),
        "verified_for_stated_scope": sum(p["status"]["verification"] == "verified for stated scope" for p in projects),
        "partially_tested": sum(p["status"]["verification"] == "partially tested" for p in projects),
        "failed_or_not_run": sum(p["status"]["verification"] in ("failed", "not run") for p in projects),
        "demo_interactive": sum(p["status"]["demo"] == "interactive" for p in projects),
        "real_model_inference": sum(p["inference"] in ("real self-hosted model", "hosted model API") for p in projects),
        "planned_on_roadmap": 0,
    }
    return {
        "schema": "catalog/schema.md",
        "repository": REPO_URL,
        "verification_run": check_meta,
        "counts": counts,
        "projects": projects,
    }


def dump(obj) -> str:
    return json.dumps(obj, indent=2, ensure_ascii=False) + "\n"


def main(argv: list[str]) -> int:
    data = build()
    if "--check" in argv:
        if not OUT.exists():
            print("catalog/projects.json missing")
            return 1
        old = json.loads(OUT.read_text(encoding="utf-8"))
        if old != data:
            print("catalog/projects.json is stale: run python3 tools/build_catalog.py")
            return 1
        print("catalog/projects.json is current")
        return 0
    OUT.write_text(dump(data), encoding="utf-8")
    c = data["counts"]
    print(f"wrote {OUT.relative_to(ROOT)}: {c['projects']} projects, "
          f"{c['verified_for_stated_scope']} verified for stated scope, "
          f"{c['partially_tested']} partially tested, {c['failed_or_not_run']} failed or not run, "
          f"{c['real_model_inference']} with real model inference")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
