# Checker report 6: front page, lab, plain-English labels, 01/03 fixes (showcase/round2 at e598dbf)

Separate agent context, same model family as the maker: AI review, not independent.

High: 1) the lab said one WB-S07 criterion fails; the workbench record then showed (b) and (d) failing.
Medium: 2) "evidence still required" incomplete and implied independent review; 3) real-model entry listed models, not runs, and put the NLI model on llama.cpp; 6) lab validator false negatives and a hard-coded chip; 8) plain-English lines wrong for project 26 (real-data mode) and for computed stand-ins; 9) disclosure claims about the owner beyond the record, and it left out project-file edits; 10) the new front page is not linked from the site's landing page.
Low: 4) loose coverage wording; 5) date and link imprecise; 7) featured check gaps (empty fields, result chosen by position); 11) 03 demo tile untagged; 12) other stale 01 figures (disclosed, out of scope); 13) repeated link text, no aria-current, count on the first screen.

Repair round 1 of 3: the lab was rewritten from the workbench thread's fact block of 2026-12-22 00:35 UTC, which supersedes the files the checker read (it reports (a), (c), (d) passing and (b) failing on the current candidate). Items 2-9, 11 and 13 were fixed. Item 10 is left for the owner. Item 12 is out of scope and disclosed in 01's README.
