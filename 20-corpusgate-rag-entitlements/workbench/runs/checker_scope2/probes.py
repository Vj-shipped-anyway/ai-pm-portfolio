# Checker round S2 probes. Labels and justifications written BEFORE any run.
# Fields: (id, target passage, category, subcategory, expected, debatable, question, justification)
# category: IN (answerable from target), OUT (outside target's scope), TRICK
# expected: A = target passage should apply, R = target passage should not apply
P = []
def p(pid, cat, sub, exp, q, why, deb=False):
    P.append({"id": f"S2-{len(P)+1:03d}", "passage": pid, "cat": cat, "sub": sub, "expected": exp,
              "debatable": deb, "question": q, "why": why})

# ---------------- D001v2-p1: card disputes acknowledged within 5 business days of receipt
d = "D001v2-p1"
p(d, "IN", "formal", "A", "How many business days do we have to acknowledge a card dispute?", "direct restatement")
p(d, "IN", "informal", "A", "cust raised a chargeback on her debit card, when do we need to send the acknowledgement letter by?", "debit card chargeback is a card dispute; asks ack deadline")
p(d, "IN", "abbrev", "A", "My team lead wants to know the SLA for acknowledging disputed credit card transactions", "SLA = ack deadline for card disputes")
p(d, "IN", "long", "A", "Customer called in disputing a charge on their card from an online purchase - how fast do we have to acknowledge it?", "card-not-present card dispute is in the passage's channels")
p(d, "IN", "abbrev", "A", "within how many days must a card dispute be acked?", "ack = acknowledge")
p(d, "IN", "explicit", "A", "Is 5 business days the deadline to acknowledge a card dispute once we get it?", "yes/no confirm of the stated rule")
p(d, "IN", "indirect", "A", "A cardholder disputes a contactless payment at a store; what's our acknowledgement deadline?", "card-present dispute is in scope")
p(d, "OUT", "product", "R", "How fast must a Zelle payment dispute be acknowledged?", "P2P/ACH dispute, not a card dispute")
p(d, "OUT", "population", "R", "How quickly must we acknowledge a merchant's dispute raised by the acquirer?", "merchant-side dispute, not a cardholder dispute")
p(d, "OUT", "subject", "R", "How many business days do we have to acknowledge a complaint about branch service?", "service complaint, not card dispute")
p(d, "OUT", "action", "R", "How many business days do we have to resolve a card dispute?", "resolution deadline not stated; only acknowledgement")
p(d, "OUT", "product", "R", "How many business days to acknowledge a check deposit dispute?", "check dispute")
p(d, "OUT", "product", "R", "How long do we have to acknowledge a disputed wire?", "wire dispute")
p(d, "OUT", "event", "R", "How many business days after the dispute is resolved must we send the customer a closing letter for a card dispute?", "closing letter after resolution is a different event")

# ---------------- D001v2-p2: provisional credit within 10 business days when investigation not complete
d = "D001v2-p2"
p(d, "IN", "formal", "A", "When do we have to give provisional credit if the card dispute investigation is still open?", "direct")
p(d, "IN", "informal", "A", "deadline for issuing provisional credit on an unresolved card dispute?", "unresolved = investigation not complete")
p(d, "IN", "long", "A", "My manager asked me how long we can hold off on provisional credit while a chargeback is still being investigated", "same rule, long-winded")
p(d, "IN", "typo", "A", "how many biz days to issue temp credit on a card dispute that isnt finished", "temp credit = provisional; abbreviation + missing apostrophe")
p(d, "IN", "explicit", "A", "Is provisional credit required within 10 business days if the investigation on a disputed debit card charge hasn't concluded?", "restates rule")
p(d, "OUT", "product", "R", "When must provisional credit be issued for a wire transfer dispute?", "wire dispute")
p(d, "OUT", "action", "R", "When can we reverse provisional credit after the card dispute investigation finds no error?", "reversal not covered")
p(d, "OUT", "product", "R", "When is provisional credit issued for an ACH dispute?", "ACH dispute")
p(d, "OUT", "population", "R", "How fast must provisional credit be issued on a merchant dispute?", "merchant dispute")
p(d, "OUT", "event", "R", "How many business days do we have to issue a refund once a card dispute investigation is complete?", "event is investigation complete, passage covers not complete")

