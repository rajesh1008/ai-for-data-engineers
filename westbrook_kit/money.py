"""Chapter 2 fixtures: the records behind Westbrook's value map.

Keying records, the rekey audit, the service-level credit history, the incident
log of decisions taken on wrong figures, the migration cost base, the customer
service cost base, the tables the shipment agent reads, and the vendor's proposal.
Every record is synthetic and fixed (no random draws), so the book's numbers can be
reproduced exactly. Dates are ISO 8601; currency is US dollars.
"""
from __future__ import annotations

from dataclasses import dataclass

AS_OF = "2026-04-06"        # the Monday of Martin Hollings's second review
LOADED_RATE_KEYING = 31.40  # $/hour: keyer wage $23.25 x 1.35 on-cost (HR rate card, March 2026)


@dataclass(frozen=True)
class DocType:
    name: str
    per_month: int          # documents keyed per month (keying system, Jan to Mar 2026 average)
    minutes: float          # median handling minutes per document (timed sample, Feb 2026)
    fields: int             # fields keyed per document
    stp_planned: float      # planning assumption: share validated without a person (grade B)
    review_seconds: int     # seconds a person needs to confirm one routed document


DOC_TYPES = [
    DocType("proof_of_delivery", 52_000, 0.52, 4, 0.75, 20),
    DocType("bill_of_lading", 31_000, 0.80, 9, 0.60, 30),
    DocType("carrier_invoice", 14_000, 1.60, 12, 0.55, 45),
    DocType("rate_confirmation", 6_000, 1.40, 8, 0.50, 40),
    DocType("customs_entry", 2_000, 3.00, 22, 0.20, 90),
    DocType("email_instruction", 15_000, 0.90, 5, 0.35, 30),
]

KEYERS = 11
PRODUCTIVE_HOURS_PER_KEYER = 1_840   # per year, after leave and training (HR)

# Rekey audit, February 2026: documents keyed twice by different people, then adjudicated.
# (documents sampled, fields compared, fields wrong in the production entry)
REKEY_AUDIT = {
    "proof_of_delivery": (100, 400, 3),
    "bill_of_lading": (100, 900, 11),
    "carrier_invoice": (80, 960, 14),
    "rate_confirmation": (50, 400, 5),
    "customs_entry": (20, 440, 9),
    "email_instruction": (50, 250, 4),
}


@dataclass(frozen=True)
class Credit:
    credit_id: str
    month: str              # YYYY-MM the credit was issued
    customer: str
    amount: float
    recorded_cause: str     # as coded by the account team when the credit was issued
    data_share: float       # share attributable to a data error after root-cause review (1.0 = all)
    mechanism: str          # which data failure: keying | stale | none
    note: str = ""


# Service-level credits issued April 2024 to March 2026. Contracts with the five largest
# customers pay a credit when reported on-time accuracy or invoice accuracy falls below the
# contracted level in a month. C-2025-14 is the Try It Yourself failure injection: recorded as
# DATA_ACCURACY in full, but the review found half of it was a warehouse delay at CHI-11.
CREDITS = [
    Credit("C-2024-01", "2024-04", "Halvorsen Home", 96_000, "DATA_ACCURACY", 1.0, "stale", "scorecard from a two-day-old copy"),
    Credit("C-2024-02", "2024-05", "Pellham Foods", 41_500, "INVOICE_ERROR", 1.0, "keying", "accessorial charges keyed twice"),
    Credit("C-2024-03", "2024-06", "Corrigan Tools", 128_000, "LATE_DELIVERY", 0.0, "none", "carrier capacity, Memorial Day week"),
    Credit("C-2024-04", "2024-07", "Ashby Outdoor", 22_750, "INVOICE_ERROR", 1.0, "keying", "weights keyed in kg as lb"),
    Credit("C-2024-05", "2024-08", "Verity Pharma", 187_000, "LATE_DELIVERY", 0.0, "none", "temperature-controlled trailer failure"),
    Credit("C-2024-06", "2024-09", "Halvorsen Home", 64_000, "DATA_ACCURACY", 1.0, "keying", "POD dates keyed from the wrong page"),
    Credit("C-2024-07", "2024-10", "Pellham Foods", 38_200, "DATA_ACCURACY", 0.5, "keying", "half carrier dispute, half keyed reference"),
    Credit("C-2024-08", "2024-11", "Corrigan Tools", 51_300, "INVOICE_ERROR", 1.0, "keying", "fuel surcharge table not updated"),
    Credit("C-2024-09", "2024-12", "Halvorsen Home", 212_000, "LATE_DELIVERY", 0.0, "none", "peak season, CHI-04 dock congestion"),
    Credit("C-2025-01", "2025-01", "Ashby Outdoor", 18_400, "DATA_ACCURACY", 1.0, "stale", "monthly report from a stalled load"),
    Credit("C-2025-02", "2025-02", "Verity Pharma", 74_000, "DATA_ACCURACY", 1.0, "keying", "lot numbers keyed wrong on BOLs"),
    Credit("C-2025-03", "2025-03", "Pellham Foods", 29_900, "INVOICE_ERROR", 1.0, "keying", "detention hours keyed as minutes"),
    Credit("C-2025-11", "2025-04", "Corrigan Tools", 44_000, "LATE_DELIVERY", 0.0, "none", "carrier strike, two lanes"),
    Credit("C-2025-12", "2025-05", "Halvorsen Home", 88_500, "DATA_ACCURACY", 1.0, "stale", "on-time figure from a nine-hour-late load"),
    Credit("C-2025-13", "2025-06", "Pellham Foods", 47_600, "INVOICE_ERROR", 1.0, "keying", "rate confirmation keyed against the wrong lane"),
    Credit("C-2025-14", "2025-08", "Halvorsen Home", 410_000, "DATA_ACCURACY", 0.5, "stale",
           "Q2 scorecard dispute; review found half was CHI-11 warehouse delay"),
    Credit("C-2025-15", "2025-09", "Verity Pharma", 156_000, "LATE_DELIVERY", 0.0, "none", "cold-chain carrier capacity"),
    Credit("C-2025-16", "2025-10", "Ashby Outdoor", 31_250, "INVOICE_ERROR", 1.0, "keying", "accessorials keyed to the wrong shipment"),
    Credit("C-2025-17", "2025-11", "Corrigan Tools", 66_000, "DATA_ACCURACY", 1.0, "stale", "lane scorecard from a four-day stall"),
    Credit("C-2025-18", "2025-12", "Halvorsen Home", 174_000, "LATE_DELIVERY", 0.0, "none", "peak season, weather"),
    Credit("C-2026-01", "2026-01", "Pellham Foods", 52_400, "DATA_ACCURACY", 1.0, "keying", "PO references lost in rekeying"),
    Credit("C-2026-02", "2026-02", "Verity Pharma", 83_000, "DATA_ACCURACY", 0.6, "keying", "lot numbers; part carrier paperwork"),
    Credit("C-2026-03", "2026-03", "Halvorsen Home", 59_000, "DATA_ACCURACY", 1.0, "stale", "the March stall (Chapter 1)"),
]

