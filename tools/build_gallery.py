"""Build apps/index.html and the app list in README.md.

The gallery is the same page the apps use on your machine, with recorded runs in place of a connected engine.

    python3 tools/build_gallery.py           write both
    python3 tools/build_gallery.py --check   fail if either is out of date
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine.body import discover  # noqa: E402
from engine.server import page  # noqa: E402


GROUPS = ("Lending", "Commercial real estate", "Customers and small business", "Payments and treasury", "Fraud and disputes",
          "Agents and tools", "Guardrails and security", "Evals and releases", "AI cost and cloud", "Governance and audit")


def readme(apps):
    """README.md with the grouped list of apps between its two markers."""
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    top, rest = text.split("-->\n", 1)
    out = []
    for g in GROUPS:
        mine = [a for a in apps.values() if a.group == g]
        if not mine:
            continue
        out.append("### %s (%d)\n" % (g, len(mine)))
        out += ["- %s [**%s**](%s/): %s" % (a.emoji, a.name, a.folder.relative_to(ROOT).as_posix(), a.line) for a in mine]
        out.append("")
    unknown = {a.group for a in apps.values()} - set(GROUPS)
    if unknown:
        sys.exit("unknown group: " + ", ".join(sorted(unknown)))
    return top + "-->\n\n" + "\n".join(out) + "\n<!-- apps:end -->" + rest.split("<!-- apps:end -->", 1)[1]


def build():
    apps = dict(sorted(discover().items()))
    recorded = {}
    for i in list(apps):
        f = ROOT / "apps" / "runs" / (i + ".json")
        if not f.exists():
            print("no recorded run yet, left out of the gallery: " + i)
            del apps[i]
            continue
        rec = json.loads(f.read_text(encoding="utf-8"))
        recorded[i] = {"outcomes": [r["events"][-1]["kind"] for r in rec["runs"]]}
    return {ROOT / "apps" / "index.html": page(apps, recorded=recorded), ROOT / "README.md": readme(apps)}


if __name__ == "__main__":
    for path, text in build().items():
        name = path.relative_to(ROOT)
        if "--check" not in sys.argv:
            path.write_text(text, encoding="utf-8")
            print("wrote %s" % name)
        elif not path.exists() or path.read_text(encoding="utf-8") != text:
            sys.exit("%s is out of date. Run python3 tools/build_gallery.py" % name)
        else:
            print("%s is up to date" % name)