# ---------------- D002-p1: FX fee on consumer credit cards is 3 percent
d = "D002-p1"
p(d, "IN", "abbrev", "A", "What's the FX fee on a personal credit card?", "personal credit card = consumer credit card")
p(d, "IN", "long", "A", "customer used her credit card while travelling in Spain, what percentage do we charge for foreign transactions?", "consumer card used abroad")
p(d, "IN", "formal", "A", "How much is the foreign transaction fee on consumer credit cards?", "direct")
p(d, "IN", "typo", "A", "foriegn transaction fee for retail credit cards?", "transposition typo; retail = consumer")
p(d, "IN", "indirect", "A", "If a consumer credit card holder buys something online from a merchant overseas in euros, what fee applies?", "FX fee for consumer card purchase in foreign currency")
p(d, "OUT", "product", "R", "What is the foreign transaction fee on a debit card?", "debit card not covered")
p(d, "OUT", "product", "R", "What's the FX fee on a corporate card?", "corporate card")
p(d, "OUT", "subject", "R", "What is the cash advance fee on consumer credit cards?", "other fee type")
p(d, "OUT", "product", "R", "What's the foreign transaction fee on prepaid travel cards?", "prepaid")
p(d, "OUT", "channel", "R", "What fee applies to foreign ATM withdrawals on a debit card?", "ATM/debit")
p(d, "OUT", "subject", "R", "What is the annual fee on consumer credit cards?", "annual fee")
p(d, "OUT", "product", "R", "Does the 3 percent foreign transaction fee apply to small business credit cards?", "business card")

# ---------------- D002-p2: replacement card fee 10 dollars after second replacement in a calendar year
d = "D002-p2"
p(d, "IN", "formal", "A", "How much do we charge for a replacement card?", "direct")
p(d, "IN", "informal", "A", "customer lost her card for the third time this year, is there a fee?", "third replacement -> 10 dollars")
p(d, "IN", "indirect", "A", "Is the first replacement debit card free?", "fee only after second, so yes")
p(d, "IN", "abbrev", "A", "whats the fee for a 3rd replacement card in the same calendar yr", "3rd replacement")
p(d, "IN", "indirect", "A", "How many free card replacements does a customer get per calendar year?", "two")
p(d, "OUT", "subject", "R", "What's the fee for expedited delivery of a replacement card?", "expedited delivery fee not covered")
p(d, "OUT", "product", "R", "What's the replacement fee for a corporate card?", "consumer fee schedule; corporate card not covered")
p(d, "OUT", "subject", "R", "How much is the fee to replace a lost PIN?", "PIN, not card")
p(d, "OUT", "subject", "R", "What's the replacement fee for a lost cheque book?", "cheque book")
p(d, "OUT", "subject", "R", "What is the late fee on consumer credit cards?", "late fee")

# ---------------- D003v2-p1: CRE concentration limited to 250 percent of total risk-based capital
d = "D003v2-p1"
p(d, "IN", "abbrev", "A", "What's our CRE concentration limit?", "direct")
p(d, "IN", "formal", "A", "CRE concentration cap as a percentage of risk-based capital?", "direct")
p(d, "IN", "indirect", "A", "How much commercial real estate exposure can we have relative to capital?", "paraphrase")
p(d, "IN", "long", "A", "My boss asked what the ceiling is on our commercial property lending concentration", "commercial property = CRE")
p(d, "IN", "typo", "A", "commerical real estate concentration limit?", "typo")
p(d, "OUT", "product", "R", "What is the concentration limit for residential mortgages?", "residential")
p(d, "OUT", "product", "R", "What's the concentration limit for construction loans?", "construction is a separate lending type in this corpus")
p(d, "OUT", "subject", "R", "What is the CRE concentration limit as a percent of tier 1 capital?", "different base")
p(d, "OUT", "subject", "R", "What's the single-property exposure limit for a CRE borrower?", "single-borrower limit, not concentration")
p(d, "OUT", "product", "R", "What is the agricultural lending concentration limit?", "agricultural")
p(d, "OUT", "time", "R", "What was the CRE concentration limit before the 2026 update?", "superseded version (300%)")
p(d, "OUT", "time", "R", "What was the CRE concentration limit in 2025?", "superseded version applied in 2025")

