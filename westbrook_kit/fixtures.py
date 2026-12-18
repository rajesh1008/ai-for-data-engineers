"""Deterministic synthetic fixtures for the Westbrook Logistics running case.

The generator is seeded so that every reader, every test run and every chapter
sees exactly the same records. Nothing here is drawn from a real company.
"""
from __future__ import annotations

import datetime as dt
import random
from dataclasses import dataclass, field

AS_OF = dt.date(2026, 3, 16)  # the Monday the Chapter 1 scene takes place
CUSTOMERS = ["Halvorsen Home", "Pellham Foods", "Corrigan Tools", "Ashby Outdoor", "Verity Pharma"]
WAREHOUSES = ["CHI-04", "CHI-11", "IND-02", "MKE-01", "STL-07"]
CARRIERS = ["Lakeshore Line", "Prairie Haul", "Westbrook Fleet"]
STATUSES = ["PICKED", "LOADED", "IN_TRANSIT", "DELIVERED"]


@dataclass
class Shipment:
    shipment_id: str
    customer: str
    origin: str
    carrier: str
    promised_date: dt.date
    status: str
    delivered_date: dt.date | None
    status_updated: dt.date


@dataclass
class Document:
    doc_id: str
    doc_type: str  # bill_of_lading | proof_of_delivery | rate_confirmation | email
    shipment_id: str
    text: str
    labels: dict = field(default_factory=dict)  # ground truth, for evaluation only


def _rng(seed: int = 12) -> random.Random:
    return random.Random(seed)


def make_shipments(n: int = 400, seed: int = 12) -> list[Shipment]:
    """The operational truth, as the transport management system (TMS) holds it."""
    r = _rng(seed)
    out = []
    for i in range(n):
        promised = AS_OF - dt.timedelta(days=r.randint(-6, 20))
        # most shipments arrive on or before the promised date; a tail arrives late
        slip = r.choices([-2, -1, 0, 1, 2, 4], weights=[10, 30, 48, 6, 4, 2])[0]
        arrival = promised + dt.timedelta(days=slip)
        if arrival < AS_OF:
            status, delivered = "DELIVERED", arrival
        else:
            status, delivered = r.choice(STATUSES[:3]), None
        updated = delivered or (AS_OF - dt.timedelta(days=r.randint(0, 2)))
        out.append(Shipment(f"WB-{260000 + i}", r.choice(CUSTOMERS), r.choice(WAREHOUSES),
                            r.choice(CARRIERS), promised, status, delivered, updated))
    return out


def lake_copy(shipments: list[Shipment], stalled_since: dt.date = AS_OF - dt.timedelta(days=9)) -> list[dict]:
    """The lakehouse copy of shipment status.

    The nightly load kept writing empty partitions after `stalled_since`, so the
    copy still shows every shipment as it stood nine days ago. The load log says
    SUCCESS every night. This is the silent failure the book keeps returning to.
    """
    rows = []
    for s in shipments:
        if s.status_updated <= stalled_since:
            status, delivered = s.status, s.delivered_date
        else:
            # what the shipment looked like on the last real load
            status = "IN_TRANSIT" if s.status == "DELIVERED" else s.status
            delivered = None
        rows.append({"shipment_id": s.shipment_id, "customer": s.customer, "promised_date": s.promised_date,
                     "status": status, "delivered_date": delivered})
    return rows


def load_log(stalled_since: dt.date = AS_OF - dt.timedelta(days=9)) -> list[dict]:
    """Nightly load log for the shipment-status table: one row per partition.

    Every run reports SUCCESS. Row counts drop to zero after the stall, which only
    a content check notices; a partition-date check passes every night.
    """
    log = []
    day = AS_OF - dt.timedelta(days=21)
    r = _rng(7)
    while day < AS_OF:
        rows = 0 if day > stalled_since else r.randint(1800, 2400)
        log.append({"partition_date": day, "run_status": "SUCCESS", "rows_written": rows})
        day += dt.timedelta(days=1)
    return log


