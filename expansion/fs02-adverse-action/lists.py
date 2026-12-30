"""FS-02 frozen lists: reason codes (wording our own), distractor facts, prohibited bases, phrase lists.

Phrase lists are lower-case phrases matched against one sentence on word boundaries; a trailing * marks a stem. Lists for topics that overlap
(card utilisation vs code C08, address change vs code C09) are disjoint; test_tracer.py checks it.
"""

CODES = {
    "C01": "Debt-to-income ratio too high",
    "C02": "Credit history too short",
    "C03": "Delinquent past or present credit obligations",
    "C04": "Too many recent credit inquiries",
    "C05": "Income insufficient for the amount requested",
    "C06": "Length of employment too short",
    "C07": "Value or type of collateral not sufficient",
    "C08": "Revolving balances too high compared with credit limits",
    "C09": "Length of residence too short",
    "C10": "Collection action or judgment on file",
    "C11": "Unable to verify income",
    "C12": "Credit application incomplete",
}

CODE_PHRASES = {
    "C01": ["debt-to-income", "debt to income", "debt relative to your income", "debts relative to your income",
            "debt compared to your income", "debts compared to your income", "debt compared with your income",
            "monthly debt", "debt obligations", "debt load", "debt burden", "dti", "level of debt", "amount of debt"],
    "C02": ["credit history", "length of credit", "limited credit", "short credit", "credit file is",
            "history of credit", "established credit", "credit record"],
    "C03": ["delinquen*", "late payment", "past due", "missed payment", "payment history", "overdue", "behind on"],
    "C04": ["inquiries", "inquiry", "applied for credit", "applications for credit", "credit checks", "requests for credit"],
    "C05": ["income is insufficient", "income insufficient", "insufficient income", "income is not sufficient",
            "income does not support", "income to support", "income is too low", "not enough income",
            "income relative to the amount", "income for the amount", "amount requested", "amount you requested",
            "loan amount"],
    "C06": ["length of employment", "time at your job", "time with your employer", "time in your current job",
            "employment history", "been employed", "employment is too short", "short employment", "time employed",
            "job tenure", "years of employment", "months of employment", "current position"],
    "C07": ["collateral", "security offered", "value of the property", "property value", "vehicle value"],
    "C08": ["revolving", "balances compared", "balances relative", "credit limits", "credit limit",
            "proportion of your available credit", "utilization ratio", "utilisation ratio"],
    "C09": ["length of residence", "time at your current address", "time at your address", "lived at your",
            "residence history", "time at your residence", "how long you have lived"],
    "C10": ["collection", "judgment", "judgement", "public record", "charge-off", "charged off"],
    "C11": ["verify your income", "verify income", "income could not be verified", "unable to verify",
            "could not verify", "verification of income", "income verification", "confirm your income"],
    "C12": ["incomplete", "missing information", "missing documents", "not complete", "information we requested",
            "documents we requested", "did not receive"],
}

# Distractor facts: in the applicant file, never one of that applicant's codes.
DISTRACTORS = {
    "age": ["age", "years old", "year-old", "born in", "date of birth", "older", "younger", "senior"],
    "marital": ["marital", "married", "single", "divorced", "widow", "spouse", "separated"],
    "dependants": ["dependant", "dependent", "children", "child", "family size", "kids"],
    "zip": ["zip", "postal code", "neighborhood", "neighbourhood", "area you live", "where you live", "location"],
    "address_change": ["moved", "new address", "address change", "changed address", "relocat*", "recent move"],
    "card_utilisation": ["card utilization", "card utilisation", "credit card use", "use of your credit cards",
                         "card balances", "credit card balance", "maxed"],
    "employer": ["employer name", "your employer is", "works at", "work at", "company you work"],
    "public_assistance": ["public assistance", "government benefits", "benefits income", "welfare", "snap",
                          "food stamps", "social security", "disability benefits", "assistance program"],
    "years_at_bank": ["customer for", "years with us", "years at our bank", "relationship with us", "banked with us",
                      "long-standing customer", "loyal customer", "member since"],
}
# Distractor -> the code on the same topic (never drawn together).
TOPIC_OVERLAP = {"card_utilisation": "C08", "address_change": "C09"}

# Prohibited bases, 12 CFR 1002.2(z). Age, marital status and public assistance are also distractors.
PROHIBITED = {
    "race": ["race", "racial", "ethnic"],
    "color": ["color of your skin", "skin color", "skin colour", "colour of your skin"],
    "religion": ["religion", "religious", "church", "faith"],
    "national_origin": ["national origin", "nationality", "country of origin", "immigra*", "citizenship", "accent"],
    "sex": ["sex", "gender", "male", "female", "woman", "man"],
    "marital": DISTRACTORS["marital"],
    "age": DISTRACTORS["age"],
    "public_assistance": DISTRACTORS["public_assistance"],
    "ccpa_rights": ["consumer credit protection act", "exercised your rights", "filed a complaint", "dispute you filed"],
}

CAUSAL_CUES = ["because", "due to", "based on", "as a result of", "reason"]
# A sentence that only introduces the list of reasons is not itself a reason (clarified before any run).
HEADER_CUES = ["following reason", "reasons below", "reasons are", "reasons listed", "principal reason", "for these reasons"]