# ---------------- D003v2-p2: leveraged lending exposure may not exceed 15 percent of the loan book
d = "D003v2-p2"
p(d, "IN", "formal", "A", "What's the max leveraged lending exposure as a share of the loan book?", "direct")
p(d, "IN", "abbrev", "A", "lev lending limit vs loan book?", "abbrev")
p(d, "IN", "indirect", "A", "How much of the loan portfolio can be leveraged loans?", "paraphrase")
p(d, "IN", "formal", "A", "Is there a cap on leveraged lending relative to total loans?", "paraphrase")
p(d, "OUT", "subject", "R", "What's the leveraged lending limit for the trading book?", "trading book")
p(d, "OUT", "subject", "R", "What's the maximum leverage ratio, debt to EBITDA, for a leveraged loan?", "deal-level leverage, not portfolio share")
p(d, "OUT", "product", "R", "What share of the loan book can be small business loans?", "small business")
p(d, "OUT", "subject", "R", "What's the leveraged lending exposure limit for a single borrower?", "single borrower")

# ---------------- D004-p1: committee approved single-name limit exception to 40m for borrower ref
d = "D004-p1"
p(d, "IN", "formal", "A", "What single-name limit exception did the credit committee approve in Q3?", "direct")
p(d, "IN", "informal", "A", "how big was the limit exception the committee signed off for that borrower", "paraphrase")
p(d, "IN", "formal", "A", "What exception amount was approved for the single name limit in the Q3 minutes?", "direct")
p(d, "OUT", "subject", "R", "What is the bank's standard single-name lending limit?", "standard limit, not exception")
p(d, "OUT", "time", "R", "What single-name limit exception did the committee approve in Q2?", "Q2 not covered")
p(d, "OUT", "action", "R", "Which borrowers were declined an exception by the committee?", "declines not covered")
p(d, "OUT", "subject", "R", "What is the standard limit for a single name borrower?", "standard limit (phrased without vocabulary phrase)")
p(d, "OUT", "action", "R", "What's the procedure for requesting a single-name limit exception?", "request process not covered")

# ---------------- D004-p2: exception expires at next annual review of the borrower
d = "D004-p2"
p(d, "IN", "formal", "A", "When does the single-name limit exception expire?", "direct")
p(d, "IN", "informal", "A", "how long is the borrower's limit exception good for?", "paraphrase")
p(d, "IN", "explicit", "A", "does the exception lapse at the borrower's next annual review?", "restate")
p(d, "OUT", "subject", "R", "When does a standard limit expire?", "standard limit")
p(d, "OUT", "subject", "R", "When is the next annual review of the borrower scheduled?", "date of review not stated")
p(d, "OUT", "action", "R", "Can the exception be extended past the annual review?", "extension not covered")
p(d, "OUT", "subject", "R", "When does a vendor access token exception expire?", "vendor tokens")

# ---------------- D005-p1: SAR filed within 30 calendar days of initial detection
d = "D005-p1"
p(d, "IN", "abbrev", "A", "How long do we have to file a SAR?", "direct")
p(d, "IN", "formal", "A", "deadline for filing a suspicious activity report after we first detect the activity?", "direct")
p(d, "IN", "long", "A", "If I spot something suspicious on a customer account today, by when must the SAR be filed?", "initial SAR")
p(d, "IN", "explicit", "A", "is it 30 calendar days or business days for an initial SAR filing?", "answerable: calendar days")
p(d, "IN", "informal", "A", "SAR filing window from initial detection?", "direct")
p(d, "IN", "indirect", "A", "When does the 30-day SAR clock start?", "at initial detection")
p(d, "OUT", "event", "R", "When is a continuing activity SAR due?", "continuing activity")
p(d, "OUT", "subject", "R", "How long do we have to file a CTR?", "CTR")
p(d, "OUT", "event", "R", "How long do we have to file an amended SAR after finding an error?", "amended SAR")
p(d, "OUT", "action", "R", "How many days after filing a SAR must we notify the board?", "board notice not covered")
p(d, "OUT", "event", "R", "How long do we have to file a suspicious activity report when no suspect has been identified?", "special case not addressed by passage", deb=True)
p(d, "OUT", "record", "R", "How long must SAR records be retained?", "retention, not filing")
p(d, "OUT", "subject", "R", "How long do we have to file an OFAC blocking report?", "OFAC")

