# Checker report 4: Start here section and catalog/WALKTHROUGH.md at 336b81d (showcase/explorer)

Checker: separate agent context from the maker, **same model family**, so this review is not independent.
Scope: commits 800ff31 and 336b81d. Nothing under the working copy was edited; experiments ran in scratch copies.

## Findings (14: 1 high, 6 medium, 7 low)

1. High. "Flagship" wording in `_featured_path` (about, item 20) has no support in this repository; the root README names 01 as the master flagship.
2. Medium. Item 20 says "measured leak counts" without "on synthetic data" or the stand-in retriever.
3. Medium. Item 13 called a "case study"; its README says "not a production case study".
4. Medium. Walkthrough exercise 3 prints a different failure unless the reader rebuilds first; exercises 3 and 4 omit the summary line.
5. Medium. An unknown featured id was dropped silently by the generator, so the validator check could never fire.
6. Medium. Counts typed by hand in curated prose ("six later checks", test counts) and only one pattern checked; "six later checks" also miscounts (36 is a repair agent).
7. Medium. Walkthrough said overrides hold only evidenced labels; `_featured_path` and `summary_note` are editorial prose.
8. Low. Item 37 said the check "blocks a change"; its GitHub Action is staged and has not run.
9. Low. Validator table rows for fields, inference and coverage incomplete; docstring missing the featured check.
10. Low. Exercise 1 status block abridged without saying so.
11. Low. "Five-minute path" unrealistic for the READMEs' length.
12. Low. Screen readers run the link text into the "why" text.
13. Low. "This is what CI runs" for `--check`; CI runs the validator.
14. Low. Relative links to .md/.py files open as plain text on a static host.

Confirmed correct: exercises 1, 2 and 4 output; byte-identical manifest on 3.9/3.12/3.13; test counts 41/51/242; inference and verification chips; 47's input contract and 27's gates, audit trail and kill switch match their READMEs; heading order; no claims of endorsement, independence or production use.

## Repair round 1 of 3 (maker)

All 14 addressed: flagship wording removed; 20, 13 and 37 texts reworded to their READMEs; the curated prose holds no counts and the explorer adds test counts and dependants from the manifest; the validator gains a `featured` check (unknown id; any hand-typed number other than "project NN"; count words); the walkthrough's exercises re-run and their outputs pasted verbatim; table and docstring corrected; "5 minutes" renamed "Suggested reading order"; why-text moved into a block element; item 14 disclosed in the walkthrough rather than changed (the files exist only on this branch, so absolute links to main would break).

## Re-check of repair round 1 (checker pass 5, separate context, same model family)

12 of 14 resolved; 6 (hand-typed counts) partial; 14 (plain-text links) partial, accepted. New: N1 medium (featured check missed
count words such as "forty" and counts hidden behind "project 51 tests"); N2 low (false positives on "projects 13 and 20",
"ISO 20022", "Python 3.9", "no one"); N3 low (unknown "project NN" not checked); N4 low ("later projects build on it"
overstated: several dependants share no code); N5 low (exercise output shown without the build's own lines); N6 low (status
labels also come from repository files); N7 low (stale `_about` date); N8 nits (dead code, undefined CSS variable, duplicate or
empty featured items unchecked). Also noted, existing before: the Kind filter shows "case study" for 13, which follows the root
README's own classification.

## Repair round 2 of 3 (maker)

N1-N3: `check_featured` rewritten: project references allowed only for real ids and not before a counted noun; named
identifiers (ISO, Python, SR, BCBS) allowed; number words including -teen, -ty and hyphenated forms flagged only before a
counted noun; duplicate and empty items fail. Tested on all checker examples (8 bad flagged, 5 good pass). N4: wording now
"named as a source by N other projects". N5: walkthrough notes the build's own lines. N6: "a recorded check, a quoted sentence
or the files in the repository". N7: `_about` dated. N8: dead code and CSS variable removed. Item 14: a note under the
inspection links. Kind label for 13 left as the root README classifies it (accepted residual).
