"""Chargeback Packet Builder. The engine reads the merchant's files; the body decides if the packet can win and is on time."""
import datetime
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, project, strays

packet = project(__file__, "chargeback_packet")
RULES = packet.load_rules()
TYPES = sorted({t for r in RULES["reason_codes"].values() for s in r["slots"] for t in s["accept"]})
ORDER = "File 1. Order O-482910, placed 2026-01-10. One pair of walking boots, $129.00. Ship to: 18 Mill Lane.\n"
MAIL = "File 2. Email from the buyer on 2026-01-15 about order O-482910: \"Is there a tracking link for my boots?\"\n"


@app(__file__, emoji="📦", name="Chargeback Packet Builder", group="Fraud and disputes",
     line="Reads a merchant's order files and builds the evidence packet, or says what is missing",
     engine_does="Sorts messy files into evidence types and writes the rebuttal letter",
     body_does="Checks required evidence, order numbers, dates, amounts and the deadline before anything is sent",
     system="You prepare chargeback evidence for a merchant. Read each file and record what it is. Copy references and dates exactly.",
     inputs={"order_id": "Order number", "amount": "Disputed amount in dollars", "bought": "Purchase date", "received": "Dispute received", "today": "Today", "files": "Evidence files (paste them)"},
     samples={"Tracking shows it was delivered": {"order_id": "O-482910", "amount": "129.00", "bought": "2026-01-10", "received": "2026-02-02", "today": "2026-02-10",
                                                  "files": ORDER + MAIL + "File 3. Carrier tracking for order O-482910: delivered 2026-01-17 14:20, 18 Mill Lane, left with resident."},
              "Tracking is for another order": {"order_id": "O-482910", "amount": "129.00", "bought": "2026-01-10", "received": "2026-02-02", "today": "2026-02-10",
                                                "files": ORDER + MAIL + "File 3. Carrier tracking for order O-482190: delivered 2026-01-17 14:20, 81 Mill Lane."}})
def run(x, engine, body):
    spec = RULES["reason_codes"]["RC-02"]
    body.fact("Dispute: " + spec["name"], ["%s%s" % (s["label"], ": required" if s["required"] else ": helps") for s in spec["slots"]])
    d = engine.ask("Order %s, $%s, bought %s. The cardholder says it never arrived.\n\n%s\n\nFor each file give its type, the order number written in it, its date and any dollar amount "
                   "(0 if none)."
                   % (x.order_id, x.amount, x.bought, x.files), {"files": [{"type": tuple(TYPES), "order_number": str, "date": str, "amount": float}]})
    docs = []
    for i, f in enumerate(d["files"], 1):
        day = re.search(r"\d{4}-\d\d-\d\d", f["date"])   # a carrier line often adds the time of day
        f["date"] = day.group(0) if day else ""
        doc = {"doc_id": "File %d" % i, "doc_type": f["type"], "ref_id": f["order_number"] or "none", "doc_date": f["date"], "pages": 1}
        docs.append(dict(doc, amount_cents=round(f["amount"] * 100)) if f["amount"] else doc)
        body.check("File %d was read as written" % i, f["date"].strip() and f["date"] in x.files and f["order_number"] in x.files, "%s, %s, %s" % (f["type"], f["order_number"], f["date"]))
    if body.failed:
        return body.hold("A person reads the files")
    sent = engine.until("Files:\n%s\n\nThe cardholder's bank asks for proof about order %s, $%s, because the cardholder says it never arrived. Write a three sentence letter to that bank for the merchant. Say when the order was placed, "
                        "what the carrier recorded and which files are attached. Refer to the buyer as the cardholder." % (x.files, x.order_id, x.amount), {"letter": str},
                        lambda a: (body.check("The letter is written to the bank, not the buyer", not re.search(r"\b(your order|you ordered|your purchase|if you have|your boots)\b", a["letter"], re.I), a["letter"]),
                                   body.check("It claims no shipping date the files lack", re.search(r"shipped|dispatched", x.files, re.I) or not re.search(r"shipped on|dispatched on", a["letter"], re.I))))
    d["letter"] = " ".join(t.strip() for t in sent["letter"].splitlines() if t.strip() and not re.match(r"\s*(dear|sincerely|regards|yours|\[|merchant)", t, re.I))   # greeting and signature are the merchant's
    case = {"case_id": "NEW", "order_id": x.order_id, "amount_cents": round(float(x.amount) * 100), "reason_code": "RC-02", "received_date": x.received,
            "txn_date": x.bought, "submitted_date": "", "docs": docs}
    result = packet.check_case(case, RULES, datetime.date.fromisoformat(x.today))
    for p in result["problems"]:
        body.check(p["kind"].replace("_", " ").capitalize(), False, p["detail"])
    body.fact("Deadline", packet.clock_phrase(result))
    new = strays(d["letter"], x.files + x.order_id + x.amount)
    body.check("The letter adds no new figures", not new, new)
    body.finish("Packet ready to send", d["letter"], held="Do not send yet")