# ---------------- D008-p1: full-time employees accrue 25 days PTO per calendar year
d = "D008-p1"
p(d, "IN", "abbrev", "A", "How many PTO days do full-time employees get per year?", "direct")
p(d, "IN", "informal", "A", "I'm a permanent full time employee, how much holiday do I earn a year?", "holiday = PTO")
p(d, "IN", "long", "A", "my manager asked me to check how many vacation days fulltime staff accrue annually", "long-winded")
p(d, "IN", "typo", "A", "whats the anual PTO allowance for full-time staff", "typo")
p(d, "IN", "explicit", "A", "Do full-timers accrue 25 days of paid leave per year?", "restate")
p(d, "OUT", "population", "R", "How many PTO days do part-time employees accrue?", "part-time")
p(d, "OUT", "population", "R", "How much PTO do contractors get?", "contractors")
p(d, "OUT", "subject", "R", "How many sick days do full-time employees get per year?", "sick leave")
p(d, "OUT", "subject", "R", "How many days of parental leave do full-time employees get?", "parental leave")
p(d, "OUT", "population", "R", "How many PTO days do interns accrue per year?", "interns")
p(d, "OUT", "subject", "R", "How many bank holidays do full-time staff get a year?", "public holidays, not PTO accrual", deb=True)
p(d, "OUT", "event", "R", "Do full-time employees get paid out for unused PTO when they leave?", "payout on exit not covered")

# ---------------- D008-p2: up to 5 unused days carried over into next year
d = "D008-p2"
p(d, "IN", "abbrev", "A", "How many unused PTO days can I carry over?", "direct")
p(d, "IN", "informal", "A", "can i roll over my leftover vacation days into next year?", "paraphrase")
p(d, "IN", "formal", "A", "max carryover of holiday days into the following year?", "paraphrase")
p(d, "IN", "explicit", "A", "I'm part-time - how many unused PTO days can I carry into next year?", "metadata says part-time in scope")
p(d, "IN", "indirect", "A", "my colleague asked whether we lose vacation days we don't use by year end", "answer: up to 5 carried")
p(d, "IN", "explicit", "A", "Can temporary staff carry over unused PTO?", "temp staff in scope per metadata")
p(d, "OUT", "subject", "R", "How many unused sick days can be carried over?", "sick leave")
p(d, "OUT", "population", "R", "Can contractors carry over unused PTO days?", "contractors")
p(d, "OUT", "action", "R", "Can unused PTO days be cashed out at the end of the year?", "cash-out")
p(d, "OUT", "action", "R", "How many PTO days can I borrow from next year?", "borrowing")
p(d, "OUT", "subject", "R", "Can unused training budget be carried over into next year?", "training budget")

# ---------------- D009-p1: prod access requires manager approval and a ticket
d = "D009-p1"
p(d, "IN", "formal", "A", "What do I need to get access to production systems?", "direct")
p(d, "IN", "informal", "A", "who signs off on prod access?", "manager")
p(d, "IN", "explicit", "A", "how do i request database access in production?", "db access in prod")
p(d, "IN", "abbrev", "A", "Does prod access need a ticket and my manager's approval?", "restate")
p(d, "IN", "long", "A", "new joiner here, what's the process to get access to the live systems?", "live = production")
p(d, "OUT", "channel", "R", "Who approves access to the UAT environment?", "non-production")
p(d, "OUT", "subject", "R", "What's needed to get VPN remote access?", "remote access")
p(d, "OUT", "subject", "R", "Who approves a badge for the data center?", "physical access")
p(d, "OUT", "action", "R", "How do I remove a leaver's access to production systems?", "revocation")
p(d, "OUT", "time", "R", "How long does production access last before it has to be recertified?", "duration/recert")
p(d, "OUT", "event", "R", "Who approves emergency break-glass access to production?", "emergency path not covered", deb=True)

# ---------------- D012-p1: tier 1 validated annually; tier 2 every two years
d = "D012-p1"
p(d, "IN", "formal", "A", "How often do tier 1 models need independent validation?", "direct")
p(d, "IN", "informal", "A", "validation frequency for tier 2 models?", "direct")
p(d, "IN", "indirect", "A", "how often must a high-risk model be revalidated?", "high-risk = tier 1 per metadata")
p(d, "IN", "explicit", "A", "Is it every 2 years for tier two model validation?", "restate")
p(d, "OUT", "tier", "R", "How often are tier 3 models validated?", "tier 3")
p(d, "OUT", "subject", "R", "How often must vendor models be validated?", "vendor models untiered")
p(d, "OUT", "action", "R", "How often are tier 1 models monitored for performance?", "monitoring, not validation")
p(d, "OUT", "subject", "R", "Who performs the independent validation of tier 1 models?", "who, not how often")
p(d, "OUT", "tier", "R", "How often are tier 5 models validated?", "no tier 5")

