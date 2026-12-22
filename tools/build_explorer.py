#!/usr/bin/env python3
"""Build the static project explorer in explorer/ from catalog/projects.json.

    python3 tools/build_explorer.py

Writes explorer/index.html (front page: selected work and the in-progress lab),
explorer/catalog.html (search, filters, category view), one page per project
in explorer/p/, and explorer/assets/. Every card and page is rendered to plain HTML,
so the collection reads with JavaScript off; the script only filters and sorts.
Every count shown comes from the manifest's counts block, never from a literal.
"""
from __future__ import annotations

import json
import re
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "catalog" / "projects.json").read_text(encoding="utf-8"))
OUT = ROOT / "explorer"
PROJECTS = DATA["projects"]
BY_ID = {p["id"]: p for p in PROJECTS}
C = DATA["counts"]
RUN = DATA.get("verification_run") or {}

LABELS = {
    "implementation": ("Implementation", {
        "implemented": "Four step scripts (and the tool, for checks) exist and run",
        "partial": "Some scripts exist", "concept": "Design only"}),
    "verification": ("Verification", {
        "verified for stated scope": "tools/check_repo.py passed the checks that apply to it, including its unit tests, on synthetic data",
        "partially tested": "tools/check_repo.py passed the checks that apply to it (each page lists them); the project has no unit tests",
        "failed": "tools/check_repo.py failed", "not run": "No recorded check"}),
    "inference": ("Inference", {
        "none": "No model is called, and no step of the project's own workflow is filled with stand-in model output (synthetic records of model results may be its input data)",
        "fixture": "A model's step is filled by stored, hand-written or rule-based stand-in output; no model runs",
        "real self-hosted model": "A real model ran on infrastructure the project controls",
        "hosted model API": "A managed model API was called", "unclassified": "Needs review"}),
    "demo": ("Demo", {
        "interactive": "Static demo.html in the folder, no install",
        "recorded": "Recorded walkthrough only", "unavailable": "No demo"}),
}
TONE = {"verified for stated scope": "good", "partially tested": "mid", "failed": "bad", "not run": "bad",
        "implemented": "good", "partial": "mid", "concept": "bad", "interactive": "good", "recorded": "mid",
        "unavailable": "bad", "none": "neutral", "fixture": "mid", "real self-hosted model": "good",
        "hosted model API": "neutral", "unclassified": "bad"}
# One plain-English sentence per label, shown next to the label wherever a reader meets it.
PLAIN = {
    "implementation": {"implemented": "All the step scripts exist.", "partial": "Some scripts exist.",
                       "concept": "Design only; nothing runs."},
    "verification": {"verified for stated scope": "Its repository checks and unit tests pass on synthetic data. Not tested with real users or in production.",
                     "partially tested": "Its repository checks pass on synthetic data; it has no unit tests. Not tested with real users or in production.",
                     "failed": "Its repository check failed.", "not run": "No recorded check."},
    "inference": {"none": "No AI model runs, and none is simulated.",
                  "fixture": "No AI model runs: a stand-in (stored, hand-written or rule-based output) fills the step a model would do.",
                  "real self-hosted model": "A real model ran on hardware the project controls.",
                  "hosted model API": "A hosted model API was called.", "unclassified": "Model use not yet reviewed."},
    "demo": {"interactive": "A browser demo you can try without installing anything.", "recorded": "A recorded walkthrough only.",
             "unavailable": "No demo."},
}


def plain(p: dict, fields=("verification", "inference")) -> str:
    s = p["status"]
    vals = {"implementation": s["implementation"], "verification": s["verification"],
            "inference": p["inference"], "demo": s["demo"]}
    return " ".join(PLAIN[f].get(vals[f], "") for f in fields)


EVIDENCE_LABEL = {"measured": "Measured", "modeled": "Modeled", "hypothetical": "Hypothetical", None: "Untagged"}


def e(s) -> str:
    return escape(str(s), quote=True) if s is not None else ""


def slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def chip(field: str, value: str) -> str:
    label, desc = LABELS[field]
    return (f'<span class="chip tone-{TONE.get(value, "neutral")}" title="{e(desc.get(value, ""))}">'
            f'<span class="chip-k">{e(label)}</span> {e(value)}</span>')


def page(title: str, body: str, depth: int, desc: str, current: str = "") -> str:
    up = "../" * depth
    cur = lambda k: ' aria-current="page"' if k == current else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="icon" href="data:,">
<script>try{{var t=localStorage.getItem("theme");if(t)document.documentElement.dataset.theme=t}}catch(x){{}}</script>
<link rel="stylesheet" href="{up}assets/style.css">{f'{chr(10)}<link rel="preload" href="assets/fonts/source-serif-4-latin-600-700.woff2" as="font" type="font/woff2" crossorigin>' if current == "home" else ""}
</head>
<body{' class="home"' if current == "home" else ""}>
<a class="skip" href="#main">Skip to content</a>
<header class="site">
  <a class="brand" href="{up}index.html">AI PM Portfolio <span>Vijay Saharan</span></a>
  <nav aria-label="Site"><a href="{up}index.html"{cur("home")}>Home</a><a href="{up}catalog.html"{cur("catalog")}>All projects</a><a href="{up}catalog.html#status-key">Status key</a><a href="{e(DATA['repository'])}">Repository</a><button type="button" class="theme-btn" id="theme-btn" aria-pressed="false">Dark mode</button></nav>
</header>
<script src="{up}assets/theme.js" defer></script>
<main id="main">
{body}
</main>
<footer class="site">
  <p>Generated by <code>tools/build_explorer.py</code> from <code>catalog/projects.json</code>
  (checks recorded on candidate
  <code>{e(RUN.get('candidate') or 'none')}</code>, {e(RUN.get('date') or 'no date')}). All project data is synthetic, except project 26's optional real-data mode on a public event log.
  No project is used in production; some demos are hosted (Streamlit, GitHub Pages).</p>
  <p>This catalog, its tooling and its reviews were written with AI assistance. <a href="{up}../catalog/AI_ASSISTANCE.md">How AI was used</a>.</p>
