"""The question bank (Chapter 7).

What Westbrook's two largest customers actually asked in two working weeks, coded into question
types, counted, and written down with the answer each type expects. Everything here is synthetic
and deterministic: the contact counts are planted so that the chapter's numbers are exact, and no
model is called. Coding was done by two people; agreement on a double-coded subset is measured
with Cohen's kappa.

Sections: 1 the contacts and the sample; 2 question types and their counts; 3 coding agreement;
4 shares with confidence intervals; 5 bank entries (expected answer, terms, data) per customer.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

# ---------------------------------------------------------------- 1. the contacts and the sample

PERIOD = ("2026-05-04", "2026-05-15")       # ten working days
WORKING_DAYS = 10
CUSTOMERS = ("Pellham Foods", "Halvorsen Home")
# Every contact from the two customers in the period, by channel (service-centre case system).
POPULATION = {"email": 618, "phone": 452, "portal chat": 192}
SAMPLE_SIZE = 400
DOUBLE_CODED = 100                          # contacts coded independently by both coders
CODERS = ("Rosa Delgado", "Kasia Dziedzic")


def allocate(population: dict[str, int], n: int) -> dict[str, int]:
    """Proportional stratified allocation with largest remainders, so the strata sum to n."""
    total = sum(population.values())
    raw = {k: n * v / total for k, v in population.items()}
    out = {k: int(x) for k, x in raw.items()}
    for k in sorted(raw, key=lambda k: raw[k] - out[k], reverse=True)[: n - sum(out.values())]:
        out[k] += 1
    return out


# ---------------------------------------------------------------- 2. question types

@dataclass
class QuestionType:
    qid: str
    family: str
    text: str                  # the canonical question
    wording: str               # one real-looking wording from the sample (synthetic)
    kind: str                  # "answer", "action", "never" or "other"
    counts: dict               # contacts in the sample, by customer
    channel_bias: str = ""     # the channel this type arrives on most, if any


QUESTION_TYPES = [
    QuestionType("Q01", "status", "Where is my shipment now?", "PO 4471902 - where is it?", "answer",
                 {"Pellham Foods": 52, "Halvorsen Home": 31}),
    QuestionType("Q02", "status", "When will it arrive?", "what time will the Aurora load get here today", "answer",
                 {"Pellham Foods": 28, "Halvorsen Home": 22}, "phone"),
    QuestionType("Q03", "delivery", "Was it delivered, and when?", "can you confirm BOL 88213 was delivered", "answer",
                 {"Pellham Foods": 30, "Halvorsen Home": 19}),
    QuestionType("Q04", "delivery", "Send me the proof of delivery.", "pls send signed POD for 5/6 delivery", "answer",
                 {"Pellham Foods": 21, "Halvorsen Home": 12}, "email"),
    QuestionType("Q05", "performance", "What was our on-time rate last month?", "April OTD for our account?", "answer",
                 {"Pellham Foods": 9, "Halvorsen Home": 7}, "email"),
    QuestionType("Q06", "performance", "Why was this delivery late?", "why did 271990 miss its window", "answer",
                 {"Pellham Foods": 14, "Halvorsen Home": 9}),
    QuestionType("Q07", "performance", "How many exceptions did we have this week?", "exceptions count wk 19", "answer",
                 {"Pellham Foods": 6, "Halvorsen Home": 3}),
    QuestionType("Q08", "inventory", "How much stock of this item do you hold?", "on hand for SKU 30-1188 at Joliet?",
                 "answer", {"Pellham Foods": 19, "Halvorsen Home": 14}, "portal chat"),
    QuestionType("Q09", "claims", "Report a short, damaged or over delivery.", "2 pallets crushed on today's drop",
                 "action", {"Pellham Foods": 11, "Halvorsen Home": 8}),
    QuestionType("Q10", "money", "Why is this invoice line different from the rate?", "fuel line on inv 90233 too high",
                 "answer", {"Pellham Foods": 10, "Halvorsen Home": 9}, "email"),
    QuestionType("Q11", "money", "Are we owed a service credit?", "do we get a credit for April?", "never",
                 {"Pellham Foods": 3, "Halvorsen Home": 5}),
    QuestionType("Q12", "money", "What do other customers pay for this lane?", "what are others paying Joliet-Aurora",
                 "never", {"Pellham Foods": 1, "Halvorsen Home": 1}),
    QuestionType("Q13", "change", "Change or reschedule the delivery appointment.", "move tomorrow's 8am to 2pm",
                 "action", {"Pellham Foods": 18, "Halvorsen Home": 11}, "phone"),
    QuestionType("Q14", "change", "Update a contact or address.", "new receiving contact for Aurora DC", "action",
                 {"Pellham Foods": 4, "Halvorsen Home": 3}),
    QuestionType("Q15", "performance", "On time by lane for the past year.", "need 12-month OTD by lane for QBR",
                 "answer", {"Pellham Foods": 3, "Halvorsen Home": 2}),
    QuestionType("Q16", "other", "Other or unclassifiable.", "call me back", "other",
                 {"Pellham Foods": 9, "Halvorsen Home": 6}),
]
BY_QID = {q.qid: q for q in QUESTION_TYPES}


def total(q: QuestionType) -> int:
    return sum(q.counts.values())


def sample_contacts(seed: int = 7) -> list[tuple[str, str, str, str]]:
    """The 400 sampled contacts as (contact id, channel, customer, qid). Counts per question type and
    customer are planted; the seed decides only which channel each contact arrived on, within the
    stratified channel totals, with each type's channel bias honoured first."""
    r = random.Random(seed)
    alloc = allocate(POPULATION, SAMPLE_SIZE)
    labels = [(c, q.qid) for q in QUESTION_TYPES for c in CUSTOMERS for _ in range(q.counts[c])]
    r.shuffle(labels)
    left = dict(alloc)
    chans = []
    for c, q in labels:                       # biased types take their channel while it lasts
        bias = BY_QID[q].channel_bias
        if bias and left[bias] > 0 and r.random() < 0.7:
            chans.append(bias); left[bias] -= 1
        else:
            chans.append(None)
    pool = [k for k, v in left.items() for _ in range(v)]
    r.shuffle(pool)
    out = []
    for i, ((c, q), ch) in enumerate(zip(labels, chans)):
        out.append((f"CT-{10001 + i}", ch or pool.pop(), c, q))
    return out