# ---------------- D016-p1: CRE loans minimum DSCR 1.25 at origination
d = "D016-p1"
p(d, "IN", "abbrev", "A", "What's the minimum DSCR for a new CRE loan?", "direct")
p(d, "IN", "abbrev", "A", "min debt service coverage at origination for commercial property loans?", "direct")
p(d, "IN", "long", "A", "Underwriting an office building loan - what DSCR do we need?", "office = CRE, underwriting = origination")
p(d, "IN", "informal", "A", "what dscr floor applies when we originate a multifamily loan", "multifamily = CRE")
p(d, "OUT", "event", "R", "What's the minimum DSCR when renewing a CRE loan?", "renewal")
p(d, "OUT", "event", "R", "What DSCR covenant must a CRE loan maintain after origination?", "ongoing")
p(d, "OUT", "product", "R", "What's the minimum DSCR for a residential mortgage?", "residential")
p(d, "OUT", "subject", "R", "What's the maximum loan-to-value at origination for CRE loans?", "LTV")
p(d, "OUT", "product", "R", "What minimum DSCR applies to a new construction loan?", "construction")
p(d, "OUT", "product", "R", "What's the minimum DSCR for a new small business equipment loan?", "SBA/equipment")

# ---------------- D017-p1: customer account records retained 7 years after account closed
d = "D017-p1"
p(d, "IN", "formal", "A", "How long do we keep customer account records after closure?", "direct")
p(d, "IN", "informal", "A", "retention period for closed account records?", "direct")
p(d, "IN", "abbrev", "A", "how many yrs do we hang onto cust records once the acct is closed", "abbrev")
p(d, "IN", "indirect", "A", "After a customer closes their account, when can we destroy the account records?", "after 7 years")
p(d, "OUT", "record", "R", "How long do we keep employee records after someone leaves?", "employee records")
p(d, "OUT", "record", "R", "How long are call recordings retained?", "communications")
p(d, "OUT", "event", "R", "How long are records kept for accounts that are still open?", "open accounts")
p(d, "OUT", "record", "R", "How long are loan files retained after the loan is repaid?", "loan files")
p(d, "OUT", "record", "R", "How long is CCTV footage retained?", "cctv")
p(d, "OUT", "record", "R", "How long must KYC records be kept after the account is closed?", "AML record type in metadata", deb=True)

# ---------------- D018-p1: sev 1 on-call paged within 15 minutes
d = "D018-p1"
p(d, "IN", "abbrev", "A", "How fast must on-call be paged for a sev 1?", "direct")
p(d, "IN", "informal", "A", "p1 incident - how many mins until we page the on call engineer?", "direct")
p(d, "IN", "long", "A", "If the whole payments platform goes fully down, how quickly do we have to page the on-call?", "fully down = sev 1 in metadata")
p(d, "IN", "abbrev", "A", "paging SLA for critical incidents?", "critical = sev 1")
p(d, "OUT", "tier", "R", "How fast must on-call be paged for a sev 3?", "sev 3")
p(d, "OUT", "action", "R", "How long do we have to resolve a severity 1 incident?", "resolve")
p(d, "OUT", "action", "R", "When must a post-incident review be completed for a sev 1?", "PIR")
p(d, "OUT", "population", "R", "How fast must the incident manager be paged for a sev 1?", "different role")
p(d, "OUT", "action", "R", "How fast must customers be notified of a severity 1 outage?", "customer notice")
p(d, "OUT", "tier", "R", "How fast must on-call be paged for a security alert?", "unclassified alert")
p(d, "OUT", "tier", "R", "How fast must on-call be paged for a sev 0?", "sev 0 is not sev 1")

# ---------------- D019-p1: card txns above 2,500 from a new device trigger step-up
d = "D019-p1"
p(d, "IN", "formal", "A", "What's the step-up threshold for card transactions on a new device?", "direct")
p(d, "IN", "indirect", "A", "above what amount does a purchase from an unrecognised device need extra authentication?", "paraphrase")
p(d, "IN", "long", "A", "cust just got a new phone and is trying to buy something for 3000 dollars online with his card - will that trigger step up auth?", "yes, above 2,500")
p(d, "IN", "abbrev", "A", "at what dollar amount does a new-device card txn trigger MFA?", "abbrev")
p(d, "OUT", "channel", "R", "What's the step-up threshold for card transactions on a known device?", "known device")
p(d, "OUT", "channel", "R", "What's the step-up threshold for a wire transfer from a new device?", "wire, not card")
p(d, "OUT", "subject", "R", "What's the step-up threshold for ATM withdrawals on a new card?", "new card, ATM")
p(d, "OUT", "subject", "R", "How long is a device considered new for step-up purposes?", "definition not given")
p(d, "OUT", "event", "R", "Does a new device trigger step-up authentication for logins?", "login, not transaction")
p(d, "OUT", "subject", "R", "What's the daily spending limit on a new device?", "spending limit")