</footer>
</body>
</html>
"""


def card(p: dict) -> str:
    s = p["status"]
    attrs = {
        "data-id": p["id"], "data-kind": p["kind"], "data-category": p["category"] or "",
        "data-verification": s["verification"], "data-inference": p["inference"], "data-demo": s["demo"],
        "data-tags": "|".join(p["tags"]),
        "data-search": " ".join(filter(None, [p["id"], p["name"], p["tagline"], p["summary"], p["category"],
                                              p.get("form"), " ".join(p["tags"])])).lower(),
    }
    a = " ".join(f'{k}="{e(v)}"' for k, v in attrs.items())
    tags = "".join(f'<li>{e(t)}</li>' for t in p["tags"])
    return f"""<li class="card" {a}>
  <article>
    <p class="card-meta"><span class="pid">{e(p['id'])}</span> <span>{e(p['kind'])}</span> · <span>{e(p['form'])}</span></p>
    <h3><a href="p/{e(p['slug'])}.html">{e(p['short_name'])}</a></h3>
    <p class="card-cat">{e(p['category'])}</p>
    <p class="card-sum">{e(p['summary'] or p['tagline'])}</p>
    {f'<p class="card-note">Built: {e(p["summary_note"].removeprefix("Built: "))}</p>' if p.get('summary_note') else ''}
    <div class="chips">{chip('verification', s['verification'])}{chip('inference', p['inference'])}{chip('demo', s['demo'])}</div>
    <p class="plain">{e(plain(p))}</p>
    {f'<ul class="tags" aria-label="Tags">{tags}</ul>' if tags else ''}
  </article>
</li>"""


def options(values, label_all) -> str:
    return f'<option value="">{e(label_all)}</option>' + "".join(
        f'<option value="{e(v)}">{e(v)}</option>' for v in values)


def catalog_html() -> str:
    cats = []
    for p in PROJECTS:
        if p["category"] not in cats:
            cats.append(p["category"])
    tags = sorted({t for p in PROJECTS for t in p["tags"]})
    status_key = "".join(
        f"<div><h3>{e(label)}</h3><dl>" + "".join(
            f"<dt>{chip(field, v)}</dt><dd>{e(d)}</dd>" for v, d in desc.items()) + "</dl></div>"
        for field, (label, desc) in LABELS.items())
    by_cat = "".join(
        f'<section class="cat" aria-labelledby="cat-{slugify(c)}"><h3 id="cat-{slugify(c)}">{e(c)} '
        f'<span class="n">{sum(p["category"] == c for p in PROJECTS)}</span></h3><ul>'
        + "".join(f'<li><a href="p/{e(p["slug"])}.html"><span class="pid">{e(p["id"])}</span> {e(p["short_name"])}</a></li>'
                  for p in PROJECTS if p["category"] == c) + "</ul></section>"
        for c in cats)
    kinds = [("case study", sum(p["kind"] == "case study" for p in PROJECTS)),
             ("check", sum(p["kind"] == "check" for p in PROJECTS))]
    body = f"""
<section class="intro">
  <h1>All projects: case studies, prototypes and checks</h1>
  <p class="lede">Every project in the repository, read from its own code and README. Each one takes a failure that
  shows up when AI enters bank operations, shows what the usual approach misses on synthetic data, and runs a
  fix you can execute. These are prototypes on synthetic data, not deployed products{", and none of them runs a language model" if C['real_model_inference'] == 0 else ""}. The status labels say what was checked and what was not.</p>
  <ul class="counts" aria-label="Collection counts">
    <li><strong>{C['projects']}</strong> projects in the repository ({kinds[0][1]} case studies, {kinds[1][1]} checks)</li>
    <li><strong>{C['implemented']}</strong> implemented</li>
    <li><strong>{C['verified_for_stated_scope']}</strong> verified for stated scope</li>
    <li><strong>{C['partially_tested']}</strong> partially tested</li>
    <li><strong>{C['demo_interactive']}</strong> with a no-install demo</li>
    <li><strong>{C['real_model_inference']}</strong> with real model inference</li>
    <li><strong>{C['planned_on_roadmap']}</strong> planned items listed here (the roadmap is kept separately)</li>
  </ul>
  <p class="note">"Verified for stated scope" means <code>tools/check_repo.py</code> passed on candidate
  <code>{e(RUN.get('candidate'))}</code> on {e(RUN.get('date'))}: the step scripts run and the project's unit tests pass,
  plus the checks that apply to it (data regeneration where a generator exists, README numbers against script output);
  each project page lists exactly which. It does not mean tested on real data or with a real model.
  No project in this collection runs a language model; {sum(p['inference'] == 'fixture' for p in PROJECTS)} use stand-in output where a model would sit.
  <a href="#status-key">Status key</a>.</p>
</section>

<section aria-labelledby="find" class="finder">
  <h2 id="find">Find a project</h2>
  <form class="filters" role="search" onsubmit="return false">
    <div class="f-search"><label for="q">Search</label>
      <input id="q" type="search" placeholder="Name, topic or number, e.g. entitlement, payments, 47" autocomplete="off"></div>
    <div><label for="f-category">Category</label><select id="f-category">{options(cats, 'All categories')}</select></div>
    <div><label for="f-kind">Kind</label><select id="f-kind">{options(['case study', 'check'], 'Both kinds')}</select></div>
    <div><label for="f-tag">Tag</label><select id="f-tag">{options(tags, 'Any tag')}</select></div>
    <div><label for="f-verification">Verification</label><select id="f-verification">{options(list(LABELS['verification'][1]), 'Any')}</select></div>
    <div><label for="f-inference">Inference</label><select id="f-inference">{options(list(LABELS['inference'][1]), 'Any')}</select></div>
    <div><label for="f-sort">Sort</label><select id="f-sort"><option value="id">Number</option><option value="name">Name</option><option value="category">Category</option></select></div>
    <div class="f-reset"><button type="button" id="reset">Clear filters</button></div>
  </form>
  <p id="result-count" class="result-count" role="status" aria-live="polite">Showing all {C['projects']} projects.</p>
  <ul class="grid" id="grid">
{''.join(card(p) for p in PROJECTS)}
  </ul>
  <p id="empty" class="empty" hidden>No project matches. Clear a filter or try a shorter search.</p>
</section>

<section id="by-category" aria-labelledby="bycat-h" class="bycat">
  <h2 id="bycat-h">By category</h2>
  <p class="note">Case studies are grouped by the stage they serve, checks by domain, as listed in the repository README.</p>
  <div class="cats">{by_cat}</div>