# Planning assumptions (grade B): share of data-caused credits each mechanism would have prevented,
# from replaying the twelve most recent data-caused credits against the proposed checks (Chapter 2 lab).
PREVENTION = {"keying": 0.60, "stale": 0.80, "none": 0.0}


@dataclass(frozen=True)
class Incident:
    incident_id: str
    date: str
    what_was_wrong: str
    decision_taken: str
    cost: float
    estimated_by: str        # a named person, or "" if nobody will put their name to it
    evidence: str            # document that supports the estimate, or ""


INCIDENTS = [
    Incident("INC-2025-031", "2025-05-12", "carrier scorecard from a stalled load showed Prairie Haul 22% late",
             "310 loads moved to spot carriers at a $410 premium", 127_100, "procurement lead", "spot invoices, May 2025"),
    Incident("INC-2025-047", "2025-08-04", "inbound forecast for CHI-11 read a copy three days old",
             "1,150 overtime hours booked for volume that had moved to IND-02", 50_600, "CHI-11 operations manager", "timesheets"),
    Incident("INC-2025-058", "2025-10-20", "Halvorsen QBR deck quoted an on-time figure from the lake",
             "customer requested an independent audit of the scorecard", 38_400, "account director", "audit invoice"),
    Incident("INC-2026-004", "2026-01-26", "slotting model read stale pick velocities",
             "re-slotting of 2,400 locations at IND-02, partly reversed", 0, "", ""),
    Incident("INC-2026-009", "2026-03-09", "the March stall (Chapter 1)", "none known yet; under review", 0, "", ""),
]

# Migration cost base (Chapter 22 does the migration itself).
LEGACY_ETL_LICENCE = 1_180_000     # $/year, contract renewal schedule (grade A); ends only when the last job moves
CHANGE_REQUESTS_PER_YEAR = 340
HOURS_PER_CHANGE_NOW = 26          # contractor hours per change, last 12 months of change tickets (grade A)
HOURS_PER_CHANGE_AFTER = 9         # planning assumption after migration, from 20 pilot jobs (grade B)
CONTRACTOR_RATE = 145.0            # $/hour

# Customer service cost base for the shipment agent.
SHIPMENT_QUERIES_PER_YEAR = 410_000
COST_PER_CONTACT = 4.10            # $ per handled contact, service-centre cost / contacts, FY2025 (grade A)

# The tables the shipment agent would read, and what each needs before the agent may start.
# (table, has_contract, content_freshness_check, entitlement_filter, validated_source)
AGENT_TABLES = [
    ("shipment_status", True, True, True, True),
    ("shipment_events", True, False, True, True),
    ("proof_of_delivery_fields", False, False, True, False),
    ("customer_accounts", True, True, True, True),
    ("rate_confirmations", False, False, False, False),
    ("carrier_eta", False, True, True, False),
    ("exceptions_open", True, False, True, True),
    ("warehouse_inventory", True, True, True, True),
    ("invoice_lines", False, False, False, False),
    ("customer_contacts", True, False, False, True),
    ("lane_scorecards", False, False, True, False),
]

# Brightline Data Systems' proposal, as it reached the board (vendor claims).
VENDOR_LINES = [
    ("Document keying automated", "120,000 docs x 12 x $4.20 'industry cost per document' x 70%", 120_000 * 12 * 4.20 * 0.70),
    ("Shipment queries deflected", "410,000 queries x $4.10 x 90% deflection", 410_000 * 4.10 * 0.90),
    ("Decision uplift", "0.25% of $3.2B revenue", 3_200_000_000 * 0.0025),
]
