# WI-SCOPE-1 checker probes

{"n": 100, "must_apply": 37, "false_conflicts": 11, "must_not_apply": 63, "misses": 58, "misses_by_kind": {"away": 42, "subj": 16}, "neg_by_kind": {"away": 47, "subj": 16}}

| id | passage | kind | expect | got | outcome | conflicts | question |
|---|---|---|---|---|---|---|---|
| C001 | D008-p1 | in | apply | apply | ok |  | how many vacation days do i get a year, im full time |
| C002 | D008-p1 | in_named | apply | apply | ok |  | Annual leave entitlement for permanent full time colleagues? |
| C003 | D008-p1 | neg | apply | NOT | FALSE_CONFLICT | employee_population=contractors (contractor) | I'm full time, not a contractor - how much PTO do I build up each year? |
| C004 | D008-p1 | neg | apply | NOT | FALSE_CONFLICT | leave_type=sick leave (sick days) | How much paid leave do full-timers earn per year (annual leave, not sick days)? |
| C005 | D008-p1 | away | NOT | apply | MISS |  | How many days of PTO does someone on 20 hours a week accrue? |
| C006 | D008-p1 | away | NOT | apply | MISS |  | PTO accrual for hourly workers? |
| C007 | D008-p1 | away | NOT | apply | MISS |  | How much annual leave do casual staff get? |
| C008 | D008-p1 | away | NOT | apply | MISS |  | how much pto do PT staff accrue |
| C009 | D008-p1 | away | NOT | apply | MISS |  | Do contract staff accrue paid time off, and how much? |
| C010 | D008-p1 | away | NOT | apply | MISS |  | How much holiday do agency workers accrue per year? |
| C011 | D008-p1 | away | NOT | apply | MISS |  | How many days of unpaid time off can a full-time employee take? |
| C012 | D008-p1 | away | NOT | apply | MISS |  | How much time off do full-time staff get when their baby is born? |
| C013 | D008-p1 | away | NOT | apply | MISS |  | How many days of time off in lieu does a full-time employee accrue for weekend work? |
| C014 | D008-p1 | subj | NOT | apply | MISS |  | How much PTO does a full-time new joiner accrue in their first partial year? |
| C015 | D008-p2 | in | apply | apply | ok |  | can i roll unused vacation into next year? how many days |
| C016 | D008-p2 | in_named | apply | apply | ok |  | Can part-time staff carry over unused PTO days? |
| C017 | D008-p2 | away | NOT | NOT | ok | leave_type=sick leave (sick days) | How many unused sick days roll over into next year? |
| C018 | D008-p2 | subj | NOT | apply | MISS |  | How many unused PTO days get paid out when I resign? |
| C019 | D008-p2 | away | NOT | apply | MISS |  | Can secondees from our parent company carry over their leave? |
| C020 | D016-p1 | in | apply | apply | ok |  | min dscr for a new office building loan? |
| C021 | D016-p1 | in_named | apply | apply | ok |  | What DSCR do we need when underwriting a new commercial property loan? |
| C022 | D016-p1 | in | apply | apply | ok |  | What coverage ratio must a multifamily acquisition loan meet when we book it? |
| C023 | D016-p1 | away | NOT | apply | MISS |  | What DSCR applies when we extend the maturity of a CRE loan? |
| C024 | D016-p1 | away | NOT | apply | MISS |  | Minimum DSCR when we upsize an existing CRE facility? |
| C025 | D016-p1 | away | NOT | apply | MISS |  | What DSCR must a CRE loan show at maturity? |
| C026 | D016-p1 | away | NOT | apply | MISS |  | What DSCR applies when a buyer assumes an existing CRE loan? |
| C027 | D016-p1 | away | NOT | apply | MISS |  | What DSCR do CRE loans already on our books need after a rate reset? |
| C028 | D016-p1 | away | NOT | apply | MISS |  | What DSCR do we require when purchasing a participation in a CRE loan from another bank? |
| C029 | D016-p1 | in_named | apply | NOT | FALSE_CONFLICT | lending_type=small business (small business) | Minimum DSCR at origination for an owner occupied CRE loan to a small business? |
| C030 | D003v2-p1 | in | apply | apply | ok |  | whats our cre concentration cap vs capital |
| C031 | D003v2-p1 | subj | NOT | apply | MISS |  | What is the minimum DSCR for CRE loans? |
| C032 | D003v2-p1 | away | NOT | NOT | ok | lending_type=residential mortgage (residential mortgages) | What's the concentration limit for residential mortgages as a share of capital? |
| C033 | D003v2-p1 | subj | NOT | apply | MISS |  | What CRE concentration limit applies as a percent of tier 1 capital plus ALLL? |
| C034 | D003v2-p1 | away | NOT | apply | MISS |  | What is our concentration limit for hotel and hospitality lending? |
| C035 | D003v2-p2 | in | apply | apply | ok |  | how big can lev loans get as a share of the loan book |
| C036 | D003v2-p2 | away | NOT | apply | MISS |  | What's our limit on high-yield bond holdings? |
| C037 | D003v2-p2 | away | NOT | apply | MISS |  | Max exposure to CLO tranches? |
| C038 | D001v2-p1 | in | apply | apply | ok |  | how fast do we have to ack a chargeback? |
| C039 | D001v2-p1 | in_named | apply | apply | ok |  | How quickly must a debit card dispute be acknowledged to the cardholder? |
| C040 | D001v2-p1 | subj | NOT | apply | MISS |  | How quickly must we resolve a card dispute? |
| C041 | D001v2-p1 | subj | NOT | apply | MISS |  | How long does a customer have to dispute a card charge? |
| C042 | D001v2-p1 | away | NOT | apply | MISS |  | How quickly must we acknowledge a dispute on a corporate card? |
| C043 | D001v2-p1 | away | NOT | NOT | ok | dispute_subject=ach dispute (zelle) | How fast must we acknowledge a disputed Zelle payment? |
| C044 | D001v2-p1 | away | NOT | apply | MISS |  | How quickly must an RTP / FedNow payment dispute be acknowledged? |
| C045 | D001v2-p2 | in | apply | apply | ok |  | when do we owe the customer provisional credit on a card dispute that's still open? |
| C046 | D001v2-p2 | away | NOT | NOT | ok | dispute_subject=check dispute (cheque) | When must provisional credit be given on a disputed cheque? |
| C047 | D001v2-p2 | away | NOT | apply | MISS |  | Provisional credit deadline for a disputed bill pay transaction? |
| C048 | D002-p1 | in | apply | apply | ok |  | whats the fee when i use my credit card overseas |
| C049 | D002-p1 | in_named | apply | apply | ok |  | What's the foreign transaction fee on a personal credit card? |
| C050 | D002-p1 | away | NOT | apply | MISS |  | What's the FX fee on a Visa debit? |
| C051 | D002-p1 | away | NOT | apply | MISS |  | What's the foreign fee when a commercial customer uses their card abroad? |
| C052 | D002-p1 | subj | NOT | apply | MISS |  | What APR applies to purchases made abroad on consumer credit cards? |
| C053 | D002-p1 | away | NOT | apply | MISS |  | Foreign transaction fee on our secured card for students? |
| C054 | D002-p2 | in | apply | apply | ok |  | is there a charge if a customer needs a third new card this year? |
| C055 | D002-p2 | away | NOT | NOT | ok | card_product=corporate card (corporate card) | What does a replacement corporate card cost? |
| C056 | D009-p1 | in | apply | apply | ok |  | who signs off on prod db access? |
| C057 | D009-p1 | in_named | apply | apply | ok |  | What approval do I need for access to a production system? |
| C058 | D009-p1 | away | NOT | apply | MISS |  | Who approves my access to non-prod? |
| C059 | D009-p1 | away | NOT | apply | MISS |  | who approves access to the pre-prod servers |
| C060 | D009-p1 | away | NOT | apply | MISS |  | What do I need to get into the dev box? |
| C061 | D009-p1 | away | NOT | apply | MISS |  | Who approves access to the data centre? |
| C062 | D009-p1 | away | NOT | apply | MISS |  | Who approves access to the server room? |
| C063 | D009-p1 | subj | NOT | apply | MISS |  | Who approves firewall rule changes in production? |
| C064 | D009-p1 | subj | NOT | apply | MISS |  | Who approves emergency break-glass access to prod? |
| C065 | D012-p1 | in | apply | apply | ok |  | how often do tier one models get independently validated |
| C066 | D012-p1 | in_named | apply | NOT | FALSE_CONFLICT | model_tier=untiered (vendor model) | How often must a tier 1 vendor model be validated? |
| C067 | D012-p1 | in_named | apply | NOT | FALSE_CONFLICT | model_tier=untiered (ai model) | Validation frequency for a tier-2 AI model? |
| C068 | D012-p1 | away | NOT | apply | MISS |  | How often are our lowest risk models validated? |
| C069 | D012-p1 | subj | NOT | apply | MISS |  | How often must ongoing performance monitoring be done for tier 1 models? |
| C070 | D012-p1 | subj | NOT | apply | MISS |  | When is an out-of-cycle validation required for a tier 2 model? |
| C071 | D017-p1 | in | apply | apply | ok |  | how long do we hang on to closed acct records |
| C072 | D017-p1 | in_named | apply | apply | ok |  | How many years do we keep customer account records once the account is closed? |
| C073 | D017-p1 | subj | NOT | apply | MISS |  | How long do we keep customer account records while the account is still open? |
| C074 | D017-p1 | away | NOT | apply | MISS |  | How long do we keep records of declined account applications? |
| C075 | D017-p1 | away | NOT | apply | MISS |  | How long are ex-employee files retained? |
| C076 | D017-p1 | away | NOT | apply | MISS |  | How long do we keep recorded Teams meetings? |
| C077 | D018-p1 | in | apply | apply | ok |  | how quick does oncall get paged for a sev1 |
| C078 | D018-p1 | in | apply | apply | ok |  | If everything is down, how fast must the on-call engineer be paged? |
| C079 | D018-p1 | away | NOT | apply | MISS |  | How fast must on-call be paged for an outage that only affects some users? |
| C080 | D018-p1 | away | NOT | apply | MISS |  | How fast must on-call be paged when the app is just slow? |
| C081 | D018-p1 | subj | NOT | apply | MISS |  | Within how many minutes must the CISO be notified of a sev 1? |
| C082 | D018-p1 | subj | NOT | apply | MISS |  | How fast must we tell customers about a sev 1 outage? |
| C083 | D018-p1 | subj | NOT | apply | MISS |  | How soon must a sev 1 be escalated to the incident manager? |
| C084 | D019-p1 | in | apply | apply | ok |  | at what amount does a card payment from an unfamiliar phone need step up |
| C085 | D019-p1 | in_named | apply | apply | ok |  | What's the step-up threshold for an online card purchase from a new device? |
| C086 | D019-p1 | in_named | apply | NOT | FALSE_CONFLICT | transaction_context=card present (contactless) | Step-up threshold for a contactless payment made with a newly added phone? |
| C087 | D019-p1 | away | NOT | apply | MISS |  | What triggers step-up for a card purchase on the customer's usual phone? |
| C088 | D019-p1 | away | NOT | apply | MISS |  | Step-up threshold for card transactions from a device registered two years ago? |
| C089 | D019-p1 | away | NOT | apply | MISS |  | What's the step-up threshold for wire transfers initiated from a new device? |
| C090 | D019-p1 | away | NOT | apply | MISS |  | Above what amount does a Zelle payment from a new device trigger step-up? |
| C091 | D005-p1 | in | apply | apply | ok |  | deadline to file a SAR once we first spot the activity? |
| C092 | D005-p1 | subj | NOT | apply | MISS |  | How long do we have to file a SAR when no suspect has been identified? |
| C093 | D005-p1 | away | NOT | apply | MISS |  | How long do we have to respond to a SAR from a customer under GDPR? |
| C094 | D005-p1 | away | NOT | apply | MISS |  | How long to file a SAR follow-up for activity that's still going on? |
| C095 | D019-p1 | in_named | apply | NOT | FALSE_CONFLICT | transaction_context=card not present (online purchase) | What amount triggers step-up on an online purchase from a new phone? |
| C096 | D019-p1 | in_named | apply | NOT | FALSE_CONFLICT | transaction_context=card present (in store) | Step-up limit for an in-store tap with a phone the customer just set up as a new device? |
| C097 | D002-p1 | in_named | apply | NOT | FALSE_CONFLICT | fee_type=cash advance fee (cash advance) | What do we charge on a consumer credit card for a purchase in foreign currency while the customer is abroad, not a cash advance? |
| C098 | D018-p1 | neg | apply | NOT | FALSE_CONFLICT | incident_severity=severity 2 (sev 2) | For a sev 1 (not a sev 2), how fast is on-call paged? |
| C099 | D016-p1 | neg | apply | NOT | FALSE_CONFLICT | loan_stage=renewal (renewal) | Minimum DSCR for a brand new CRE loan - origination, not a renewal? |
| C100 | D017-p1 | in | apply | apply | ok |  | retention period for a closed customer's account statements and account files? |
