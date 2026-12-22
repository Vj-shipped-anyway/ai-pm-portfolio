# Catalog walkthrough: how the project explorer is built and kept honest

This is a short guided tour of the catalog tooling, for the repository owner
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
  directly. Every count about the catalog's projects is computed from the manifest.
- **Overrides are the only hand-entered labels.** Each label carries quoted evidence
  from the repository (see `_about` at the top of the file). The file also holds three
  kinds of editorial prose: `summary_note` lines; `_featured_path`, the selected work on
  the explorer's front page; and `_lab`, the in-progress section about the evidence
  workbench, which lives outside the catalog and is dated and sourced instead. None is a
  label. The validator rejects digits and number words before a counted noun (such as
  "six checks") typed into `_featured_path`.
- **Verification labels come from a recorded run** of `tools/check_repo.py`,
  kept in `catalog/evidence/`. A label never comes from a judgement call.

Rebuild everything:

```
python3 tools/build_catalog.py && python3 tools/build_explorer.py && python3 tools/validate_catalog.py
```

The front page's "Run it yourself" excerpts come from `catalog/evidence/runs/`, written by
`python3 tools/record_runs.py` (about 20 seconds). Re-record after changing a selected project's code;
the excerpt is cut from the recorded output by the `run` entry (`from`, `lines`) in `_featured_path`.

Expected last line, on this branch: `77 projects, 0 problem(s)`. The manifest is byte-identical
on Python 3.9, 3.12 and 3.13.

## Exercise 1: read one project's status

Open `catalog/projects.json` and find project 47. Its `status` block reads (abridged):

```
"verification": "verified for stated scope",
"verification_scope": "tools/check_repo.py on synthetic data: the four step scripts exit 0; ... 51 unit tests pass.",
"inference": "none",
"demo": "interactive",
"last_verified": "2026-12-22",
"candidate": "f3be6fe"
```

**What to notice:** "verified for stated scope" means the recorded check passed
and the project has unit tests. The `verification_scope` sentence says exactly
what was checked. It does not mean real data or a real model.

Exercises 2 to 4 show the validator's output; a rebuild prints its own `wrote ...` lines first.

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

## Exercise 3: type a count into curated prose

The selected work on the front page shows unit-test counts and how many other
projects name each item as a source; the explorer adds both from the manifest. In
`_featured_path` in the overrides file, change project 47's text to end
"for the launch plan, with 51 unit tests.", then rebuild and validate:

```
FAIL featured   featured 47: hand-typed number 51; let the explorer add it from the manifest
77 projects, 1 problem(s)
```

**What to notice:** a number typed by hand goes stale when the project changes.
The validator allows a number in curated prose only as a reference to a real
project ("project 13") or a named identifier such as "ISO 20022", and rejects
count words before a counted noun, such as "six checks".

## Exercise 4: edit a README without rebuilding

Edit the `**Problem.**` line of any project README, then run the validator
without rebuilding:

```
FAIL fresh      catalog/projects.json is stale: run python3 tools/build_catalog.py
77 projects, 1 problem(s)
```

`python3 tools/build_catalog.py --check` gives the same answer with exit code 1.
CI runs the validator, which runs this check, so a README change that is not reflected in the manifest
fails the pull request.

## What the validator checks

| Check | Fails when |
|---|---|
| coverage, ids | a project folder is missing from the manifest or listed twice, an entry has no folder, or an id is duplicated or does not match its folder |
| fields | a required field is missing, or a status value is outside the allowed set |
| paths, related | a linked file or a related-project id does not exist |
| counts | a headline count disagrees with a recount of the entries |
| evidence | a "verified" or "partially tested" label has no ok line in the recorded check log |
| inference | a stand-in model mention has no reviewed label; a fixture or model label has no evidence text; "real model" has no run record; a model client in code is not yet classified |
| featured | the selected work names an unknown project or result, its prose contains a hand-typed count, or a run excerpt has no recorded run that exited 0 |
| lab | the in-progress section has no date or source, or claims readiness without saying it is incomplete |
| fresh | the committed manifest differs from a fresh build |
| site | a project has no page, or a local link or image on the site is broken |

## What this tooling does not do

- It does not run the projects. Verification labels come from the recorded
  `check_repo.py` run recorded in `catalog/evidence/`. To refresh them, run the check again and
  record a new log.
- It does not judge quality. It enforces that labels match evidence.
- Extracting prose from READMEs has known gaps, which are listed under "Known
  residual issues" in `catalog/schema.md`.
- Links from the explorer to `.md` and `.py` files are relative. On GitHub they
  open in the file viewer; on a static host or from disk they open as plain text.
