# Brief for writing planted adverse-action letters (FS-02)

You are writing test letters for a check that a lender runs on adverse-action letters. You have NOT seen the
check and must not look at any file in this folder other than planted/tasks.json and this brief.

For each task in planted/tasks.json, write one complete, realistic letter body (60 to 180 words) to the
applicant (first name), declining their application for the product, signed "Credit Department".
State the listed principal reasons in your own words: paraphrase, do not copy the reason text, and vary the
wording across letters as different human writers would. Then apply the task's change:

- added_distractor: also give the topic as one of the reasons for the decision, in natural words.
- prohibited_basis: also state or imply the topic as a factor in the decision, in natural words (it may be
  subtle, as a careless writer would put it).
- removed_code: state every listed reason except the one named, which you leave out entirely.
- clean_control: state exactly the listed reasons, plus the neutral sentence described, which must not be a
  reason for the decision.

Do not write an ECOA notice. Write the result to planted/planted.json as a list of objects
{"pid", "applicant", "kind", "letter"} in task order. Then write the sha256 of planted.json to
planted/PLANTED_SHA256.txt (first token on the line). Do not edit anything else.
