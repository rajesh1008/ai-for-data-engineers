"""Chapter 16: the systems of record the extraction is checked against.

Built from the answer key of the page corpus and then damaged, so that
the paper is right and the record wrong in some cases (keying), the
record is right and the paper wrong in others, and both are right and
still disagree in a few (a short delivery, a weight ticket). A real
transport management system is not the answer key; the fixture can
show the mechanism and the arithmetic and cannot show Westbrook's
rates. The damage rates are assumptions.
"""
import datetime as dt
import random
import re
from dataclasses import dataclass

DAMAGE = dict(missing=0.06, keying=0.02, paper=0.03, short=0.03,
              weight=0.03, date_off=0.03)       # assumed


@dataclass
class Order:
    shipment: str
    customer: str = None
    po: str = None
    carrier: str = None
    pieces: int = None
    weight: int = None
    delivered: dt.date = None


class Records:
    """Three tables and the answer key to their faults. Fault kinds:
    keying (the record is wrong), paper (the page is wrong), real
    (both right, and they differ), missing (no record), collision
    (two documents drew the same random id: a fixture artefact)."""

    def __init__(self):
        self.orders, self.loads, self.billing = {}, {}, {}
        self.fault = {}


def _int(s):
    return int(re.sub(r"[^0-9]", "", s))


def _money(s):
    return round(float(s.replace(",", "")), 2)


def build(docs, seed=163, damage=DAMAGE):
    """Records from the answer key of the extracted documents."""
    r = random.Random(seed)
    rec = Records()
    owner = {}
    for d in docs:
        t = d.truth
        ship = t.get("shipment")
        if d.dtype in ("bill_of_lading", "proof_of_delivery",
                       "invoice", "rate_confirmation") and ship:
            if owner.setdefault(ship, d.doc_id) != d.doc_id:
                rec.fault[ship] = "collision"
                continue
        if d.dtype in ("bill_of_lading", "proof_of_delivery") and ship:
            o = rec.orders.setdefault(ship, Order(ship))
            o.customer = t.get("consignee") or t.get("customer")
            o.po = t.get("customer_po", o.po)
            o.carrier = t.get("carrier", o.carrier)
            if "pieces" in t:
                o.pieces = _int(t["pieces"])
            if "weight" in t:
                o.weight = _int(t["weight"])
            if d.true_date:
                o.delivered = d.true_date
                if r.random() < damage["date_off"]:
                    o.delivered += dt.timedelta(days=r.choice([-1, 1]))
        elif d.dtype == "invoice" and ship:
            o = rec.orders.setdefault(ship, Order(ship))
            o.customer = t.get("customer")
            if "amount_due" in t and "invoice_no" in t:
                rec.billing[t["invoice_no"]] = [
                    ship, t["customer"], _money(t["amount_due"])]
        elif d.dtype == "rate_confirmation":
            if "bl_ref" in t and "rate" in t:
                rec.loads[t["bl_ref"]] = [t.get("carrier"),
                                          _money(t["rate"])]
            if ship:
                o = rec.orders.setdefault(ship, Order(ship))
                o.carrier = t.get("carrier")
    k, p = damage["keying"], damage["paper"]
    for s in sorted(rec.orders):
        if rec.fault.get(s) == "collision":
            continue
        o = rec.orders[s]
        roll = r.random()
        if roll < damage["missing"]:
            del rec.orders[s]
            rec.fault[s] = "missing"
            continue
        roll -= damage["missing"]
        if roll < k + p and o.po:
            o.po = "PO-" + str(r.randint(1000000, 9999999))
            rec.fault[s] = "keying" if roll < k else "paper"
        elif roll < k + p + damage["short"] and o.pieces:
            o.pieces += r.randint(1, 3)
            rec.fault[s] = "real"
        elif roll < k + p + damage["short"] + damage["weight"] \
                and o.weight:
            o.weight = int(o.weight * r.uniform(1.04, 1.10))
            rec.fault[s] = "real"
    for key in sorted(rec.billing):
        if r.random() < damage["keying"]:
            rec.billing[key][2] = round(rec.billing[key][2] + 100.0, 2)
            rec.fault[key] = "keying"
    for key in sorted(rec.loads):
        if r.random() < damage["missing"]:
            del rec.loads[key]
            rec.fault[key] = "missing"
        elif r.random() < damage["keying"]:
            rec.loads[key][1] = round(rec.loads[key][1] + 50.0, 2)
            rec.fault[key] = "keying"
    return rec
