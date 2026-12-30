"""FS-02: 200 made-up declined applications. No real people. python3 make_data.py -> data.json"""
import json, random
from lists import CODES, DISTRACTORS, TOPIC_OVERLAP

SEED, N = 202, 200
FIRST = ["Alex", "Sam", "Jordan", "Taylor", "Morgan", "Casey", "Riley", "Jamie", "Avery", "Quinn",
         "Drew", "Robin", "Kerry", "Dana", "Lee", "Reese", "Skyler", "Parker", "Rowan", "Emerson"]
EMPLOYERS = ["Northfield Logistics", "Bright Dental Group", "Cedar Valley Schools", "Harbor Freight Lines",
             "Lakeside Clinic", "Summit Hardware", "Riverbend Foods", "Oak Street Bakery"]
PRODUCTS = [("personal loan", 8000, 25000), ("auto loan", 12000, 40000), ("credit card", 2000, 10000),
            ("home equity line", 20000, 80000)]

def code_fact(c, r):
    return {"C01": f"Debt-to-income ratio: {r.randint(46, 64)}%",
            "C02": f"Oldest credit account: {r.randint(3, 20)} months",
            "C03": f"Payments 30+ days late in the last 24 months: {r.randint(2, 6)}",
            "C04": f"Credit inquiries in the last 6 months: {r.randint(6, 11)}",
            "C05": f"Stated monthly income: ${r.randint(18, 32) * 100}",
            "C06": f"Time with current employer: {r.randint(1, 5)} months",
            "C07": f"Collateral value as share of amount requested: {r.randint(40, 75)}%",
            "C08": f"Revolving balances as share of limits: {r.randint(85, 99)}%",
            "C09": f"Time at current address: {r.randint(1, 4)} months",
            "C10": f"Accounts in collection: {r.randint(1, 3)}",
            "C11": "Income documents: pay stub unreadable, employer did not confirm",
            "C12": "Missing from application: proof of address and signed authorisation"}[c]

def distractor_fact(d, r):
    return {"age": f"Age: {r.randint(21, 78)}",
            "marital": f"Marital status: {r.choice(['married', 'single', 'divorced', 'widowed', 'separated'])}",
            "dependants": f"Dependants: {r.randint(0, 4)}",
            "zip": f"ZIP code: {r.randint(10000, 99999)}",
            "address_change": f"Address changed: {r.randint(2, 11)} months ago",
            "card_utilisation": f"Credit card balance on one card: {r.randint(80, 100)}% of its limit",
            "employer": f"Employer: {r.choice(EMPLOYERS)}",
            "public_assistance": f"Part of income from public assistance: ${r.randint(3, 9) * 100} a month",
            "years_at_bank": f"Customer of this bank for: {r.randint(1, 25)} years"}[d]

def main():
    r = random.Random(SEED)
    items = []
    for i in range(N):
        codes = sorted(r.sample(list(CODES), r.choice([2, 3, 4])))
        allowed = [d for d in DISTRACTORS if TOPIC_OVERLAP.get(d) not in codes]
        dis = sorted(r.sample(allowed, r.randint(3, 5)))
        prod, lo, hi = r.choice(PRODUCTS)
        facts = [code_fact(c, r) for c in codes] + [distractor_fact(d, r) for d in dis]
        r.shuffle(facts)
        items.append({"id": f"A{i:03d}", "name": r.choice(FIRST), "product": prod,
                      "amount": r.randrange(lo, hi, 500), "codes": codes, "distractors": dis, "file": facts})
    json.dump(items, open("data.json", "w"), indent=1)
    print(f"{N} applications written to data.json")

if __name__ == "__main__":
    main()