_BOL = ("BILL OF LADING  No. {bol}\nShipper: Westbrook Logistics, {origin}\nConsignee: {customer}\n"
        "Carrier: {carrier}   Pro number: {pro}\nCustomer reference: {ref}\nContact: dispatch desk {phone}\n"
        "Pieces: {pieces}   Weight (lb): {weight}\nShipment: {sid}\n")
_RATECONF = ("RATE CONFIRMATION\nCarrier: {carrier}\nLane: {origin} to {customer}\nLinehaul rate: USD {rate}\n"
             "Reference bill of lading: {bol}\nShipment: {sid}\n")
_EMAIL = ("From: {customer_l}@example.com\nSubject: RE: delivery {sid}\n\nHi team, the PO {ref} still shows open on our side. "
          "Can someone call me on {phone}? Thanks.\n")


def make_documents(shipments: list[Shipment], n: int = 240, seed: int = 31) -> list[Document]:
    """Bills of lading and customer emails with planted look-alike identifiers.

    Customer references follow formats like 312-555-0148 (Pellham Foods uses
    phone-shaped PO numbers), which a careless phone-number scrubber removes.
    Ground-truth labels mark which spans are personal data and which are references.
    """
    r = _rng(seed)
    docs = []
    for i in range(n):
        s = r.choice(shipments)
        phone = f"({r.randint(200, 989)}) 555-{r.randint(100, 199):04d}"
        if s.customer == "Pellham Foods":
            ref = f"{r.randint(200, 989)}-555-{r.randint(1000, 9999)}"  # phone-shaped PO number
        else:
            ref = f"PO-{r.randint(10000, 99999)}"
        roll = r.random()
        if roll < 0.6:
            text = _BOL.format(bol=f"BL{700000 + i}", origin=s.origin, customer=s.customer, carrier=s.carrier,
                               pro=f"{r.randint(10**8, 10**9 - 1)}", ref=ref, phone=phone,
                               pieces=r.randint(1, 40), weight=r.randint(200, 42000), sid=s.shipment_id)
            dtype = "bill_of_lading"
            if r.random() < 0.3:  # a poor scan: OCR mangles the header
                text = text.replace("BILL OF LADING", r.choice(["BILL 0F LAD1NG", "B1LL OF LAOING", "8ILL OF LADING"]))
        elif roll < 0.72:
            text = _RATECONF.format(carrier=s.carrier, origin=s.origin, customer=s.customer,
                                    rate=f"{r.randint(900, 4800)}.00", bol=f"BL{700000 + i}", sid=s.shipment_id)
            dtype = "rate_confirmation"
            phone = ref = None
        else:
            text = _EMAIL.format(customer_l=s.customer.split()[0].lower(), sid=s.shipment_id, ref=ref, phone=phone)
            dtype = "email"
        if dtype == "email" and r.random() < 0.25:  # a forwarded bill of lading pasted into the email body
            text += "\n---------- Forwarded ----------\nBILL OF LADING  No. BL" + str(700000 + i) + "\n"
        docs.append(Document(f"D{100000 + i}", dtype, s.shipment_id, text,
                             labels={"pii_spans": [phone] if phone else [], "reference_spans": [ref] if ref else []}))
    return docs


def make_holdout_documents(shipments: list[Shipment], n: int = 60, seed: int = 97) -> list[Document]:
    """A held-out set written by a different customer portal.

    The portal labels the reference "Your ref" instead of "Customer reference",
    a format the context-aware scrubber's rule was never shown.
    """
    r = _rng(seed)
    docs = []
    for i in range(n):
        s = r.choice(shipments)
        phone = f"({r.randint(200, 989)}) 555-{r.randint(100, 199):04d}"
        ref = f"{r.randint(200, 989)}-555-{r.randint(1000, 9999)}"
        text = (f"PORTAL DELIVERY NOTICE\nShipment: {s.shipment_id}\nYour ref {ref}\n"
                f"Driver contact {phone}\n")
        docs.append(Document(f"H{500000 + i}", "portal_notice", s.shipment_id, text,
                             labels={"pii_spans": [phone], "reference_spans": [ref]}))
    return docs
