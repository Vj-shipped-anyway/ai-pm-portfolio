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
  ../PORTFOLIO.md      the category or stage each project is listed under,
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
    import html as _html
    s = _html.unescape(s)
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", s)
    s = s.replace("**", "").replace("__", "").replace("`", "")
    s = re.sub(r"\\([~*_#|\[\]()$])", r"\1", s)
    s = re.sub(r"(?<!\w)_(.+?)_(?!\w)", r"\1", s)
    return re.sub(r"\s+", " ", s).strip()


def tagged(text: str) -> tuple[str | None, str]:
    """The bullet's own tag is the first one in it; tags later in the text stay as words."""
    first = min(((text.find(t), name, t) for t, name in TAG_NAMES.items() if t in text), default=None)
    if first is None:
        return None, emoji_strip(text)
    _, name, t = first
    rest = text.replace(t, "", 1)
    return name, emoji_strip(tag_words(rest))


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
        elif cur is not None and line.strip() and not re.match(r"\s*(?:[-*#|>]|\d+\.\s|```)", line):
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


def limit_context_ok(md: str, pos: int, exec_sum: str | None) -> bool:
    """False inside the status-quo setup: the Problem paragraph, the use case, Steps 1-2 and sample-data sections."""
    heads = list(re.finditer(r"^##+\s+(.+)$", md[:pos], re.M))
    head = heads[-1].group(1) if heads else ""
    if re.search(r"Use Case|Step 1|Step 2|Sample Data|Why this lands|competitive", head, re.I):
        return False
    if exec_sum:
        prob = re.search(r"^\*\*Problem\.?\*\*.*$", exec_sum, re.M)
        line = md[md.rfind("\n", 0, pos) + 1: md.find("\n", pos)]
        if prob and line.strip() and line.strip() in prob.group(0):
            return False
    return True


def expand_leadins(md: str, limits: list[str]) -> list[str]:
    """Replace a lead-in ("Three limits:", "... does not prove.") with the list that follows it in the README."""
    out: list[str] = []
    for l in limits:
        if re.search(r"(?::|does not prove\.?)$", l.strip()):
            key = re.escape(l.strip()[:40])
            m = re.search(key, md_plain(md)) and re.search(re.escape(l.strip().split()[0]) + r"[^\n]*\n+((?:\s*(?:[-*]|\d+\.)\s+[^\n]+\n?(?:[ \t]+[^\n]+\n?)*)+)", md)
            items = []
            if m:
                for it in re.findall(r"^\s*(?:[-*]|\d+\.)\s+(.+(?:\n[ \t]+.+)*)", m.group(1), re.M):
                    items.append(tag_words(md_plain(it)))
            out += [i for i in items if not any(similar(i, o) for o in out)]
            continue
        if not any(similar(l, o) for o in out):
            out.append(l)
    return out


def sentence_at(md: str, pos: int) -> str | None:
    """The sentence around pos: back to the last '. X' or line start, forward to the next '. X' or line end."""
    line_start = md.rfind("\n", 0, pos) + 1
    line_end = md.find("\n", pos)
    line_end = len(md) if line_end == -1 else line_end
    line = md[line_start:line_end]
    rel = pos - line_start
    starts = [m.end() for m in re.finditer(r"[.!?]\s+(?=[A-Z🟢🟡🔴*(])", line[:rel])]
    start = starts[-1] if starts else 0
    em = re.search(r"[.!?](?=\s+[A-Z🟢🟡🔴*(]|\s*$)", line[rel:])
    end = rel + em.end() if em else len(line)
    sent = line[start:end].strip()
    return sent if len(sent) < 500 else None


def similar(a: str, b: str) -> bool:
    """True when two limitation texts say the same thing: shared numbers, or most of the shorter one's words."""
    na, nb = set(re.findall(r"\d+", a)), set(re.findall(r"\d+", b))
    if na and na <= nb:
        return True
    pa, pb = set(re.findall(r"\d+ of \d+", a)), set(re.findall(r"\d+ of \d+", b))
    if pa & pb:
        return True
    wa, wb = set(re.findall(r"[a-z]{4,}", a.lower())), set(re.findall(r"[a-z]{4,}", b.lower()))
    return bool(wa) and len(wa & wb) / len(wa) >= 0.5


