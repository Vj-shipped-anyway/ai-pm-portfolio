# Project manifest: `catalog/projects.json`

The manifest is the single source of truth for the project explorer in `explorer/`. It is generated from the
repository, not typed by hand, so it cannot drift from the code without the validator failing.

```bash
python3 tools/check_repo.py > catalog/evidence/check_repo-<date>-<commit>.txt   # optional: record a fresh check run
python3 tools/build_catalog.py      # README.md files + src/ + check log -> catalog/projects.json
python3 tools/build_explorer.py     # catalog/projects.json -> explorer/index.html and explorer/p/*.html
python3 tools/validate_catalog.py   # manifest vs folders, paths, counts, evidence, site links
```

All three are standard-library Python 3.9+.

## Where each field comes from

| Field | Source | When it cannot be found |
|---|---|---|
| `id`, `slug` | folder name `NN-name` | n/a |
| `name`, `short_name` | the README's `# ` title | n/a |
| `kind` | 01-27 are case studies, 28-77 checks (root README sections) | n/a |
| `form`, `category`, `stage`, `summary` | the root README table row that links to the folder | null |
| `tags` | keyword rules in `TAG_RULES` (`tools/build_catalog.py`) over name, tagline and summary | empty list |
| `tagline` | first bold paragraph of the README | null |
| `intended_user` | the README's `_Built for ..._` line | null, shown as "not documented" |
| `problem`, `what_the_code_does` | the executive summary's **Problem.** and **Product.** paragraphs | null |
| `results` | bullets under the executive summary's performance heading, with the README's own tag: measured, modeled, hypothetical | empty list |
| `limitations` | "What it still gets wrong" bullets; otherwise "known limit" bullets, "What this does not show", and known-limit notes in the root table | empty list, shown as undocumented |
| `workflow.steps` | `src/step_0*.py` and the first line of each docstring | empty list |
| `workflow.tool_command` | the code block under "Run one now" | null |
| `technology` | third-party imports parsed from `src/` (scripts and app separately), `src/requirements.txt` | n/a |
| `inference`, `inference_evidence` | a scan of `src/` for model clients (wins over everything), then `catalog/overrides.json`, then the README's "no model" statement | "none", with a note that the README is silent |
| `artifacts` | files that exist: PRD, ARCHITECTURE, demo.html, flow SVG, staged Action or Skill, count of `def test_` in `tests/` | null / 0 |
| `links` | GitHub source tree, GitHub Pages demo, external demos named in the root README | null |
| `status` | see below | n/a |
| `related` | `builds_on`: the README's "extends / follows ... [NN Name](../NN-...)" link in its opening; `built_on_by`: the reverse; `cross_referenced`: every `../NN-` link in the README; `same_category` | empty lists |

## Status fields

Each is separate; none implies another.

| Field | Values | Rule |
|---|---|---|
| `implementation` | concept / partial / implemented | implemented when four step scripts exist |
| `verification` | not run / failed / partially tested / verified for stated scope | from the latest `catalog/evidence/check_repo-*.txt`: ok with unit tests = verified for stated scope; ok without unit tests = partially tested |
| `inference` | none / fixture / real self-hosted model / hosted model API | fixture = a model's step is filled by stored, hand-written or rule-based stand-in output |
| `demo` | unavailable / recorded / interactive | interactive when `demo.html` exists (it is a static page; `check_repo.py` only checks its script parses) |
| `last_verified`, `candidate` | date and commit of the check log | null when the project has no line in the log |

"Verified for stated scope" means the repository's own checks passed on synthetic data. It is not a claim about
real data, real users or a real model. The `counts` block is recomputed by the validator; the explorer prints
those numbers and no others.

## Human decisions

`catalog/overrides.json` holds the only hand-entered values: inference labels, each with the README or code
sentence it rests on. A model client found in code overrides any hand label and fails validation until it is
reviewed.