</section>

<section id="status-key" aria-labelledby="key-h" class="key">
  <h2 id="key-h">Status key</h2>
  <p class="note">Each field is separate. A project can be verified for its stated scope and still use no model:
  the scope is a synthetic dataset and the checks in <code>tools/check_repo.py</code>.</p>
  <div class="key-grid">{status_key}</div>
  <h3>Evidence tags on results</h3>
  <dl class="ev"><dt><span class="ev-tag ev-measured">Measured</span></dt><dd>Printed by a script in the project on its synthetic data.</dd>
  <dt><span class="ev-tag ev-modeled">Modeled</span></dt><dd>Extrapolated from that data with a named assumption.</dd>
  <dt><span class="ev-tag ev-hypothetical">Hypothetical</span></dt><dd>Designed or reasoned about, not built or not measured.</dd></dl>
</section>
<script src="assets/explorer.js" defer></script>
"""
    return page("All projects: AI PM Portfolio", body, 0,
                f"{C['projects']} enterprise AI control prototypes with honest status labels.", "catalog")


def run_record(pid: str, run: dict) -> tuple[dict, list[str]] | None:
    """Header and the excerpt lines of a recorded run (tools/record_runs.py), or None if it can't be found."""
    f = ROOT / "catalog" / "evidence" / "runs" / f"{pid}-{Path(run['script']).stem}.txt"
    if not f.exists():
        return None
    lines = f.read_text(encoding="utf-8").splitlines()
    head = {}
    while lines and lines[0].startswith("# "):
        k, _, v = lines.pop(0)[2:].partition(": ")
        head[k] = v
    hits = [i for i, x in enumerate(lines) if x.startswith(run["from"])]
    if len(hits) != 1:
        return None
    head["file"] = f.name
    return head, lines[hits[0]:hits[0] + int(run["lines"])]


SHORT_INF = {"none": "No AI model runs.", "fixture": "No AI model runs; a stand-in fills the model step.",
             "real self-hosted model": "A real model runs.", "hosted model API": "A hosted model API is called."}


def _spread(total: int, hot: int) -> set[int]:
    """Deterministic, even-looking positions for the highlighted items (no randomness, same on every build)."""
    if hot <= 0:
        return set()
    step = total / hot
    return {int(i * step + step / 2) for i in range(hot)}