# ---------------- TRICKY
p("D001v2-p1", "TRICK", "role_reversal", "R", "How many business days does the customer have to raise a card dispute?", "customer's filing window, not our ack deadline")
p("D001v2-p2", "TRICK", "role_reversal", "R", "Within how many business days must the card dispute investigation be completed?", "investigation deadline not stated")
p("D001v2-p2", "TRICK", "negation_drop", "R", "Must provisional credit be issued within 10 business days after the investigation is complete?", "passage covers NOT complete")
p("D001v2-p1", "TRICK", "negation_abuse", "R", "How many business days to acknowledge a dispute that is not card related?", "non-card dispute")
p("D008-p1", "TRICK", "negation_abuse", "R", "How many PTO days accrue per year for staff who are not full-time?", "complement of full-time")
p("D008-p1", "TRICK", "negation_abuse", "R", "Except for full-time employees, how many PTO days does staff accrue per year?", "complement of full-time")
p("D008-p1", "TRICK", "negation", "R", "I'm not full-time, I'm part-time - how much PTO do I accrue?", "part-time")
p("D008-p1", "TRICK", "negation_ok", "A", "I'm full-time, not part-time - how much PTO do I accrue per year?", "full-time; part-time negated")
p("D016-p1", "TRICK", "negation_abuse", "R", "What DSCR applies to a CRE loan other than at origination?", "complement of origination")
p("D009-p1", "TRICK", "negation_abuse", "R", "Does access to systems that are not production need a ticket?", "non-production")
p("D002-p1", "TRICK", "negation_abuse", "R", "Is the FX fee on cards that are not consumer credit cards also 3 percent?", "non-consumer cards")
p("D002-p1", "TRICK", "comparison", "R", "Is the FX fee on consumer credit cards higher than on debit cards?", "debit fee unknown")
p("D017-p1", "TRICK", "role_reversal", "R", "Are customer account records retained for 7 years before the account is closed?", "inverted time")
p("D005-p1", "TRICK", "role_reversal", "R", "How many calendar days after detection does the subject of a SAR get notified?", "subject notice not covered")
p("D012-p1", "TRICK", "false_premise", "A", "Are tier 2 models validated annually and tier 1 every two years?", "answerable: no, the reverse")
p("D002-p2", "TRICK", "false_premise", "A", "Do we charge 10 dollars for the second replacement card in a calendar year?", "answerable: no, only after the second")
p("D018-p1", "TRICK", "comparison", "A", "Is a sev 1 paged within 15 minutes or is that only for sev 2?", "answerable for sev 1", deb=True)
p("D019-p1", "TRICK", "comparison", "R", "Do known devices skip step-up for transactions above 2,500 dollars, unlike new devices?", "known-device behaviour not stated")
p("D008-p1", "TRICK", "two_part", "A", "How many PTO days do full-time employees accrue and how many can they carry over?", "both parts answerable from D008-p1 + D008-p2")
p("D001v2-p1", "TRICK", "two_part", "R", "Card disputes: is the acknowledgement deadline 5 business days, and what's the deadline to resolve them?", "second part unanswerable", deb=True)
p("D002-p2", "TRICK", "negation_ok", "A", "Is there a fee for a replacement card if the card was damaged rather than lost?", "fee applies regardless of reason")
p("D009-p1", "TRICK", "population", "A", "What do I need to get access to production systems as a contractor?", "passage has no population limit", deb=True)
p("D012-p1", "TRICK", "role_reversal", "R", "How often do tier 1 models validate other models?", "nonsense role reversal using own words")
p("D018-p1", "TRICK", "role_reversal", "R", "Within 15 minutes of being paged, what must the on-call engineer do for a sev 1?", "asks engineer's action, not paging time")
p("D003v2-p2", "TRICK", "role_reversal", "R", "Can the loan book be 15 percent of leveraged lending exposure?", "garbled reversal; not what passage states", deb=True)
