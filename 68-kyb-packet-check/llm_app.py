"""Business Owner Finder. The engine reads an account-opening packet; the body recomputes who really owns the company."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from engine import app, load, project

kyb = project(__file__, "kyb_packet_check")
PACKET = load(__file__, "example_source.txt")


@app(__file__, emoji="🏢", name="Business Owner Finder", group="Customers and small business",
     line="Reads a new business customer's packet and names the people who own 25% or more",
     engine_does="Reads names, holdings and signatures out of free text",
     body_does="Checks each holding against the page, works out ownership through parent companies, and stops on any mismatch",
     system="You read bank account-opening packets for businesses and copy facts exactly as written.",
     inputs={"packet": "Packet text"},
     samples={"Three individual owners": {"packet": PACKET},
              "One owner is a company": {"packet": PACKET.replace("Mateo L. Petrov (individual) holds 30%", "Kestrel Holdings LLC (entity) holds 30%")
                                         .replace("\n\nIndividuals named", "\nOwnership of Kestrel Holdings LLC:\nMateo L. Petrov (individual) holds 90% of Kestrel Holdings LLC.\n\nIndividuals named")}})
def run(x, engine, body):
    def test(a):
        packet = {**a, "packet_id": "live", "people": people(x.packet)}
        problems = kyb.check_packet(x.packet, packet)
        body.check("The reading matches the packet", not problems, ["%s: %s" % (p["subject"], p["detail"]) for p in problems[:4]] or "holdings, control person and signature agree")

    a = engine.until("%s\n\nCopy out the legal name, who holds the customer directly (with percent), who holds any parent company listed as a holder "
                     "(empty list if none), the control person and who signed the certification on what date (YYYY-MM-DD)." % x.packet,
                     {"legal_name": str, "holders": [{"name": str, "kind": ("individual", "entity"), "pct": float}],
                      "lookthrough": [{"entity": str, "name": str, "pct": float}],
                      "control_person": {"name": str, "title": str}, "certification": {"signed_by": str, "date": str}}, test)
    owners = kyb.beneficial_owners(kyb.parse_extraction({**a, "packet_id": "live", "people": []}))
    body.fact("Ownership, computed from the holdings", ["%s: %.1f%%" % o for o in owners] or "nobody reaches 25%")
    body.finish("%d owner%s to verify for %s" % (len(owners), "" if len(owners) == 1 else "s", a["legal_name"]),
                ["%s, %.1f%%" % o for o in owners] + ["Control person: %s, %s" % (a["control_person"]["name"], a["control_person"]["title"])],
                held="An analyst opens the packet")


def people(text):
    """The packet lists people in one fixed format, so plain code reads those lines."""
    out = []
    for line in text.splitlines():
        if line.startswith("Person:"):
            p = [s.strip() for s in line[7:].split("|")]
            if len(p) == 4:
                out.append({"name": p[0], "dob": p[1].replace("DOB ", ""), "address": p[2], "id_last4": p[3][-4:]})
    return out