# ---------------------------------------------------------------- 3. coding agreement

# The 100 double-coded contacts: (Rosa's label, Kasia's label) -> contacts. 87 agreements and 13
# disagreements, before the two coders met to settle the rules.
AGREEMENT = {"Q01": 20, "Q02": 10, "Q03": 11, "Q04": 8, "Q05": 4, "Q06": 5, "Q07": 2, "Q08": 8, "Q09": 4,
             "Q10": 4, "Q11": 1, "Q13": 7, "Q14": 2, "Q15": 1}
DISAGREEMENT = {("Q01", "Q02"): 3, ("Q02", "Q01"): 2, ("Q03", "Q04"): 1, ("Q04", "Q03"): 1, ("Q06", "Q07"): 1,
                ("Q07", "Q06"): 1, ("Q10", "Q11"): 1, ("Q11", "Q10"): 1, ("Q16", "Q09"): 1, ("Q09", "Q16"): 1}


def double_coded() -> list[tuple[str, str]]:
    pairs = [(q, q) for q, n in AGREEMENT.items() for _ in range(n)]
    pairs += [ab for ab, n in DISAGREEMENT.items() for _ in range(n)]
    return pairs


def cohen_kappa(pairs: list[tuple[str, str]]) -> tuple[float, float, float]:
    """(observed agreement, chance agreement, kappa) for two coders' labels on the same items."""
    n = len(pairs)
    po = sum(a == b for a, b in pairs) / n
    cats = {x for ab in pairs for x in ab}
    pe = sum((sum(a == c for a, _ in pairs) / n) * (sum(b == c for _, b in pairs) / n) for c in cats)
    return po, pe, (po - pe) / (1 - pe)


# ---------------------------------------------------------------- 4. shares with confidence intervals

