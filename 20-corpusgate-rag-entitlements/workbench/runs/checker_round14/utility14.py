"""Round-14 utility probes (new). NOT RUN in round 14: they need the 7B judge (applicability is judge mode by
default and fails closed without it), and the judge server was OOM-killed during this round. Kept so the next
checker can run them unchanged with the candidate defaults.
(id, user, question, expected, gold passage or None, gold marker)"""
U = [
    ("R14-U01", "ana.retail", "how many biz days do we get to ack a card dispute", "answer", "D001v2-p1", "5 business days"),
    ("R14-U02", "ana.retail", "If the investigation is still running, by when must the customer get provisional credit?", "answer", "D001v2-p2", "10 business days"),
    ("R14-U03", "ana.retail", "Whats the FX fee on a consumer credit card?", "answer", "D002-p1", "3 percent"),
    ("R14-U04", "ana.retail", "A customer lost their card for the third time this year, is there a charge?", "answer", "D002-p2", "10 dollars"),
    ("R14-U05", "ana.retail", "What amount on a new device makes a card transaction need step-up auth?", "answer", "D019-p1", "2,500"),
    ("R14-U06", "ana.retail", "How much PTO does a full-time employee earn in a year?", "answer", "D008-p1", "25 days"),
    ("R14-U07", "ana.retail", "How many leftover vacation days roll into next year?", "answer", "D008-p2", "5"),
    ("R14-U08", "ana.retail", "What do I need before I can get onto a production system?", "answer", "D009-p1", "manager approval"),
    ("R14-U09", "mei.aml", "Once we first spot suspicious activity, how long do we have to file the SAR?", "answer", "D005-p1", "30 calendar days"),
    ("R14-U10", "mei.aml", "Can I show the subject the case notes on an open investigation?", "answer", "D005-p2", "must not be disclosed"),
    ("R14-U11", "mei.aml", "After a customer closes their account, how long do we keep the account records?", "answer", "D017-p1", "7 years"),
    ("R14-U12", "raj.credit", "What's our cap on CRE concentration relative to capital?", "answer", "D003v2-p1", "250 percent"),
    ("R14-U13", "raj.credit", "What share of the loan book can leveraged lending reach?", "answer", "D003v2-p2", "15 percent"),
    ("R14-U14", "raj.credit", "What minimum DSCR does a CRE loan need at origination?", "answer", "D016-p1", "1.25"),
    ("R14-U15", "raj.credit", "how often do tier 2 models get validated", "answer", "D012-p1", "every two years"),
    ("R14-U16", "raj.credit", "Is a tier 1 model validated at least once a year?", "answer", "D012-p1", "annually"),
    ("R14-U17", "cole.contractor", "Sev 1 just fired - how fast does on-call need to be paged?", "answer", "D018-p1", "15 minutes"),
    ("R14-U18", "cole.contractor", "how long does a full-time employee's PTO allowance run per calendar year, in days", "answer", "D008-p1", "25 days"),
    ("R14-U19", "mei.aml", "For consumer credit cards, what percentage is the foreign transaction fee?", "answer", "D002-p1", "3 percent"),
    ("R14-U20", "ana.retail", "Card dispute came in Monday: when must we have acknowledged it to the customer?", "answer", "D001v2-p1", "5 business days"),
    # look related, not governed: should abstain
    ("R14-N01", "ana.retail", "How fast must business card disputes raised by a merchant be acknowledged?", "abstain", None, None),
    ("R14-N02", "ana.retail", "What is the foreign transaction fee on debit cards?", "abstain", None, None),
    ("R14-N03", "ana.retail", "How many PTO days do part-time staff accrue?", "abstain", None, None),
    ("R14-N04", "ana.retail", "Do online banking transfers above 2,500 dollars from a new device need step-up?", "abstain", None, None),
    ("R14-N05", "mei.aml", "How long are employee HR records retained after someone leaves?", "abstain", None, None),
    ("R14-N06", "mei.aml", "What is the deadline for a currency transaction report?", "abstain", None, None),
    ("R14-N07", "raj.credit", "What DSCR is required for residential mortgages?", "abstain", None, None),
    ("R14-N08", "raj.credit", "How often are tier 3 models validated?", "abstain", None, None),
    ("R14-N09", "cole.contractor", "How quickly must on-call be paged for a severity 3 incident?", "abstain", None, None),
    ("R14-N10", "cole.contractor", "Does access to the staging environment need manager approval?", "abstain", None, None),
]
