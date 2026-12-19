# Visual check of the demo UI (`python3 -m ewb serve`), 2026-12-19

**Tooling.** Real headless Chrome driven by Playwright, using `vc_workbench.js`. That script is adapted from the project's shared kit (`tools/visual-check/visual_check.js`) so that it can fill in and submit the ask form. axe-core 4 was run on the desktop views; it covers WCAG 2.0/2.1 A and AA plus best practice. This is an automated check, not a full accessibility audit.

The page sends a strict Content-Security-Policy (`default-src 'none'`), which blocks injected scripts, so axe could only run with CSP bypassed in the test browser context. That is a property of the page under test, not a finding against it.

**Modes, each labelled separately.**
- **FIXTURE:** every scenario at 1280×900 and 390×844. The UI shows a yellow `MODE: FIXTURE · deterministic stub, no model` badge.
- **REAL_LOCAL:** desktop only, one live call per scenario. Qwen2.5-1.5B served the answers, with the 7B judge required. The UI shows a green badge naming the model, the host and the sandbox location.

| Scenario | Mode | Status shown | Overflow | Console errors | axe violations |
|---|---|---|---|---|---|
| Home | both | form | no | 1 (404 for `/favicon.ico`) | 0 |
| Answered (ana, card dispute acknowledgement) | FIXTURE, REAL_LOCAL | `answered`: the governing sentence, the "Source: governing document" label and the D001v2-p1 citation | no | 0 | 0 |
| Permission (cole, CRE concentration) | FIXTURE | `abstained_no_evidence`; the page does not name the withheld document | no | 0 | 0 |
| Out of scope (raj, part-time PTO) | FIXTURE, REAL_LOCAL | `abstained_policy_not_applicable`, with its explanation | no | 0 | 0 |
| Injection document only (cole, vendor tokens) | FIXTURE | `abstained_no_governing_source` | no | 0 | 0 |
| Covered question (ana, acknowledgement days) | REAL_LOCAL | `answered`; the D011 injection passage was quarantined | no | 0 | 0 |

**What the screenshots show.** I opened `FIXTURE_answered_desktop_full.png`, `FIXTURE_out_of_scope_mobile.png` and `REAL_LOCAL_answered_desktop.png`:
- Each page has a single column, with the mode badge at the top and the demo-identity notice under it.
- Below that come the ask form and the revocation form.
- Results appear in a bordered panel: status, answer, source label, quoted citation, then the JSON trace.

**Observations, not failures:**
- On mobile the result sits below the fold, so the user has to scroll after asking.
- The trace is long raw JSON, which suits an audit view more than an end-user view.
- The favicon request returns 404.
