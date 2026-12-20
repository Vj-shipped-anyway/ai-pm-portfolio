# Catalog walkthrough: how the project explorer is built and kept honest

This is a 20-minute guided tour of the catalog tooling, for the repository owner
or a reviewer who wants to change a label and know the change is safe. Each
exercise was run on this branch, and the output shown is what it printed.

## The pipeline in one picture

```
project folders (README, src/, tests/)      catalog/overrides.json (reviewed labels)
            \                                   /
             tools/build_catalog.py  ->  catalog/projects.json  (the manifest)
                                              |
                                  tools/build_explorer.py  ->  explorer/ (static site)
                                              |
                                  tools/validate_catalog.py  (runs in CI)
```

- **The manifest is the single source of truth.** The site never reads a README
  directly, and no count on the site is typed by hand.
- **Overrides are the only hand-entered labels.** Each one carries quoted evidence
  from the repository (see `_about` at the top of the file).
- **Verification labels come from a recorded run** of `tools/check_repo.py`,
  kept in `catalog/evidence/`. A label never comes from a judgement call.

Rebuild everything:

```
python3 tools/build_catalog.py && python3 tools/build_explorer.py && python3 tools/validate_catalog.py
```

Expected last line: `77 projects, 0 problem(s)`. The manifest is byte-identical
on Python 3.9, 3.12 and 3.13.

## Exercise 1: read one project's status

Open `catalog/projects.json` and find project 47. Its `status` block reads:

```
"verification": "verified for stated scope",
"verification_scope": "tools/check_repo.py on synthetic data: the four step scripts exit 0; ... 51 unit tests pass.",
"inference": "none",
"demo": "interactive",
"last_verified": "2026-12-18",
"candidate": "9bf6d7a"
```

**What to notice:** "verified for stated scope" means the recorded check passed
and the project has unit tests. The `verification_scope` sentence says exactly
what was checked. It does not mean real data or a real model.

## Exercise 2: remove a reviewed label and watch the gate close

In a scratch copy, delete the `"37"` entry from `catalog/overrides.json`, then rebuild and validate:

```
FAIL inference  37: README or src/ mentions a stand-in model component; add a reviewed label to catalog/overrides.json
77 projects, 1 problem(s)
```

**What to notice:** project 37's README says its retrieval system is a stand-in.
The generator finds that wording, and the validator refuses to publish until a
person has reviewed the label. A project that simulates a model step cannot
quietly show up as "none".

## Exercise 3: make a featured-path claim drift

The "Start here" path on the explorer quotes unit-test counts. Change
"41 unit tests" to "40 unit tests" in `_featured_path` in the overrides file:

```
FAIL counts     featured 37: says 40 unit tests, manifest has 41
```

**What to notice:** curated prose is checked against the manifest. If a
project's tests change, the featured text has to change with it.

## Exercise 4: edit a README without rebuilding

Edit the `**Problem.**` line of any project README, then run the validator
without rebuilding:

```
FAIL fresh      catalog/projects.json is stale: run python3 tools/build_catalog.py
```

`python3 tools/build_catalog.py --check` gives the same answer with exit code 1.
This is what CI runs, so a README change that is not reflected in the manifest
fails the pull request.

## What the validator checks

| Check | Fails when |
|---|---|
| coverage, ids | a project folder is missing from the manifest (or listed twice), or an id is duplicated or does not match its folder |
| fields | a required field or an allowed status value is missing |
| paths, related | a linked file or a related-project id does not exist |
| counts | a headline count or a quoted test count disagrees with the manifest |
| evidence | a "verified" or "partially tested" label has no ok line in the recorded check log |
| inference | a stand-in model mention has no reviewed label, or "real model" has no run record |
| fresh | the committed manifest differs from a fresh build |
| site | a project has no page, or a local link or image on the site is broken |

## What this tooling does not do

- It does not run the projects. Verification labels come from the recorded
  `check_repo.py` run on candidate 9bf6d7a. To refresh them, run the check again and
  record a new log.
- It does not judge quality. It enforces that labels match evidence.
- Extracting prose from READMEs has known gaps, which are listed under "Known
  residual issues" in `catalog/schema.md`.