def scene_svg(kind: str, total: int, hot: int, label: str, person: bool = False) -> str:
    """One panel of an episode's picture: every item drawn, the problem ones in the warm colour."""
    hot_i = _spread(total, hot)
    parts = []
    if kind == "dots":        # retrieved results
        cols, s = 50, 10
        for i in range(total):
            x, y = (i % cols) * s + 5, (i // cols) * s + 5
            parts.append(f'<circle cx="{x}" cy="{y}" r="4.2" class="h"/>' if i in hot_i else f'<circle cx="{x}" cy="{y}" r="2.6" class="c"/>')
        w, h = cols * s, -(-total // cols) * s
    elif kind == "cards":     # model migrations
        cols, cw, ch, g = 9, 50, 30, 6
        for i in range(total):
            x, y = (i % cols) * (cw + g), (i // cols) * (ch + g)
            if i in hot_i:
                parts.append(f'<rect x="{x}" y="{y}" width="{cw}" height="{ch}" rx="5" class="h"/>'
                             f'<text x="{x + cw / 2}" y="{y + ch / 2 + 4}" class="go">GO</text>')
            else:
                parts.append(f'<rect x="{x + 1}" y="{y + 1}" width="{cw - 2}" height="{ch - 2}" rx="5" class="o"/>')
        w, h = cols * (cw + g) - g, -(-total // cols) * (ch + g) - g
    else:                     # payments past an approver
        cols, s = 52, 9
        off = 70
        for i in range(total):
            x, y = off + (i % cols) * s, (i // cols) * s + 2
            parts.append(f'<rect x="{x}" y="{y}" width="6.5" height="6.5" rx="1.5" class="{"h" if i in hot_i else "c"}"/>')
        rows = -(-total // cols)
        cy = rows * s / 2
        # the approver's chair, with or without a person
        parts.append(f'<g class="chair" transform="translate(8,{cy - 30})"><rect x="6" y="0" width="8" height="40" rx="3"/>'
                     f'<rect x="6" y="32" width="38" height="8" rx="3"/><rect x="38" y="36" width="6" height="24" rx="2"/>'
                     f'<rect x="8" y="36" width="6" height="24" rx="2"/></g>')
        if person:
            parts.append(f'<g class="who" transform="translate(8,{cy - 30})"><circle cx="30" cy="2" r="8"/>'
                         f'<rect x="20" y="12" width="20" height="24" rx="8"/></g>')
        w, h = off + cols * s, max(rows * s + 4, 64)
    return (f'<svg class="scene-svg" viewBox="0 0 {w} {h}" role="img" aria-label="{e(label)}" preserveAspectRatio="xMinYMin meet">'
            + "".join(parts) + "</svg>")


def scene_html(p: dict, st: dict) -> str:
    kind = st.get("scene", "dots")
    total = st["scale"]
    rows = []
    for side, v, lab in (("before", st["b"], st["before_label"]), ("after", st["a"], st["after_label"])):
        desc = f'{lab}: {st[side]} of {total:,} {st["label"]}'
        rows.append(f'<div class="scene-row {side}"><p class="scene-l"><span>{e(lab)}</span> <strong>{e(st[side])}</strong></p>'
                    f'{scene_svg(kind, total, v, desc, person=(side == "after"))}</div>')
    of = f' <span class="of">of {e(st["of"])}</span>' if st.get("of") else ""
    return f"""<figure class="scene">
  <p class="stat-n"><span class="n-before">{e(st["before"])}</span><span class="arrow" aria-hidden="true">&rarr;</span><span class="n-after">{e(st["after"])}</span>{of}</p>
  <figcaption class="stat-l">{e(st["label"])}</figcaption>
  {"".join(rows)}
  <p class="stat-src">Synthetic data. Each mark is one item; the warm ones are the problem, and their positions are illustrative. Counts measured by the project&#8217;s own script. {e(SHORT_INF.get(p["inference"], ""))}{(" " + e(st["note"])) if st.get("note") else ""}</p>
</figure>"""


def lead_sentence(text: str) -> str:
    """The first sentence in bold, the rest plain: the honest headline of a status first."""
    head, sep, rest = text.partition(". ")
    return f"<strong>{e(head + (sep.strip() if sep else ''))}</strong> {e(rest)}" if sep else f"<strong>{e(text)}</strong>"


def stat_of(p: dict, st: dict) -> dict | None:
    """The big before-and-after numbers for an episode, or None. Each number is checked by
    tools/validate_catalog.py to appear in the measured result it names."""
    if not st:
        return None
    to_i = lambda v: int(str(v).replace(",", ""))
    scale = to_i(st.get("of") or max(to_i(st["before"]), to_i(st["after"])) or 1)
    return {**st, "b": to_i(st["before"]), "a": to_i(st["after"]), "scale": max(scale, 1)}


def bar(v: int, scale: int, cls: str, label: str, shown: str) -> str:
    w = 0 if v == 0 else max(0.8, 100 * v / scale)
    return (f'<div class="bar {cls}"><span class="bar-l">{e(label)}</span>'
            f'<span class="bar-t"><span class="bar-f" style="width:{w:.1f}%"></span></span>'
            f'<span class="bar-v">{e(shown)}</span></div>')


# The bank landscape on the front page: a fictional bank drawn as districts, with each story stop pinned where it happens.
# Positions are layout only; names are generic functions of a bank, not any real institution.
DISTRICTS = {
    "consumer":   ("Consumer and cards", 30, 96, 225, 132),
    "wealth":     ("Wealth management", 270, 96, 225, 132),
    "lending":    ("Commercial lending", 510, 96, 225, 132),
    "payments":   ("Payments", 750, 96, 220, 132),
    "risk":       ("Risk and compliance", 30, 262, 300, 132),
    "modelrisk":  ("Model and AI governance", 345, 262, 300, 132),
    "policy":     ("Policies and knowledge", 660, 262, 310, 132),
    "ops":        ("Payment and back-office operations", 30, 428, 460, 112),
    "data":       ("Data and documents", 505, 428, 465, 112),
}
# The same bank for a phone: two columns, the tour's districts first, nothing to scroll.
NARROW = {
    "data": (10, 40, 185, 120), "modelrisk": (205, 40, 185, 120),
    "ops": (10, 170, 185, 120), "policy": (205, 170, 185, 120),
    "lending": (10, 300, 185, 120), "payments": (205, 300, 185, 120),
    "consumer": (10, 430, 185, 90), "wealth": (205, 430, 185, 90),
    "risk": (10, 530, 380, 80),
}
NARROW_LABEL = {"ops": "Payment operations", "modelrisk": "Model risk and AI", "policy": "Policies"}


def _skyline(x: int, y: int, w: int, h: int, seed: int) -> str:
    """A few buildings along the bottom of a district: a fixed pattern, no randomness."""
    out, cx, i = [], x + 14, 0
    heights = [0.34, 0.52, 0.28, 0.44, 0.6, 0.3, 0.4, 0.5, 0.26, 0.46]
    while cx < x + w - 30:
        bw = 18 + ((seed + i) % 3) * 6
        bh = int((h - 40) * heights[(seed + i) % len(heights)] * 0.8)
        out.append(f'<rect class="bld" x="{cx}" y="{y + h - 8 - bh}" width="{bw}" height="{bh}" rx="2"/>')
        cx += bw + 7
        i += 1
    return "".join(out)


def landscape_svg(stops: list[dict], narrow: bool = False) -> str:
    vb = "0 0 400 620" if narrow else "0 0 1000 560"
    sid = "n" if narrow else "w"
    parts = [f'<svg class="land land-{sid}" viewBox="{vb}" aria-labelledby="land-t{sid} land-d{sid}">',
             f'<title id="land-t{sid}">A fictional bank, drawn as a map of its functions</title>',
             f'<desc id="land-d{sid}">{e(" ".join(s["desc"] for s in stops))}</desc>']
    geo = {}
    for n, (key, (label, x, y, w, h)) in enumerate(DISTRICTS.items()):
        if narrow:
            x, y, w, h = NARROW[key]
            label = NARROW_LABEL.get(key, label)
        geo[key] = (label, x, y, w, h)
    if not narrow:
        for yy in (244, 410):
            parts.append(f'<path class="road" d="M20 {yy} H980"/>')
        parts.append('<g class="people">' + "".join(
            f'<circle cx="{40 + i * 40}" cy="34" r="7"/><rect x="{32 + i * 40}" y="43" width="16" height="20" rx="7"/>' for i in range(24))
            + '</g><text class="tier" x="30" y="86">Customers and staff</text>')
    else:
        parts.append('<text class="tier" x="10" y="26">A fictional bank, synthetic data</text>')
    on = {s["place"] for s in stops}
    for n, (key, (label, x, y, w, h)) in enumerate(geo.items()):
        st = [s for s in stops if s["place"] == key]
        state = st[0]["state"] if st else ""
        cls = "dist" + (" lit" if state == "built" else "") + (" found" if state == "foundation" else "") \
            + (" planned" if state == "planned" else "") + ("" if key in on else " quiet")
        inner = (f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14"/>'
                 f'<text class="dl" x="{x + 14}" y="{y + 28}">{e(label)}</text>{_skyline(x, y, w, h, n)}')
        if state == "planned":
            cx, cy = x + w - 58, y + 40
            inner += (f'<g class="crane"><path d="M{cx} {cy + 64} V{cy} H{cx + 46} M{cx} {cy + 10} L{cx + 14} {cy} M{cx + 38} {cy} V{cy + 26}"/>'
                      f'<rect x="{cx + 32}" y="{cy + 26}" width="12" height="9" rx="1"/></g>')
        if st:
            s = st[0]
            mx, my = x + w - 26, y + 26
            if s["mark"]:
                inner += f'<circle class="pin" cx="{mx}" cy="{my}" r="17"/><text class="pin-n" x="{mx}" y="{my + 6}">{e(s["mark"])}</text>'
            if s.get("hook"):
                inner += f'<text class="hook" x="{x + 14}" y="{y + (48 if narrow else 54)}">{e(s["hook"])}</text>'
            if s.get("tag"):
                tw = (12 + 7.2 * len(s["tag"])) if narrow else (16 + 10 * len(s["tag"]))
                tx, ty = (x + 10, y + h - 38) if narrow else (x + 14, y + h - 44)
                inner += (f'<rect class="tagbox" x="{tx}" y="{ty}" width="{tw}" height="{28 if narrow else 32}" rx="{14 if narrow else 16}"/>'
                          f'<text class="tag" x="{tx + tw / 2}" y="{ty + (19 if narrow else 22)}">{e(s["tag"])}</text>')
            parts.append(f'<a href="#{s["anchor"]}" class="{cls}" aria-label="{e(s["desc"])}">{inner}</a>')
        else:
            parts.append(f'<g class="{cls}">{inner}</g>')
    if not narrow:
        parts.append('<text class="synth" x="970" y="86" text-anchor="end">Synthetic data · every number from a project&#8217;s own script</text>')
    parts.append("</svg>")
    return "".join(parts)


def pipeline_svg(steps: list[dict]) -> str:
    """The foundation's flow as a strip of steps; a step whose requirement is unmet is drawn dashed and says so."""
    if not steps:
        return ""
    w, h, gap = 340, 62, 26
    out = [f'<svg class="pipe" viewBox="0 0 {w} {len(steps) * (h + gap) - gap}" role="img" aria-label="{e("; ".join(st["label"] + (" (" + st["state"] + ")" if st.get("state") else "") for st in steps))}">']
    for i, st in enumerate(steps):
        y = i * (h + gap)
        bad = bool(st.get("state"))
        out.append(f'<rect class="{"step bad" if bad else "step"}" x="1" y="{y + 1}" width="{w - 2}" height="{h - 2}" rx="12"/>'
                   f'<text class="st" x="{w / 2}" y="{y + (27 if bad else 37)}">{e(st["label"])}</text>'
                   + (f'<text class="ss" x="{w / 2}" y="{y + 49}">{e(st["state"])}</text>' if bad else "")
                   + (f'<path class="arr" d="M{w / 2} {y + h + 3} v{gap - 8} m-6 -7 l6 7 l6 -7"/>' if i < len(steps) - 1 else ""))
    out.append("</svg>")
    return "".join(out)


def front_html() -> str:
    fp = DATA.get("featured_path") or {}
    lab = DATA.get("lab") or {}
    nxt_build = fp.get("next_build") or {}
    items_l = [it for it in fp.get("items", []) if it["id"] in BY_ID]

    def result_p(p: dict, starts: str | None) -> str:
        hits = [x for x in p["results"] if x["text"].startswith(starts or "\0")]
        if len(hits) != 1:
            return ""
        x = hits[0]
        return (f'<p class="f-result"><span class="ev-tag ev-{e(x["evidence"] or "untagged")}">'
                f'{e(EVIDENCE_LABEL.get(x["evidence"], "Untagged"))}</span> {e(x["text"])}</p>')

    stops = []
    for i, it in enumerate(items_l):
        st = stat_of(BY_ID[it["id"]], it.get("stat")) or {}
        stops.append({"place": it.get("place", "data"), "state": "built", "anchor": f"ep-{i + 1}", "mark": str(i + 1),
                      "tag": f'{st.get("before", "")} → {st.get("after", "")}' if st else "", "hook": it.get("map_label", ""),
                      "desc": f'Stop {i + 1}, {DISTRICTS[it.get("place", "data")][0]}: {it.get("capability", "")}.'})
    if lab:
        stops.append({"place": lab.get("place", "policy"), "state": "foundation", "anchor": "lab", "mark": "F",
                      "tag": lab.get("state", ""), "hook": lab.get("map_label", ""), "desc": f'The foundation, {DISTRICTS[lab.get("place", "policy")][0]}: {lab["name"]}, {lab["state"]}.'})
    if nxt_build:
        stops.append({"place": nxt_build.get("place", "lending"), "state": "planned", "anchor": "next", "mark": "",
                      "tag": "", "hook": "being built", "desc": f'Next, {DISTRICTS[nxt_build.get("place", "lending")][0]}: {nxt_build.get("title", "")}, being built.'})

    def episode(n: int, it: dict) -> str:
        p = BY_ID[it["id"]]
        s = p["status"]
        st = stat_of(p, it.get("stat"))
        bits = []
        t = (p.get("artifacts") or {}).get("tests") or 0
        if t:
            bits.append(f"{t} unit test{'s' if t != 1 else ''}")
        k = len(p["related"].get("built_on_by") or [])
        if k:
            bits.append(f"named as a source by {k} other project{'s' if k != 1 else ''}")
        run_html = ""
        rec = run_record(p["id"], it["run"]) if it.get("run") else None
        if rec:
            h, ex = rec
            libs = "standard library only" if not p["technology"].get("third_party_imports") else "see the project's requirements"
            cmd = f"$ cd {p['slug']}\n$ python3 {it['run']['script']}\n...\n"
            run_html = f"""<figure class="term">
  <figcaption>Run it yourself: Python 3.9 or later, {e(libs)}</figcaption>
  <pre tabindex="0" aria-label="{e(p["short_name"])}: command and an excerpt of its recorded output"><code>{e(cmd + chr(10).join(ex))}</code></pre>
  <p class="small">Excerpt, as printed. Recorded {e(h.get("date", ""))} at commit {e(h.get("commit", ""))}, Python {e(h.get("python", ""))}, {e(h.get("seconds", ""))} s.
  <a href="../catalog/evidence/runs/{e(h["file"])}">Full output</a></p>
</figure>"""
        place = DISTRICTS[it.get("place", "data")][0]
        return f"""<article class="stop" id="ep-{n}" aria-labelledby="ep-{n}-h">
  <div class="wrap stop-grid">
    <div class="stop-text">
      <p class="stop-k"><span class="stop-pin" aria-hidden="true">{n}</span> Stop {n} of {len(items_l)} · {e(place)}</p>
      <h3 class="stop-title" id="ep-{n}-h">{e(it.get("capability") or "")}</h3>
      <p class="stop-process">{e(it.get("process") or "")}</p>
      <div class="chips">{chip('verification', s['verification'])}{chip('inference', p['inference'])}{chip('demo', s['demo'])}</div>
    </div>
    {scene_html(p, st) if st else ""}
  </div>
  <div class="wrap">
    <details class="evidence" id="ev-{n}">
      <summary>Still open, the full story and the evidence</summary>
      <h4>Still open</h4>
      <p>{e(it.get("limit") or "")}</p>
      <h4>What was built</h4>
      <p><a href="p/{e(p["slug"])}.html"><span class="pid">{e(p["id"])}</span> {e(p["short_name"])}</a>, {e(it.get("built") or "")}</p>
      <h4>The stakes</h4>
      <p>{e(it["why"])}</p>
      {run_html}
      <h4>What the run showed</h4>
      {result_p(p, it.get("result_starts"))}
      <h4>Known miss</h4>
      {result_p(p, it.get("miss_starts"))}
      <p class="plain">{e(plain(p))}{(" " + e("; ".join(bits)).capitalize() + ".") if bits else ""}</p>
      <p><a href="p/{e(p["slug"])}.html">Read the full {e(p["short_name"])} page</a></p>
    </details>
  </div>
</article>"""

    episodes = "".join(episode(i + 1, it) for i, it in enumerate(items_l))

    lab_html = ""
    if lab:
        lab_html = f"""
<section id="lab" aria-labelledby="lab-h" class="stop foundation">
  <div class="wrap stop-grid">
  <div>
    <p class="stop-k"><span class="stop-pin" aria-hidden="true">F</span> The foundation · {e(DISTRICTS[lab.get("place", "policy")][0])}</p>
    <h2 id="lab-h" class="stop-title">In progress: engineering lab</h2>
    <p class="lab-name">{e(lab["name"])}</p>
    <p class="stop-process">{e(lab["purpose"])}</p>
    <p class="lab-status"><span class="stamp">{e(lab["state"])}</span>
    <span class="small">As of {e(lab["as_of"])}. Unlike the stops above, real models run here; that does not mean it works yet.</span></p>
  </div>
  {pipeline_svg(lab.get("pipeline") or [])}
  </div>
  <div class="wrap">
    <details class="evidence" id="lab-more">
      <summary>The full status: where it stands, evidence still required, the open trade-off, how the models run</summary>
      <p class="lab-lead">{lead_sentence(lab["status"])}</p>
      <dl class="lab-dl">
        <div><dt>Evidence still required</dt><dd>{e(lab["needed"])}</dd></div>
        <div><dt>Unresolved trade-off</dt><dd>{e(lab["tradeoff"])}</dd></div>
        <div><dt>Real model execution</dt><dd>{e(lab["real_model"])}</dd></div>
      </dl>
      <p class="small">Source: {e(lab["source"])}. {f'<a href="{e(lab["link"])}">{e(lab.get("link_text") or "Workbench status record")}</a>' if lab.get("link") else ""}</p>
    </details>
  </div>
</section>"""
    next_html = ""
    if nxt_build:
        next_html = f"""
<section id="next" aria-labelledby="next-h" class="stop next">
  <div class="wrap stop-grid">
  <div>
    <p class="stop-k"><span class="stop-pin planned" aria-hidden="true"></span> Next · {e(DISTRICTS[nxt_build.get("place", "lending")][0])}</p>
    <h2 id="next-h" class="stop-title">{e(nxt_build.get("title") or "")}</h2>
    <p class="stop-process">{e(nxt_build.get("text") or "")}</p>
  </div>
  <svg class="crane-big" viewBox="0 0 300 200" aria-hidden="true"><path d="M60 190 V30 H250 M60 50 L100 30 M210 30 V100"/><rect x="195" y="100" width="30" height="22" rx="3"/>
  <rect class="site" x="20" y="150" width="260" height="40" rx="6"/></svg>
  </div>
</section>"""

    real = C['real_model_inference']
    order = sorted(PROJECTS, key=lambda q: (q["status"]["verification"] != "verified for stated scope", q["id"]))
    tiles = "".join('<span class="t t-full"></span>' if q["status"]["verification"] == "verified for stated scope"
                    else '<span class="t t-part"></span>' for q in order)
    body = f"""
<section class="hero" aria-labelledby="hero-h">
  <div class="wrap hero-grid">
    <div class="hero-text">
      <h1 id="hero-h">Enterprise AI: product judgment, engineering discipline, and evidence.</h1>
      <p class="lede">I build and evaluate AI workflow prototypes, documenting the architecture, trade-offs, test results, and limitations.</p>
      {f'<p class="opening">{e(fp["opening"].format(projects=C["projects"]))}</p>' if fp.get("opening") else ""}
      <p class="actions"><a class="btn" href="#ep-1">Start the tour</a><a class="btn ghost" href="catalog.html">Explore all projects</a></p>
    </div>
    <figure class="land-fig">
      {landscape_svg(stops)}{landscape_svg(stops, narrow=True)}
      <figcaption><ul class="lgl"><li><span class="lg lit"></span> Built; its counts come from its own script</li><li><span class="lg found"></span> The foundation: real models, evaluation incomplete</li><li><span class="lg plan"></span> Being built</li></ul>
      A fictional bank. Every stop runs on synthetic data{"; no AI model runs in the numbered stops" if all(BY_ID[i["id"]]["inference"] in ("none", "fixture") for i in items_l) else ""}.</figcaption>
    </figure>
  </div>
</section>

<section id="selected" aria-labelledby="sel-h" class="tour">
  <div class="wrap"><h2 id="sel-h" class="tour-h">The tour: where AI breaks inside a bank, stop by stop</h2></div>
  {episodes}
</section>
{lab_html}
{next_html}

<section aria-labelledby="all-h" class="library">
  <div class="wrap lib-grid">
    <div class="lib-viz">
      <p class="lib-n" aria-hidden="true">{C['projects']}</p>
      <div class="tiles" role="img" aria-label="{C['projects']} projects: {C['verified_for_stated_scope']} with unit tests and repository checks passing, {C['partially_tested']} with repository checks passing">{tiles}</div>
      <p class="legend"><span class="legend-i"><span class="t t-full"></span> unit tests and checks pass</span> <span class="legend-i"><span class="t t-part"></span> checks pass, no unit tests</span></p>
    </div>
    <div>
      <h2 id="all-h">The digging: every project, nothing removed</h2>
      <p>{sum(p['kind'] == 'case study' for p in PROJECTS)} case studies and {sum(p['kind'] == 'check' for p in PROJECTS)} checks, each with the same status labels.
      {C['verified_for_stated_scope']} pass their unit tests and repository checks on synthetic data, {C['partially_tested']} pass the repository checks without unit tests,
      and {("none runs a real AI model" + (" (the foundation does)" if lab else "")) if real == 0 else str(real) + " run a real AI model"}.</p>
      <p class="actions"><a class="btn" href="catalog.html">Explore all projects</a><a class="btn ghost" href="catalog.html#status-key">How the labels are set</a></p>
      <details class="evidence about"><summary>Why these stops</summary><p>{e(fp.get("about") or "")}</p>
      <p class="small">For engineering review: <a href="../catalog/WALKTHROUGH.md">a walkthrough of the catalog tooling</a>,
      <a href="../catalog/schema.md">how every field is derived</a> and <a href="../{e(RUN.get('log', ''))}">the recorded check run</a>.</p></details>
    </div>
  </div>
</section>
"""
    return page("Vijay Saharan: AI PM Portfolio", body, 0,
                "Enterprise AI product judgment, engineering discipline and evidence: a tour of where AI breaks inside a bank, stop by stop.", "home")


def rel_list(ids: list[str], label: str) -> str:
    if not ids:
        return ""
    items = "".join(f'<li><a href="{e(BY_ID[i]["slug"])}.html"><span class="pid">{e(i)}</span> {e(BY_ID[i]["short_name"])}</a>'
                    f' <span class="muted">{e(BY_ID[i]["kind"])}</span></li>' for i in ids)
    return f"<h3>{e(label)}</h3><ul class=\"rel\">{items}</ul>"


def workflow_visual(p: dict) -> str:
    steps = p["workflow"]["steps"]
    if not steps:
        return "<p class=\"muted\">No step scripts found.</p>"
    names = ["Status quo", "Common approach", "Where it fails", "With the fix"]
    items = "".join(
        f'<li><span class="step-n">Step {i + 1}</span><span class="step-role">{e(names[i] if i < 4 else "")}</span>'
        f'<code>{e(s["file"])}</code><span class="step-doc">{e(s["summary"] or "No docstring")}</span></li>'
        for i, s in enumerate(steps))
    return f'<ol class="flow" aria-label="Step scripts in order">{items}</ol>'


def project_html(p: dict) -> str:
    s, a, t, w = p["status"], p["artifacts"], p["technology"], p["workflow"]
    up = "../../"
    undoc = '<p class="undoc">Not documented as a separate field in the README.</p>'
    results = "".join(
        f'<li><span class="ev-tag ev-{e(r["evidence"] or "none")}">{e(EVIDENCE_LABEL[r["evidence"]])}</span> {e(r["text"])}</li>'
        for r in p["results"]) or "<li>No tagged results found in the executive summary.</li>"
    limits = "".join(f"<li>{e(l)}</li>" for l in p["limitations"])
    limits_html = f"<ul>{limits}</ul>" if limits else (
        '<p class="undoc">No limitations section was found to extract. The README may state limits in its prose; '
        'read it before relying on this project. (Its Step 3 lists the deficiencies of the baseline approach, which is not the same thing.)</p>')
    docs = []
    for key, label in [("prd", "Product requirements (PRD.md)"), ("architecture", "Architecture (ARCHITECTURE.md)"),
                       ("readme", "Full README")]:
        if a.get(key):
            docs.append(f'<li><a href="{e(DATA["repository"])}/blob/main/{e(a[key])}">{e(label)}</a></li>')
    if a.get("github_action"):
        docs.append(f'<li><a href="{e(DATA["repository"])}/tree/main/{e(a["github_action"])}">GitHub Action (staged, not published)</a></li>')
    if a.get("agent_skill"):
        docs.append(f'<li><a href="{e(DATA["repository"])}/tree/main/{e(a["agent_skill"])}">Agent Skill (staged, not published)</a></li>')
    demos = []
    if a.get("demo_html"):
        demos.append(f'<a class="btn" href="{up}{e(a["demo_html"])}">Open the static demo</a>')
    for d in p["links"]["external_demos"]:
        demos.append(f'<a class="btn ghost" href="{e(d["url"])}">{e(d["label"])} <span class="muted">(external, link not checked)</span></a>')
    run = []
    if w["tool_command"]:
        run.append(f"<p>One command, from the repository root:</p><pre><code>{e(w['tool_command'])}</code></pre>")
    if w["steps"]:
        cmds = "\n".join(f"python3 {Path(st['file']).name}" for st in w["steps"])
        run.append(f"<p>The four-step walkthrough:</p><pre><code>git clone {e(DATA['repository'])}\ncd ai-pm-portfolio/{e(p['slug'])}/src\n{e(cmds)}</code></pre>")
    if t["third_party_imports"]:
        run.append(f"<p>The scripts need third-party packages: <code>{e(', '.join(t['third_party_imports']))}</code>"
                   + (f" (<code>src/requirements.txt</code>: {e(', '.join(t['requirements_txt']))})" if t["requirements_txt"] else "") + ".</p>")
    else:
        run.append("<p>The step scripts use the Python standard library only"
                   + (f"; the Streamlit app needs <code>src/requirements.txt</code> ({e(', '.join(t['requirements_txt']))})" if t["requirements_txt"] else "")
                   + ".</p>")
    notes = "".join(f"<li><code>{e(n)}</code></li>" for n in s["verification_notes"])
    flow_img = (f'<figure><img src="{up}{e(a["flow_svg"])}" alt="Flow diagram for {e(p["short_name"])}, drawn by the author">'
                f'<figcaption>Flow diagram from <code>{e(a["flow_svg"])}</code>, drawn by the author. The step list above is read from the code.</figcaption></figure>') if a.get("flow_svg") else ""
    rel = p["related"]
    related = (rel_list(rel["builds_on"], "Builds on") + rel_list(rel["built_on_by"], "Built on by")
               + rel_list([i for i in rel["cross_referenced"] if i not in rel["builds_on"] + rel["built_on_by"]], "Linked from its README")
               + rel_list([i for i in rel["same_category"] if i not in rel["cross_referenced"] + rel["built_on_by"]][:8], f"Same category: {p['category']}"))
    i = PROJECTS.index(p)
    prev_p, next_p = PROJECTS[i - 1] if i else None, PROJECTS[i + 1] if i + 1 < len(PROJECTS) else None
    pager = ('<nav class="pager" aria-label="Previous and next project">'
             + (f'<a rel="prev" href="{e(prev_p["slug"])}.html">← {e(prev_p["id"])} {e(prev_p["short_name"])}</a>' if prev_p else "<span></span>")
             + (f'<a rel="next" href="{e(next_p["slug"])}.html">{e(next_p["id"])} {e(next_p["short_name"])} →</a>' if next_p else "")
             + "</nav>")
    body = f"""
<nav class="crumbs" aria-label="Breadcrumb"><a href="../catalog.html">All projects</a> / <a href="../catalog.html#cat-{slugify(p['category'])}">{e(p['category'])}</a> / {e(p['id'])}</nav>
<article class="project">
<header class="p-head">
  <p class="card-meta"><span class="pid">{e(p['id'])}</span> {e(p['kind'])} · {e(p['form'])}</p>
  <h1>{e(p['name'])}</h1>
  <p class="lede">{e(p['tagline'])}</p>
  <div class="chips">{chip('implementation', s['implementation'])}{chip('verification', s['verification'])}{chip('inference', p['inference'])}{chip('demo', s['demo'])}</div>
  <p class="plain">In plain terms: {e(plain(p, ("implementation", "verification", "inference", "demo")))} <a href="../catalog.html#status-key">How the labels are set</a>.</p>
  <p class="muted small">Last verified {e(s['last_verified'] or 'never')} on candidate <code>{e(s['candidate'] or 'none')}</code>. Data: {e(p['data'])}.</p>
  <div class="actions">{''.join(demos)}<a class="btn ghost" href="{e(p['links']['source'])}">Source code</a></div>
</header>

<div class="p-body">
<section aria-labelledby="h-problem"><h2 id="h-problem">Problem and intended user</h2>
  <p>{e(p['problem'])}</p>
  <h3>Intended user</h3>{f"<p>{e(p['intended_user'])}</p>" if p['intended_user'] else undoc}
</section>

<section aria-labelledby="h-what"><h2 id="h-what">Product as designed</h2>
  <p class="muted small">The README's product description. Parts of it may be designed rather than built. The next section lists what the scripts in this folder run; the limitations section and the README say what is not built.</p>
  <p>{e(p['product_as_designed'])}</p>
  {f"<p class='muted'>Repository index summary: {e(p['summary'])}</p>" if p['summary'] else ''}
  {f"<p class='note'><strong>What is built:</strong> {e(p['summary_note'].removeprefix('Built: '))}</p>" if p.get('summary_note') else ''}
</section>

<section aria-labelledby="h-flow"><h2 id="h-flow">What the code runs</h2>
  {'<p class="note">Where a step below mentions a model, it uses stand-in output: no model runs in this project (see Technology and model use).</p>' if p['inference'] == 'fixture' else ''}
  <p>Inputs are the synthetic files in <code>{e(p['slug'])}/data/</code>; outputs are what each script prints
  {('and what the tool writes') if w['tool_command'] else ''}. Each step's docstring summary, read from the code:</p>
  {workflow_visual(p)}
  {flow_img}
</section>

<section aria-labelledby="h-results"><h2 id="h-results">Results</h2>
  <p class="muted">Copied from the README's executive summary with its own evidence tags. These are results on synthetic data the author generated.</p>
  <ul class="results">{results}</ul>
</section>

<section aria-labelledby="h-tech"><h2 id="h-tech">Technology and model use</h2>
  <dl class="facts">
    <dt>Language</dt><dd>{e(t['language'])}</dd>
    <dt>Third-party imports, scripts and tool</dt><dd>{e(', '.join(t['third_party_imports']) or 'none (standard library only)')}</dd>
    <dt>Streamlit app</dt><dd>{('yes, <code>src/app.py</code>, importing ' + e(', '.join(t['app_third_party_imports']) or 'nothing third-party')) if t['streamlit_app'] else 'no'}</dd>
    {f"<dt>Not declared in requirements.txt</dt><dd>{e(', '.join(t['undeclared_imports']))} (install by hand)</dd>" if t.get('undeclared_imports') else ''}
    <dt>Model inference</dt><dd>{chip('inference', p['inference'])}<br><span class="small">{e(p['inference_evidence'])}</span></dd>
  </dl>
</section>

<section aria-labelledby="h-run"><h2 id="h-run">Run it</h2>{''.join(run)}</section>

<section aria-labelledby="h-tests"><h2 id="h-tests">Tests and evidence</h2>
  <dl class="facts">
    <dt>Unit tests</dt><dd>{a['tests'] or 'none'}{' test functions in <code>tests/</code>' if a['tests'] else ''}</dd>
    <dt>Repository check</dt><dd>{chip('verification', s['verification'])}<br><span class="small">{e(s['verification_scope'])}</span></dd>
    <dt>Evidence log</dt><dd><a href="{up}{e(RUN.get('log', ''))}"><code>{e(RUN.get('log', 'none'))}</code></a></dd>
  </dl>
  {f'<p>Notes from the check log:</p><ul>{notes}</ul>' if notes else ''}
  {f'<h3>Documents</h3><ul>{"".join(docs)}</ul>' if docs else ''}
</section>

<section aria-labelledby="h-limits"><h2 id="h-limits">Limitations</h2>{limits_html}</section>

<section aria-labelledby="h-rel"><h2 id="h-rel">Related projects</h2>{related or '<p class="muted">None found.</p>'}</section>
</div>
</article>
{pager}
"""
    return page(f"{p['id']} {p['short_name']}: AI PM Portfolio", body, 1, p["tagline"] or p["name"])


def main() -> None:
    (OUT / "p").mkdir(parents=True, exist_ok=True)
    (OUT / "index.html").write_text(front_html(), encoding="utf-8")
    (OUT / "catalog.html").write_text(catalog_html(), encoding="utf-8")
    keep = set()
    for p in PROJECTS:
        f = OUT / "p" / f"{p['slug']}.html"
        f.write_text(project_html(p), encoding="utf-8")
        keep.add(f.name)
    for f in (OUT / "p").glob("*.html"):
        if f.name not in keep:
            f.unlink()
    print(f"wrote explorer/index.html, explorer/catalog.html and {len(keep)} project pages")


if __name__ == "__main__":
    main()
