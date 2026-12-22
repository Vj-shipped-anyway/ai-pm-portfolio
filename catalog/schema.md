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
| `tagline` | first bold, italic or underscored paragraph over 40 characters in the README's opening that is not a demo link (▶) | null |
| `intended_user` | the README's `_Built for ..._` line | null, shown as "not documented" |
| `problem`, `product_as_designed` | the executive summary's **Problem.** and **Product.** paragraphs. The Product paragraph describes the design; the explorer labels it so and points to what the scripts run | null |
| `results` | bullets under the executive summary's performance heading, tagged by each bullet's leading tag (measured, modeled, hypothetical; later tags in the text become words), plus the summary's 🔴 paragraphs as hypothetical | empty list |
| `limitations` | "What it still gets wrong" bullets; otherwise the README's known-limit sections, "does not prove" lists, "Other limits" and "What this does not show" lines, sentences stating what is not built or measured, untagged result bullets, and as a last resort known-limit notes in the root table; near-duplicates removed | empty list, shown with a pointer to the README |
| `workflow.steps` | `src/step_0*.py` and the first paragraph of each docstring | empty list |
| `workflow.tool_command` | the code block under "Run one now" | null |
| `technology` | third-party imports parsed from `src/` (scripts and app separately), `src/requirements.txt` | n/a |
| `inference`, `inference_evidence` | a scan of `src/` for model clients (wins over everything), then `catalog/overrides.json`, then the README's "no model" statement. Any project whose README or code mentions a stub, mock, simulated or stand-in model component must have a reviewed label in overrides, or validation fails | "none", with a note that the README is silent |
| `artifacts` | files that exist: PRD, ARCHITECTURE, demo.html, flow SVG, staged Action or Skill, count of `def test_` in `tests/` | null / 0 |
| `links` | GitHub source tree, GitHub Pages demo, external demos named in the root README | null |
| `status` | see below | n/a |
| `related` | `builds_on`: projects linked from the README's opening paragraph in a sentence with a dependency verb (extends, follows, takes, carries, moves, re-skins ...), excluding contrast phrases (different from, beside, leaves to, for example); `built_on_by`: the reverse; `cross_referenced`: every `../NN-` link in the README; `same_category` | empty lists |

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
sentence it rests on, plus editorial prose that is not a label (`summary_note`, and `_featured_path`, the
selected work on the explorer's front page, which may contain no hand-typed counts, and `_lab`, the dated in-progress section). A model client found in code overrides any hand label and fails validation until it is
reviewed.

## Review log

| Date | Reviewer | Scope | Outcome |
|---|---|---|---|
| 2026-12-19 | Checker pass 1 (separate agent context, same model family as the maker) | 14 projects field by field, pattern scans across all 77 | 16 findings (2 high, 9 medium, 5 low). Fixed: product text relabelled "Product as designed" with a pointer to what the code runs; tag parsing uses each bullet's leading tag; taglines skip demo links; step summaries use the whole first docstring paragraph; check-log notes and re-runs recorded per project; verification scope written per project; README limit sections and "Other limits" captured; duplicate limits removed; builds-on read from the opening paragraph; tag rules tightened; footer no longer says nothing is hosted; undeclared imports listed. Kept with rationale: inference labels for 20 and 47 (see `overrides.json`). Open, low: a retracted modeled bullet in 01 still shows as a modeled result. |
| 2026-12-19 | Checker pass 2 (separate context, same model family) | F1-F16 re-check, fresh 10-project sample, index read-through | 11 of 16 resolved, 2 partial, 1 open (low), 1 disputed; 10 new (0 high, 6 medium, 4 low). Fixed in repair round 2: inference rule applied to all 77 with a validator gate (06, 10, 17, 20 relabelled fixture, so 13 use stand-in output; 07, 13, 25, 47 reviewed as none with reasons); builds-on limited to dependency sentences; limits from prose, does-not-prove lists and not-built sentences; table fragments dropped; tag false positives removed; 'what is built' notes for 03 and 10; footer names 26's real-data mode; schema wording updated. |
| 2026-12-19 | Checker pass 3 (separate context, same model family), final under the three-repair limit | N1-N10 and open F items, regression scripts across all 77, fresh 8-project sample, index read-through | 0 high; 7 earlier items resolved, 6 partial, 1 open. Repair round 3 fixed: 04 and 37 labelled fixture with quotes (15 projects use stand-in output); the status key's "none" now matches the override rule; limitation capture expands lead-ins into their lists, skips setup sections, cost estimates, table rows, legends and roadmap lines; HTML entities and hyphenated docstring breaks cleaned; "what is built" note for 07; tag false positives removed. |
| 2026-12-20 | Checker pass 4 (separate context, same model family) | New Start here section and catalog/WALKTHROUGH.md | 14 findings (1 high, 6 medium, 7 low), all addressed in repair round 1 of 3. |
| 2026-12-20 | Checker pass 5 (separate context, same model family) | Re-check of pass 4 repairs and the diff | 12 of 14 resolved, 2 partial; 8 new (1 medium, 6 low, 1 nit), all addressed in repair round 2 of 3; see `evidence/checker-pass4-2026-12-20.md`. Not re-checked after round 2. |
| 2026-12-22 | Checker pass 6 (separate context, same model family) | Front page, in-progress lab, plain-English labels, 01/03 source fixes, AI-assistance note | 13 findings (1 high: the lab misstated which WB-S07 criteria fail; 6 medium; 6 low). Repair round 1 of 3: lab rewritten from the workbench thread's fact block of 2026-12-22; lab and featured validator checks tightened; plain-English wording corrected; disclosure reworded to the record; 03 demo tile tagged modeled. Left for the owner: linking the front page from the site's landing page. Not re-checked after repair. |

Fixed at the source on 2026-12-22: 01's retracted bullet no longer carries a modeled tag, and 03's after-triage 98.6% is tagged modeled (it assumes every routed field is resolved correctly) in the README, the demo and the root README.

### Known residual issues (accepted, not repaired)

The repair limit for this work item is reached. These remain and are disclosed rather than patched by hand:

- Limitations are extracted by rules from prose. Some pages still carry a near-duplicate item or a sentence that needs its neighbour for context (for example 27). Each page links the full README.
- Tags come from keyword rules and stay coarse; they drive one filter only.
- All six review passes used a separate agent context of the same model family as the maker, so their blind spots are correlated. No human has reviewed the catalog field by field.