def tag_words(s: str | None) -> str | None:
    """Spell the README's colour tags as words so they survive plain-text display."""
    if not s:
        return s
    for t, name in TAG_NAMES.items():
        s = re.sub(rf"\s*{t}\s*", f" [{name}] ", s)
    return re.sub(r"\s+([).,;])", r"\1", re.sub(r"\s+", " ", s)).strip()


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
    ("retrieval", r"\bretriev(?:al|e|er|es)\b(?! depth)|\bRAG\b"),
    ("access control", r"entitle|permission|least-privilege|access list|grants?\b"),
    ("prompt injection", r"injection|jailbreak"),
    ("agents", r"\bagents?\b(?!\s+skill)|tool call|tool-use|MCP"),
    ("evaluation", r"\beval|probe|benchmark|bootstrap|scor(e|ing) (against|by)"),
    ("model risk", r"model risk|SR 26-2|SR 11-7|model validation|model drift|drift (?:monitoring|detection)|schema drift"),
    ("fairness", r"\bfairness\b|FairLens|adverse impact"),
    ("audit trail", r"audit trail|audit chain|decision audit|lineage|evidence (?:gate|pack|bundle|record)|append-only|exam pack"),
    ("incident response", r"incident|kill switch|fallback|failover|runbook"),
    ("cost", r"cost per|inference cost|economics|FinOps|tag chargeback|\bspend\b|budget|cloud bill"),
    ("payments", r"payment|ISO 20022|mandate|wire"),
    ("fraud and disputes", r"fraud|scam|(?<!reconciliation )\bdisputes?\b(?! resolution)|card chargeback|chargeback packet|merchant dispute"),
    ("credit", r"(?<!provisional )credit|underwrit|spreading|\bspreads?\b(?! of)|financial statement"),
    ("KYC and KYB", r"\bKYC\b|\bKYB\b|name match|sanctions (?:screening|list)|screening threshold"),
    ("vendor risk", r"vendor|third-party|TPRM|concentration"),
    ("commercial real estate", r"\bCRE\b|\bleases?\b|real estate"),
    ("adoption and value", r"adoption|benefit|value (?:realiz|deliver|track)|portfolio of|enablement"),
    ("grounded answers", r"hallucinat|grounding|grounded|citation|abstain"),
    ("synthetic data", r"synthetic data with answer keys|answer key|plant the failure"),
    ("AI governance", r"governance|sanctioned|shadow AI|use-case intake|obligation"),
    ("human review", r"human-in-the-loop|HITL|reviewer|approval|oversight"),
    ("data contracts", r"schema|data contract|feature contract|input contract"),
    ("CI gate", r"GitHub Action|pull request|\bCI\b|\bmerge\b(?! synthetic)"),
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
        para = doc.strip().split("\n\n")[0] if doc.strip() else ""
        para = re.sub(r"(?<=\w)-\s*\n\s*(?=\w)", "-", para)
        first = re.sub(r"\s+", " ", para).strip()
        if len(first) > 320:
            first = first[:320].rsplit(" ", 1)[0] + " …"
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


MODEL_ROLE = re.compile(
    r"(?:\b(?:stub|stubbed|simulat\w*|mock|stand-?ins?|hand-written|stored drafts?|AI-drafted|canned)\b[^.\n]{0,50}"
    r"\b(?:model|llm|reader|extractor|verifier|scorecard|retriev\w*|endpoint|drafts?|memos?|answers?|classifier|judge|scor\w*)\b"
    r"|\b(?:model|llm|reader|extractor|verifier|scorecard|retriev\w*(?: system)?|endpoint|classifier|judge)s?\b[^.\n]{0,25}"
    r"\b(?:is|are) (?:a |an |the )?(?:toy )?(?:stub|mock|simulated|stand-in))", re.I)


def model_role_mentions(folder: Path, md: str) -> list[str]:
    """Phrases suggesting a model step is filled by stand-in output; each needs a reviewed label in overrides.json."""
    text = md + "\n".join(f.read_text(encoding="utf-8", errors="replace") for f in sorted((folder / "src").glob("*.py"))
                          if f.name not in ("app.py", "_build_demo.py"))
    hits = [re.sub(r"\s+", " ", m.group(0)) for m in MODEL_ROLE.finditer(text)]
    return [h for h in hits if not re.search(r"no model|not a model|PRD stub", h, re.I)][:3]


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