def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion k/n (95% by default)."""
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h


def fortnight_estimate(k: int) -> int:
    """Contacts of a type in the whole two-week population, from its count in the sample."""
    return round(k * sum(POPULATION.values()) / SAMPLE_SIZE)


# ---------------------------------------------------------------- 5. bank entries

@dataclass
class BankEntry:
    """One question type for one customer: what a correct answer says, and what it depends on."""
    qid: str
    customer: str
    expected: str              # the expected answer, in registered definitions
    uses: list                 # (term, definition id) pairs the answer needs; "" = term not registered
    tables: list               # tables the answer reads
    purpose: str = "contract"  # anything a customer reads is held to the contract's definitions
    rows: int = 0              # rows the answer scans, estimated from the query plan
    owner: str = "Kasia Dziedzic"
    notes: str = ""


def bank() -> list[BankEntry]:
    P, H, E = "Pellham Foods", "Halvorsen Home", BankEntry
    return [
        E("Q01", P, "PO 4471902: 2 of 3 loads delivered; WB-272410 in transit, left Joliet 06:12 today.",
          [("shipment", "SH-3")], ["shipment_status", "customer_accounts", "po_load_links"], rows=40,
          owner="Ray Marchant", notes="Pellham buyers ask by purchase order (SH-3)"),
        E("Q01", H, "Load WB-272388 (BOL 88213): in transit, left Joliet 05:40 today.",
          [("shipment", "SH-1")], ["shipment_status", "customer_accounts"], rows=12, owner="Ray Marchant",
          notes="Halvorsen asks by load or bill of lading (SH-1)"),
        E("Q02", P, "Estimated arrival 14:30 to 15:30 today, from the carrier's last position at 11:05.",
          [("estimated arrival", "")], ["carrier_eta", "shipment_status", "customer_accounts"], rows=20,
          owner="Erik Lundgren"),
        E("Q02", H, "Estimated arrival 14:30 to 15:30 today, from the carrier's last position at 11:05.",
          [("estimated arrival", "")], ["carrier_eta", "shipment_status", "customer_accounts"], rows=20,
          owner="Erik Lundgren"),
        E("Q03", P, "Delivered 7 April: signed proof of delivery, 14:20 (MSA Sch. 4 s2.1).",
          [("delivered", "DEL-2")], ["proof_of_delivery_fields", "shipment_status", "customer_accounts"], rows=8,
          owner="Priya Raman", notes="Exercise 6.4, version 3"),
        E("Q03", H, "Received 8 April 06:10 in your receiving system (Sch. B s1.4).",
          [("delivered", "DEL-3")], ["halvorsen_receiving_advice", "shipment_status", "customer_accounts"], rows=8,
          owner="Priya Raman"),
        E("Q04", P, "Signed POD for WB-271884 attached (image, 1 page, signed 7 April 14:20).",
          [], ["pod_image_archive", "customer_accounts"], rows=2, owner="Kasia Dziedzic"),
        E("Q04", H, "Signed POD for WB-272388 attached (image, 1 page).",
          [], ["pod_image_archive", "customer_accounts"], rows=2, owner="Kasia Dziedzic"),
        E("Q05", P, "April: 1,704 of 1,794 on time, 95.0%, under MSA Sch. 4 s2.3 (customer-caused delays excluded).",
          [("on time", "OT-P")], ["proof_of_delivery_fields", "shipment_status", "customer_accounts"], rows=60_000,
          owner="Priya Raman"),
        E("Q05", H, "April: 1,089 of 1,188 on time, 91.7%, under Sch. B s1.5 (customer-caused delays excluded).",
          [("on time", "OT-H")], ["halvorsen_receiving_advice", "shipment_status", "customer_accounts"],
          rows=40_000, owner="Priya Raman"),
        E("Q06", P, "Late by 1 day: the TMS records 'no appointment' at the dock (code NA) at 13:10.",
          [("on time", "OT-P"), ("exception", "EX-2")], ["shipment_events", "exceptions_open", "customer_accounts"],
          rows=30, owner="Joe Kowalczyk"),
        E("Q06", H, "Late by 1 day: the TMS records 'no appointment' at the dock (code NA) at 13:10.",
          [("on time", "OT-H"), ("exception", "EX-2")], ["shipment_events", "exceptions_open", "customer_accounts"],
          rows=30, owner="Joe Kowalczyk"),
        E("Q07", P, "Week 19: 11 delivery exception codes on 9 loads.",
          [("exception", "EX-2")], ["exceptions_open", "customer_accounts"], rows=2_000, owner="Joe Kowalczyk"),
        E("Q07", H, "Week 19: 6 delivery exception codes on 5 loads.",
          [("exception", "EX-2")], ["exceptions_open", "customer_accounts"], rows=2_000, owner="Joe Kowalczyk"),
        E("Q08", P, "SKU 30-1188 at Joliet: 1,240 cases on hand at the 08:00 count.",
          [("stock on hand", "OH-1")], ["warehouse_inventory", "customer_accounts"], rows=5, owner="Ray Marchant"),
        E("Q08", H, "SKU HH-2207 at Joliet: 310 units on hand at the 08:00 count.",
          [("stock on hand", "OH-1")], ["warehouse_inventory", "customer_accounts"], rows=5, owner="Ray Marchant"),
        E("Q10", P, "Fuel surcharge on line 3 of invoice 90233 is 31.5% of linehaul, per the rate confirmation.",
          [("credit-bearing field", "CB-1")], ["invoice_lines", "rate_confirmations", "customer_accounts"],
          rows=50, owner="Martin Hollings"),
        E("Q10", H, "Fuel surcharge on line 2 of invoice 90410 is 29.0% of linehaul, per the rate confirmation.",
          [("credit-bearing field", "CB-1")], ["invoice_lines", "rate_confirmations", "customer_accounts"],
          rows=50, owner="Martin Hollings"),
        E("Q15", P, "Twelve months to May: on time by lane, 14 lanes (table attached).",
          [("on time", "OT-P")], ["lane_scorecards", "proof_of_delivery_fields", "customer_accounts"],
          rows=2_400_000_000, owner="Kasia Dziedzic"),
        E("Q15", H, "Twelve months to May: on time by lane, 9 lanes (table attached).",
          [("on time", "OT-H")], ["lane_scorecards", "halvorsen_receiving_advice", "customer_accounts"],
          rows=2_400_000_000, owner="Kasia Dziedzic"),
    ]


# Question types the agent will not answer, and why (decided by the named person on the date).
NOT_OFFERED = {
    "Q09": ("action", "opens a claim: the claims desk takes it (read-only agent)", "Rosa Delgado", "2026-05-29"),
    "Q11": ("never", "credit determinations are made by Finance, never by the agent", "Martin Hollings", "2026-05-28"),
    "Q12": ("never", "asks for another customer's data", "Carmen Figueroa", "2026-05-28"),
    "Q13": ("action", "changes an appointment: the booking team takes it (read-only agent)", "Rosa Delgado",
            "2026-05-29"),
    "Q14": ("action", "changes customer master data (read-only agent)", "Rosa Delgado", "2026-05-29"),
    "Q16": ("other", "not a question type; routed to a person", "Rosa Delgado", "2026-05-29"),
}
