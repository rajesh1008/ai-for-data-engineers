"""The source register and the definitions checker (Chapter 6).

Three parts, all deterministic and synthetic:

1. April 2026 deliveries for Westbrook's two largest customers, Pellham Foods and Halvorsen Home.
   Each record carries the three dates Westbrook's systems hold for one delivery: the date written
   and signed on the proof of delivery (POD), the transport management system's (TMS) delivery
   event, and the date the customer's own receiving system posted the receipt. The counts are
   planted so that the chapter's numbers are exact; no model is called and nothing is measured.
2. The register: business terms, the definitions in use for each, where each is written, its
   system of record, owner, freshness, contract clause and status, and the conflicts between them.
3. The definitions checker: rules S1 to S6 that a figure, query or answer must pass before it may
   use a registered term.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

# ---------------------------------------------------------------- 1. April deliveries, three dates

MONTH = ("2026-04-01", "2026-04-30")
CUSTOMERS = ("Pellham Foods", "Halvorsen Home")

# Planted counts per customer. Key: (TMS on time, POD on time, receipt on time, customer-caused delay).
# Customer-caused delays (a rescheduled appointment, recorded in the appointment log) are late on
# every date. "On time" means on or before the requested delivery date, local time.
COMBOS = {
    "Pellham Foods": {(1, 1, 1, 0): 1628, (1, 1, 0, 0): 70, (0, 1, 1, 0): 4, (0, 1, 0, 0): 2,
                      (1, 0, 1, 0): 3, (1, 0, 0, 0): 17, (0, 0, 1, 0): 1, (0, 0, 0, 0): 69,
                      (0, 0, 0, 1): 46},
    "Halvorsen Home": {(1, 1, 1, 0): 1084, (1, 1, 0, 0): 43, (0, 1, 1, 0): 3, (0, 1, 0, 0): 1,
                       (1, 0, 1, 0): 2, (1, 0, 0, 0): 16, (0, 0, 1, 0): 0, (0, 0, 0, 0): 39,
                       (0, 0, 0, 1): 22},
}
# The delivery Ray Marchant printed on Monday 18 May: on time by the POD and the TMS, late by the
# customer's receiving system, because the receipt was posted at 06:10 the next morning.
OPENING = dict(shipment_id="WB-271884", customer="Pellham Foods", consignee="Pellham Foods DC, Aurora IL",
               requested="2026-04-07", pod_signed="2026-04-07 14:20", tms_event="2026-04-07 16:52",
               gate_in="2026-04-07 13:41", receipt_posted="2026-04-08 06:10")

# Service levels in the two contracts (synthetic). Credit: pct of the month's freight invoice for
# each full percentage point below the level, capped.
SERVICE_LEVEL = {"Pellham Foods": dict(level=92.0, credit_per_point=1.5, cap=6.0, invoice=2_840_000),
                 "Halvorsen Home": dict(level=93.0, credit_per_point=2.0, cap=8.0, invoice=1_960_000)}


@dataclass
class Delivery:
    shipment_id: str
    customer: str
    requested: str          # requested delivery date (local)
    tms_event: str          # TMS 'delivered' event, local timestamp (driver app)
    pod_signed: str         # date and time written and signed by the receiver on the POD
    receipt_posted: str     # customer's receiving system, receipt posted (local timestamp)
    customer_caused: bool   # delay attributable to the customer, per the appointment log


def _ts(day: date, hh: int, mm: int) -> str:
    return datetime(day.year, day.month, day.day, hh, mm).strftime("%Y-%m-%d %H:%M")


def build_april(seed: int = 6) -> list[Delivery]:
    """April 2026 deliveries for both customers, from the planted counts. The seed only shuffles
    which shipment carries which outcome and the clock times; the counts are fixed."""
    r = random.Random(seed)
    out: list[Delivery] = []
    n = 0
    for cust in CUSTOMERS:
        keys = [k for k, c in COMBOS[cust].items() for _ in range(c)]
        r.shuffle(keys)
        for tms_ok, pod_ok, rc_ok, cc in keys:
            n += 1
            req = date(2026, 4, 1) + timedelta(days=r.randrange(30))
            sid = f"WB-{270000 + n}"

            def when(ok, lo, hi):
                d = req if ok else req + timedelta(days=1 + (r.random() < 0.2))
                return _ts(d, r.randint(lo, hi), r.choice((0, 5, 10, 20, 35, 50)))
            pod = when(pod_ok, 7, 21)
            tms = when(tms_ok, 7, 22)
            rc = when(rc_ok, 8, 23) if rc_ok else _ts(req + timedelta(days=1 + (r.random() < 0.15)), r.randint(5, 11), 10)
            out.append(Delivery(sid, cust, req.isoformat(), tms, pod, rc, bool(cc)))
    return out


def on_time(d: Delivery, date_field: str) -> bool:
    return getattr(d, date_field)[:10] <= d.requested


# ---------------------------------------------------------------- 2. the register

@dataclass
class Definition:
    did: str
    term: str
    text: str
    date_field: str | None      # the date read, if any
    excludes_customer_caused: bool
    unit: str                   # what is counted
    written_in: str             # no artefact, no definition
    system_of_record: str
    owner: str                  # "" if nobody owns it
    max_lag_hours: int          # max age of the last load
    clause: str = ""            # contract clause, if any
    scope: str = "all"          # a customer name, or "all"
    purpose: str = "operations"  # "contract" or "operations"
    in_force: tuple = ("2000-01-01", "9999-12-31")
    status: str = "in force"    # in force, superseded, announced


@dataclass
class Term:
    term: str
    steward: str                # a named Westbrook person accountable for the term; "" if none
    definitions: list = field(default_factory=list)


WESTBROOK_PEOPLE = {"Aidan Dunleavy", "Linda Kessler", "Ray Marchant", "Carmen Figueroa", "Chidi Abara",
                    "Martin Hollings", "Erik Lundgren", "Kasia Dziedzic", "Priya Raman", "Owen Tait",
                    "Joe Kowalczyk"}

# System-of-record freshness on Friday 22 May 2026 at 09:00 Central: the last successful load.
LAST_LOAD = {"TMS delivery events": "2026-05-22 06:40", "POD image archive and reader": "2026-05-22 07:15",
             "Pellham receiving file (daily, by 07:00)": "2026-05-22 07:02",
             "Halvorsen receiving advice (EDI)": "2026-05-19 07:05",
             "TMS exception codes": "2026-05-22 06:40", "TMS loads": "2026-05-22 06:40",
             "Westbrook order management": "2026-05-22 06:55", "Pellham purchase orders (EDI)": "2026-05-22 05:30",
             "Contract register": "2026-05-21 17:30", "Exception queue": "2026-05-22 08:50",
             "POD image archive": "2026-05-22 07:15"}


def build_register() -> dict[str, Term]:
    D = Definition
    reg = {
        "delivered": Term("delivered", "Priya Raman", [
            D("DEL-1", "delivered", "the date and time the TMS records the driver's 'delivered' event", "tms_event", False,
              "shipment", "TMS event guide v4, section 3", "TMS delivery events", "Ray Marchant", 24),
            D("DEL-2", "delivered", "the date written and signed by the receiver on the proof of delivery", "pod_signed", False,
              "shipment", "Pellham MSA Schedule 4, 2.1", "POD image archive and reader", "Kasia Dziedzic", 24,
              clause="Pellham MSA Sch. 4 s2.1", scope="Pellham Foods", purpose="contract"),
            D("DEL-3", "delivered", "the timestamp at which the customer's receiving system posts the receipt", "receipt_posted", False,
              "shipment", "Halvorsen agreement Schedule B, 1.4", "Halvorsen receiving advice (EDI)", "Priya Raman", 48,
              clause="Halvorsen Sch. B s1.4", scope="Halvorsen Home", purpose="contract"),
            D("DEL-4", "delivered", "receipt posted in Pellham's receiving system (Supplier Performance Programme, from 1 July)",
              "receipt_posted", False, "case", "Pellham letter of 11 May 2026", "Pellham receiving file (daily, by 07:00)",
              "Priya Raman", 48, clause="(none yet: announced, not agreed)", scope="Pellham Foods", purpose="contract",
              in_force=("2026-07-01", "9999-12-31"), status="announced"),
        ]),
        "on time": Term("on time", "Kasia Dziedzic", [
            D("OT-v1", "on time", "TMS delivery event on or before the requested date; all shipments", "tms_event", False,
              "shipment", "governed on-time view v1 (retired)", "TMS delivery events", "Kasia Dziedzic", 24,
              in_force=("2025-01-01", "2026-02-28"), status="superseded"),
            D("OT-v2", "on time", "TMS delivery event on or before the requested date; shipments delayed by the customer removed from the denominator",
              "tms_event", True, "shipment", "governed on-time view v2 (Chapter 4)", "TMS delivery events", "Kasia Dziedzic", 24,
              in_force=("2026-03-01", "9999-12-31")),
            D("OT-SC", "on time", "TMS delivery event on or before the requested date; all shipments (monthly customer scorecard job)",
              "tms_event", False, "shipment", "CUST_SCORECARD_M job, written 2017", "TMS delivery events", "", 24),
            D("OT-P", "on time", "POD date on or before the requested delivery date; delays attributable to the customer excluded",
              "pod_signed", True, "shipment", "Pellham MSA Schedule 4, 2.3", "POD image archive and reader", "Priya Raman", 24,
              clause="Pellham MSA Sch. 4 s2.3", scope="Pellham Foods", purpose="contract"),
            D("OT-H", "on time", "receipt posted on or before the requested delivery date; delays attributable to the customer excluded",
              "receipt_posted", True, "shipment", "Halvorsen agreement Schedule B, 1.5", "Halvorsen receiving advice (EDI)",
              "Priya Raman", 48, clause="Halvorsen Sch. B s1.5", scope="Halvorsen Home", purpose="contract"),
            D("OT-PSP", "on time", "receipt posted on or before the requested date; no exclusions stated (Pellham's programme)",
              "receipt_posted", False, "case", "Pellham letter of 11 May 2026", "Pellham receiving file (daily, by 07:00)",
              "Priya Raman", 48, clause="(none yet: announced, not agreed)", scope="Pellham Foods", purpose="contract",
              in_force=("2026-07-01", "9999-12-31"), status="announced"),
        ]),
        "shipment": Term("shipment", "Ray Marchant", [
            D("SH-1", "shipment", "one load moved under one bill of lading", None, False, "load", "TMS data dictionary 2019",
              "TMS loads", "Ray Marchant", 24),
            D("SH-2", "shipment", "one customer order line as released to the warehouse", None, False, "order line",
              "WMS order release spec", "Westbrook order management", "Ray Marchant", 24),
            D("SH-3", "shipment", "one purchase order, whatever the number of loads (Pellham's count)", None, False, "purchase order",
              "Pellham supplier manual 2025, section 6", "Pellham purchase orders (EDI)", "Priya Raman", 24, scope="Pellham Foods"),
        ]),
        "exception": Term("exception", "", [
            D("EX-1", "exception", "any document, query or run the pipeline could not resolve; a named person's decision", None, False,
              "item", "programme glossary v1, March 2026", "Exception queue", "Kasia Dziedzic", 1),
            D("EX-2", "exception", "a TMS delivery exception code: refused, short, over, damaged, no appointment", None, False,
              "shipment", "TMS code table EXC_CD (no document)", "TMS exception codes", "", 24),
            D("EX-3", "exception", "an Excused Delay under the contract (force majeure, customer-caused)", None, False, "shipment",
              "Pellham MSA Schedule 4, 2.4", "Contract register", "Priya Raman", 24, clause="Pellham MSA Sch. 4 s2.4",
              scope="Pellham Foods", purpose="contract"),
        ]),
        "credit-bearing field": Term("credit-bearing field", "Martin Hollings", [
            D("CB-1", "credit-bearing field", "a field from which any contract clause computes a service credit", None, False,
              "field", "programme glossary v1; break-even memo, March 2026", "Contract register", "Martin Hollings", 24),
        ]),
        "straight-through": Term("straight-through", "Kasia Dziedzic", [
            D("STP-B", "straight-through", "PODs with no field routed to a person, over PODs scanned (definition B)", None, False,
              "POD", "Claim-Status Ledger C14, decision of 6 May 2026", "POD image archive", "Kasia Dziedzic", 24,
              in_force=("2026-05-06", "9999-12-31")),
            D("STP-A", "straight-through", "PODs with no field routed, over PODs that reached the reader (Brightline's report)",
              None, False, "POD", "Brightline weekly status report", "POD image archive", "", 24, status="superseded",
              in_force=("2026-03-01", "2026-05-05")),
        ]),
    }
    return reg


def active(defn: Definition, as_of: str) -> bool:
    return defn.status == "in force" and defn.in_force[0] <= as_of <= defn.in_force[1]


def figure(records, customer, defn: Definition):
    """(on time, denominator) for one customer under one 'on time' definition."""
    rs = [d for d in records if d.customer == customer]
    if defn.excludes_customer_caused:
        rs = [d for d in rs if not d.customer_caused]
    return sum(on_time(d, defn.date_field) for d in rs), len(rs)


def credit(customer, pct):
    """(full points below the level, credit as % of the invoice, credit in dollars) for one month."""
    s = SERVICE_LEVEL[customer]
    points = int(s["level"] - pct) if pct < s["level"] else 0
    share = min(points * s["credit_per_point"], s["cap"])
    return points, share, round(s["invoice"] * share / 100)


def _a(word):
    return ("an " if word[0] in "aeiou" else "a ") + word


def conflicts(reg, records, as_of):
    """Pairs of definitions of the same term that are both in force (or announced) for an overlapping
    scope and disagree: on the fixture where they can be computed, or on the unit counted."""
    out = []
    for t in reg.values():
        ds = [d for d in t.definitions if d.status != "superseded"]
        for i, a in enumerate(ds):
            for b in ds[i + 1:]:
                if not (a.scope == "all" or b.scope == "all" or a.scope == b.scope):
                    continue
                if a.date_field and b.date_field and (a.date_field, a.excludes_customer_caused) != (b.date_field, b.excludes_customer_caused):
                    custs = [c for c in CUSTOMERS if a.scope in ("all", c) and b.scope in ("all", c)]
                    differ = 0
                    for c in custs:
                        rs = [d for d in records if d.customer == c]
                        differ += sum(on_time(d, a.date_field) != on_time(d, b.date_field) for d in rs)
                    if differ or a.excludes_customer_caused != b.excludes_customer_caused:
                        out.append((t.term, a.did, b.did, f"{differ} April deliveries change status" if differ
                                    else "denominators differ (customer-caused delays)"))
                elif a.unit != b.unit:
                    out.append((t.term, a.did, b.did, f"counts {_a(a.unit)} against {_a(b.unit)}"))
    return out


# ---------------------------------------------------------------- 3. the definitions checker

@dataclass
class Use:
    """One use of a term in an artefact: a figure, a query, an answer template or a slide line."""
    term: str
    definition: str = ""        # the definition id the artefact names; "" if it names none
    customer: str = "all"


@dataclass
class Artefact:
    aid: str
    name: str
    purpose: str                # "contract" (anything a credit or a customer report rests on) or "operations"
    uses: list
    as_of: str = "2026-05-22 09:00"


REQUIRE_OWNER = True


def check(a: Artefact, reg: dict[str, Term]) -> list[str]:
    """Rules S1 to S6. [] means the artefact may use its terms."""
    fails, day = [], a.as_of[:10]
    for u in a.uses:
        t = reg.get(u.term)
        # S1 registered
        if t is None:
            fails.append(f"S1 '{u.term}' is not in the register")
            continue
        # S2 owner (the term's steward)
        if REQUIRE_OWNER and t.steward not in WESTBROOK_PEOPLE:
            fails.append(f"S2 '{u.term}' has no named steward")
        # S3 which definition: one in force may be assumed,
        # more than one must be named
        live = [d for d in t.definitions
                if active(d, day) and d.scope in ("all", u.customer)]
        if not u.definition:
            if len(live) != 1:
                fails.append(
                    f"S3 '{u.term}' has {len(live)} definitions in "
                    f"force for {u.customer}; the artefact names none")
                continue
            u = Use(u.term, live[0].did, u.customer)
        d = next((x for x in t.definitions
                  if x.did == u.definition), None)
        if d is None:
            fails.append(
                f"S1 definition {u.definition} is not in the register")
            continue
        # S4 in force on the day (not superseded, not announced)
        if not active(d, day):
            fails.append(f"S4 {d.did} is {d.status} on {day}")
            continue
        # S2 owner (the definition's owner)
        if REQUIRE_OWNER and d.owner not in WESTBROOK_PEOPLE:
            fails.append(f"S2 {d.did} has no named owner")
        # S5 for contract purposes, the contract's own definition
        if a.purpose == "contract":
            want = [x for x in t.definitions
                    if x.purpose == "contract"
                    and x.scope == u.customer and active(x, day)]
            if want and d.did not in {x.did for x in want}:
                fails.append(
                    f"S5 {d.did} is not the contract's definition "
                    f"for {u.customer} "
                    f"({want[0].did}, {want[0].clause})")
        # S6 the system of record loaded within the allowed lag
        last = LAST_LOAD.get(d.system_of_record)
        if last:
            lag = (datetime.fromisoformat(a.as_of)
                   - datetime.fromisoformat(last)
                   ).total_seconds() / 3600
            if lag > d.max_lag_hours:
                fails.append(
                    f"S6 {d.system_of_record} last loaded {last} "
                    f"({lag:.0f} h; allowed {d.max_lag_hours} h)")
    return fails


def artefacts() -> list[Artefact]:
    A, U = Artefact, Use
    return [
        A("A1", "Pellham April scorecard (CUST_SCORECARD_M), 93.4% on time", "contract", [U("on time", "OT-SC", "Pellham Foods")]),
        A("A2", "Halvorsen April scorecard (CUST_SCORECARD_M), 94.6% on time", "contract", [U("on time", "OT-SC", "Halvorsen Home")]),
        A("A3", "Governed on-time view v2 for Pellham, operations dashboard", "operations", [U("on time", "OT-v2", "Pellham Foods")]),
        A("A4", "Chapter 4 reused query L01 (Halvorsen on time), run again", "operations", [U("on time", "OT-v1", "Halvorsen Home")]),
        A("A5", "Shipment agent template: 'Your shipment was delivered on {date}'", "contract", [U("delivered", "", "Pellham Foods")]),
        A("A6", "Weekly exceptions dashboard: 'exceptions this week'", "operations", [U("exception", "EX-2")]),
        A("A7", "Slide 14 line C14 (Chapter 5): straight-through PODs", "operations", [U("straight-through", "STP-B")]),
        A("A8", "Pellham April on time under MSA Sch. 4 s2.3", "contract", [U("on time", "OT-P", "Pellham Foods")]),
        A("A9", "Halvorsen April on time under Sch. B s1.5", "contract", [U("on time", "OT-H", "Halvorsen Home")]),
    ]