def scope_text(folder: Path, n_tests: int, chk: dict | None) -> str:
    """Say which tools/check_repo.py checks actually applied to this project."""
    parts = ["the four step scripts exit 0"]
    parts.append("data/_generate.py reproduces the committed data byte for byte"
                 if (folder / "data" / "_generate.py").exists() else "no data generator, so committed data is not regenerated")
    allowance = next((n for n in (chk or {}).get("notes", []) if "baseline" in n), None)
    parts.append("README green numbers appear in script output" +
                 (f" except a recorded allowance ({allowance})" if allowance else ""))
    parts.append("every relative link resolves, every SVG parses")
    parts.append("demo.html scripts pass node --check" if (folder / "demo.html").exists() else "no demo.html")
    parts.append(f"{n_tests} unit tests pass" if n_tests else "no unit tests")
    return "tools/check_repo.py on synthetic data: " + "; ".join(parts) + "."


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
        m = re.match(r"^(ok|FAIL|WARN)\s+(\d\d)-\S+\s*(?:\((.+)\))?", line)
        if m:
            cur = m.group(2)
            res[cur] = {"result": m.group(1), "notes": [m.group(3)] if m.group(3) else []}
        elif cur and line.startswith("   ") and line.strip():
            res[cur]["notes"].append(line.strip())
    # header lines such as "# First full run: ... 02 FAIL ..." record re-runs; attach them to that project
    for line in log.read_text(encoding="utf-8").splitlines():
        if line.startswith("# First full run"):
            for nn in re.findall(r"\b(\d\d) FAIL", line):
                if nn in res:
                    res[nn]["notes"].append("failed on the first full run; passed on re-run: " + line[2:].strip())
    return res, meta


