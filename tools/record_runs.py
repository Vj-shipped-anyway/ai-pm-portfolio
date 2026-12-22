"""Run each selected project's demo script and keep its full output as a dated record.

The front page shows a short excerpt from these records, so the output a reader sees is the
output a script printed, never retyped. Run from the repository root:

    python3 tools/record_runs.py

Writes catalog/evidence/runs/<id>-<script>.txt: a header (command, commit, date, Python,
seconds, exit code), then the script's standard output exactly as printed.
"""
from __future__ import annotations

import datetime
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "catalog" / "evidence" / "runs"


def main() -> int:
    over = json.loads((ROOT / "catalog" / "overrides.json").read_text(encoding="utf-8"))
    manifest = json.loads((ROOT / "catalog" / "projects.json").read_text(encoding="utf-8"))
    slug = {p["id"]: p["slug"] for p in manifest["projects"]}
    commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True,
                            text=True, check=True).stdout.strip()
    RUNS.mkdir(parents=True, exist_ok=True)
    bad = 0
    for it in over["_featured_path"]["items"]:
        run = it.get("run")
        if not run:
            continue
        folder = ROOT / slug[it["id"]]
        t0 = time.monotonic()
        r = subprocess.run([sys.executable, run["script"]], cwd=folder, capture_output=True, text=True)
        secs = time.monotonic() - t0
        name = f'{it["id"]}-{Path(run["script"]).stem}.txt'
        head = (f"# command: cd {slug[it['id']]} && python3 {run['script']}\n"
                f"# commit: {commit}\n# date: {datetime.date.today().isoformat()}\n"
                f"# python: {platform.python_version()}\n# seconds: {secs:.1f}\n# exit: {r.returncode}\n")
        (RUNS / name).write_text(head + r.stdout, encoding="utf-8")
        print(f"{'ok  ' if r.returncode == 0 else 'FAIL'} {name}  {secs:.1f}s")
        bad += r.returncode != 0
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
