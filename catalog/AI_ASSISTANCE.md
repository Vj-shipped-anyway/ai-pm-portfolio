# How AI was used in this repository

The 77 projects in this repository predate the catalog and the explorer: every project folder was first committed
by 2026-10-24, and the catalog's first commit is from 2026-12-18.

The catalog tooling (`tools/build_catalog.py`, `tools/build_explorer.py`, `tools/validate_catalog.py`), the
manifest it generates, the explorer site, `catalog/INVENTORY.md`, `catalog/WALKTHROUGH.md` and the review records in
`catalog/evidence/` were written by Claude (Anthropic), an AI assistant, working on Vijay Saharan's instructions.
Claude also made small corrections inside project files where a result label overstated the evidence (for example,
project 03's after-triage accuracy is now tagged modeled); each is listed in `catalog/schema.md`. Vijay reviews and
approves each publication of this site.

The accuracy reviews recorded in `catalog/schema.md` were run by separate Claude sessions. They share a model family
with the author, so their blind spots are correlated: they are AI review, not independent validation, and no person
has reviewed the catalog field by field. The status labels come from recorded checks and quoted sentences in the
repository; where a review found a label wrong, the label was corrected against that evidence and the change is
recorded.

The apps with a language model inside were also written by Claude on Vijay's instructions: every `llm_app.py`, the
`engine/` package, `run.py`, `tools/build_gallery.py`, `tools/check_apps.py`, `tools/attack_apps.py`, the gallery in `apps/` and the front page
`README.md`. The apps reuse the projects' own code, which was not changed for them. The model answers in `apps/runs/` were
not written by Claude or by a person: they are the unedited replies of Qwen2.5-7B-Instruct, run on an ordinary computer.