def build() -> dict:
    root_md = (ROOT / "PORTFOLIO.md").read_text(encoding="utf-8")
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
        tagline = None
        for m in re.finditer(r"^\*\*(.+?)\*\*|^\*([^*\n].+?)\*\s*$|^_([^_\n].+?)_\s*$", md[:6000], re.M | re.S):
            cand = md_plain(next(g for g in m.groups() if g))
            if cand and not cand.startswith("▶") and len(cand) > 40:
                tagline = tag_words(cand)
                break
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
            # the README's own "known limit" sections, then "Other limits" and "What this does not show"
            for m in re.finditer(r"^###\s+[^\n]*known limit[^\n]*\n(.*?)(?=^#{2,3}\s|\Z)", md, re.M | re.S | re.I):
                limits += [md_plain(tagged(b)[1]) for b in bullets(m.group(1))]
            for m in re.finditer(r"^(?:\*\*)?(?:Other limits|What this does not show|What it does not show|Here is what the prototype does and does not"
                                 r"|What Step 4 computes from the data|Caveat:)[^\n]*", md, re.M | re.I):
                limits.append(tag_words(md_plain(m.group(0))))
            for m in re.finditer(r"^[^\n]*does (?:and does )?not prove[^\n]*:\s*\n((?:\s*- [^\n]+\n?)+)", md, re.M | re.I):
                limits += [md_plain(tagged(b)[1]) for b in bullets(m.group(1))]
            for m in re.finditer(r"^###\s+[^\n]*known limit[^\n]*\n(.*?)(?=^#{2,3}\s|\Z)", md, re.M | re.S | re.I):
                paras = [p for p in m.group(1).split("\n\n") if p.strip() and not p.lstrip().startswith(("-", "|", "```"))]
                if paras:
                    limits.append(first_sentences(tag_words(md_plain(paras[0])), 2))
            if len(limits) < 2:
                # sentences anywhere in the README that state what is not built, measured or proven
                for m in re.finditer(r"\b(?:not built|never built|not measured|not yet executed|never tested|does not prove|"
                                     r"counts records, not detections|no assistant or judge model runs)\b", md, re.I):
                    sent = sentence_at(md, m.start())
                    line = md[md.rfind("\n", 0, m.start()) + 1: m.start()]
                    if (not sent or line.lstrip().startswith(("|", ">", "*n/m")) or sent.startswith(("Every number in this README", "Result:", "What's next"))
                            or re.search(r"(?:Modeled|Hypothetical) cost|engagement in a real|pilot in a real", sent)
                            or not limit_context_ok(md, m.start(), exec_sum)):
                        continue
                    sent = tag_words(md_plain(sent)).strip(" -")
                    if len(sent) > 30 and not any(similar(sent, l) for l in limits):
                        limits.append(sent)
                    if len(limits) >= 5:
                        break
            if not limits:
                limits += [r["text"] for r in results if re.search(r"known (limit|miss)", r["text"], re.I)]
            limits += [r["text"] for r in results if r["evidence"] is None]
            if not limits:
                for seg in re.split(r";\s*|\s·\s", idx.get(nn, {}).get("table_result") or ""):
                    if re.search(r"known (limit|miss)", seg, re.I):
                        seg = md_plain(tagged(seg)[1])
                        if not any(similar(seg, l) for l in limits):
                            limits.append(seg)
        limits = [l for l in expand_leadins(md, limits)
                  if l and len(l) > 24 and not l.startswith(("*n/m", "What's next", "Result:"))
                  and not (re.match(r"(?:That|This|It) is\b", l) and len(l) < 60) and l[0].isupper() or (l and l.startswith("["))]
        results = [r for r in results if r["evidence"] is not None]
        if exec_sum:
            for m in re.finditer(r"^🔴 (.+)$", exec_sum, re.M):
                results.append({"evidence": "hypothetical", "text": md_plain(tag_words(m.group(1)))})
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
        req_names = {re.split(r"[<>=!~ \[]", r)[0].lower() for r in reqs}
        undeclared = [m for m in third_party + app_imports if m.lower() not in req_names]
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
        # projects linked from the opening paragraph (the text before the first demo link or heading)
        opening = re.split(r"^\*\*▶|^##\s", md.split("\n", 1)[1], maxsplit=1, flags=re.M)[0]
        dep = re.compile(r"\b(extends?|extending|takes?|took|lifts?|builds? on|built on|follows?|carries|re-skins?|borrows?|"
                         r"uses?|moves?|reuses?|ports?|turns?|applies|copied|from)\b", re.I)
        builds_on = set()
        for sent in re.split(r"(?<=[.;:])\s+", opening):
            for m in re.finditer(r"\[[^\]]+\]\(\.\./(\d\d)-[^)]*\)", sent):
                before = sent[: m.start()]
                if m.group(1) != nn and m.group(1) in by_nn and dep.search(before[-170:]) \
                        and not re.search(r"different|beside|leaves|unlike|for example|e\.g\.", before[-60:], re.I):
                    builds_on.add(m.group(1))
        builds_on = sorted(builds_on)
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
            "product_as_designed": tag_words(labelled_para(exec_sum, "Product")),
            "summary": info.get("summary"),
            "summary_note": ov.get("summary_note"),
            "results": results,
            "limitations": limits,
            "workflow": {"steps": steps, "tool_command": tool_cmd},
            "technology": {
                "language": "Python",
                "third_party_imports": third_party,
                "requirements_txt": reqs,
                "streamlit_app": (src / "app.py").exists(),
                "app_third_party_imports": app_imports,
                "undeclared_imports": undeclared,
            },
            "inference": inf,
            "inference_evidence": inf_ev,
            "inference_review_needed": bool(model_role_mentions(folder, md)) and "inference" not in ov,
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
                "verification_scope": scope_text(folder, n_tests, chk),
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
    featured = overrides.get("_featured_path", {})
    featured_path = {"about": featured.get("about"), "opening": featured.get("opening"), "next_build": featured.get("next_build"),
                     "thread": featured.get("thread"),
                     "roles": featured.get("roles"),
                     "items": list(featured.get("items", []))}
    return {
        "featured_path": featured_path,
        "lab": overrides.get("_lab"),
        "journeys": overrides.get("_journeys") or [],
        "ecosystem": overrides.get("_ecosystem") or [],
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
