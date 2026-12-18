"""The data readiness register (Chapter 7).

For every question type in the bank and every customer, the register says whether the shipment
agent may answer it today and, if not, exactly what blocks it, who owns the block and the date the
owner has committed to. It is built on the Chapter 6 source register and checker (`register.py`)
and on the Chapter 2 table conditions (`money.AGENT_TABLES`), and it adds lineage, cost, the tables
the question bank found that the agent's design had missed, and the decisions made since 22 May.

Readiness is pass or fail, property by property. Nothing is averaged: a question with seven of eight
properties is not 88% ready; it is not ready. The only scores are counts and contact-weighted shares.
Everything is synthetic and deterministic; no model is called.

Sections: 1 the register as of a date (dated changes since v1.0); 2 tables and their conditions;
3 assessing one bank entry; 4 the register for every question and customer; 5 scores, blocks and
the projection over time; 6 Harrow & Pike's sixty questions.
"""
from __future__ import annotations

import copy
from contextlib import contextmanager
from dataclasses import dataclass

from . import money
from . import question_bank as Q
from . import register as R

AS_OF = "2026-06-03 09:00"
PEOPLE = R.WESTBROOK_PEOPLE | {"Rosa Delgado"}

# ---------------------------------------------------------------- 1. the register as of a date

# Every change since register v1.0 closed at 17:00 on Friday 22 May: (when, who, what).
CHANGES = [
    ("2026-05-22 15:00", "Linda Kessler", "steward of 'exception': Joe Kowalczyk"),
    ("2026-05-29 11:00", "Joe Kowalczyk", "EX-2 owner: Joe Kowalczyk; 'exception' not for customer answers"),
    ("2026-06-01 10:30", "Ray Marchant", "new term 'stock on hand', definition OH-1 (WMS count, allowed lag 2 h)"),
]
# Terms the bank needs that the register does not hold yet: owner of the registration and due date.
UNREGISTERED = {"estimated arrival": ("Kasia Dziedzic", "2026-06-12")}

# Last successful load of each system of record at 09:00 Central on Wednesday 3 June 2026. The
# Halvorsen EDI feed was restored at 02:40 on 26 May, after the certificate exchange of 25 May.
LAST_LOAD_0603 = dict(R.LAST_LOAD)
LAST_LOAD_0603.update({
    "TMS delivery events": "2026-06-03 06:40", "POD image archive and reader": "2026-06-03 07:15",
    "Halvorsen receiving advice (EDI)": "2026-06-03 07:05", "TMS exception codes": "2026-06-03 06:40",
    "TMS loads": "2026-06-03 06:40", "Westbrook order management": "2026-06-03 06:55",
    "Pellham purchase orders (EDI)": "2026-06-03 05:30", "Contract register": "2026-06-02 17:30",
    "Exception queue": "2026-06-03 08:50", "POD image archive": "2026-06-03 07:15",
    "WMS inventory count": "2026-06-03 08:00"})
NOT_FOR_CUSTOMERS: dict[str, tuple[str, str]] = {}


def register_as_of(as_of: str = AS_OF):
    """The Chapter 6 register with every dated change up to `as_of` applied."""
    reg = R.build_register()
    nfc = {}
    for when, who, _ in CHANGES:
        if when > as_of:
            continue
        if when.startswith("2026-05-22"):
            reg["exception"].steward = "Joe Kowalczyk"
        elif when.startswith("2026-05-29"):
            next(d for d in reg["exception"].definitions if d.did == "EX-2").owner = "Joe Kowalczyk"
            nfc["exception"] = ("Joe Kowalczyk", when[:10])
        elif when.startswith("2026-06-01"):
            reg["stock on hand"] = R.Term("stock on hand", "Ray Marchant", [R.Definition(
                "OH-1", "stock on hand", "units on hand in the WMS at the last cycle count, by SKU and warehouse",
                None, False, "unit", "WMS inventory specification v7, section 2", "WMS inventory count",
                "Ray Marchant", 2)])
    NOT_FOR_CUSTOMERS.clear()
    NOT_FOR_CUSTOMERS.update(nfc)
    return reg


@contextmanager
def loads(last_load: dict):
    """Run the Chapter 6 checker against a different set of last loads, then put the old set back."""
    old = R.LAST_LOAD
    R.LAST_LOAD = last_load
    try:
        yield
    finally:
        R.LAST_LOAD = old


# ---------------------------------------------------------------- 2. tables and their conditions

@dataclass
class Table:
    name: str
    owner: str
    contract: bool             # a data contract with the producing team
    fresh_check: bool          # a content-freshness check (not a partition-date check)
    entitlement: bool          # a filter so one customer's rows cannot reach another's answer
    validated: bool            # values checked against a system of record, not keyed or extracted and trusted
    lineage: bool              # the answer can name the source records it came from
    fix_owner: str = ""        # who has committed to close the table's gaps
    fix_date: str | None = None
    in_design: bool = True     # one of the eleven tables in the agent's design (Chapter 2)


_LINEAGE_GAPS = {"proof_of_delivery_fields", "rate_confirmations", "carrier_eta", "invoice_lines", "lane_scorecards"}
_FIX = {  # table: (owner of the fix, committed date or None)
    "shipment_events": ("Erik Lundgren", "2026-06-26"), "proof_of_delivery_fields": ("Kasia Dziedzic", "2026-09-30"),
    "rate_confirmations": ("Martin Hollings", None), "carrier_eta": ("Erik Lundgren", None),
    "exceptions_open": ("Joe Kowalczyk", "2026-06-26"), "invoice_lines": ("Martin Hollings", None),
    "customer_contacts": ("Carmen Figueroa", "2026-07-31"), "lane_scorecards": ("Kasia Dziedzic", None),
}
_OWNER = {"shipment_status": "Ray Marchant", "shipment_events": "Erik Lundgren", "proof_of_delivery_fields": "Kasia Dziedzic",
          "customer_accounts": "Kasia Dziedzic", "rate_confirmations": "Martin Hollings", "carrier_eta": "Erik Lundgren",
          "exceptions_open": "Joe Kowalczyk", "warehouse_inventory": "Ray Marchant", "invoice_lines": "Martin Hollings",
          "customer_contacts": "Kasia Dziedzic", "lane_scorecards": "Kasia Dziedzic"}


def tables() -> dict[str, Table]:
    out = {}
    for name, contract, fresh, ent, valid in money.AGENT_TABLES:
        fo, fd = _FIX.get(name, ("", None))
        out[name] = Table(name, _OWNER[name], contract, fresh, ent, valid, name not in _LINEAGE_GAPS, fo, fd)
    # Tables the question bank found that the agent's design did not list.
    out["po_load_links"] = Table("po_load_links", "Ray Marchant", False, False, True, True, False,
                                 "Ray Marchant", "2026-06-19", in_design=False)
    out["halvorsen_receiving_advice"] = Table("halvorsen_receiving_advice", "Erik Lundgren", False, True, True, True,
                                              True, "Erik Lundgren", "2026-06-19", in_design=False)
    out["pod_image_archive"] = Table("pod_image_archive", "Kasia Dziedzic", True, True, True, True, True,
                                     in_design=False)
    return out


ROW_BUDGET = 50_000_000        # rows one answer may scan before the agent must decline it


# ---------------------------------------------------------------- 3. assessing one bank entry

@dataclass
class Block:
    prop: str                  # meaning, freshness, contract, content freshness check, entitlement filter,
    item: str                  # validated source, lineage, cost; and the term or table it concerns
    why: str
    owner: str
    date: str | None           # the owner's committed date; None means no date yet


PROPS = ("meaning", "freshness", "contract", "content freshness check", "entitlement filter", "validated source",
         "lineage", "cost")


def assess(e: Q.BankEntry, reg, tabs: dict[str, Table], as_of: str = AS_OF, last_load: dict | None = None):
    """Every block on one question for one customer. [] means ready."""
    blocks: list[Block] = []
    for term, did in e.uses:
        if term not in reg:
            who, when = UNREGISTERED.get(term, ("", None))
            blocks.append(Block("meaning", term, f"'{term}' is not in the register", who, when))
            continue
        if term in NOT_FOR_CUSTOMERS and e.purpose == "contract":
            who, when = NOT_FOR_CUSTOMERS[term]
            blocks.append(Block("meaning", term, f"steward's decision: '{term}' not for customer answers ({who}, {when})",
                                who, None))
            continue
        art = R.Artefact(e.qid, e.expected, e.purpose, [R.Use(term, did, e.customer)], as_of=as_of)
        with loads(last_load or LAST_LOAD_0603):
            fails = R.check(art, reg)
        for f in fails:
            d = next((x for x in reg[term].definitions if x.did == did), None)
            if f.startswith("S6"):
                blocks.append(Block("freshness", term, f, d.owner if d else "", None))
            else:
                blocks.append(Block("meaning", term, f, reg[term].steward, None))
    for name in e.tables:
        t = tabs[name]
        for prop, ok in (("contract", t.contract), ("content freshness check", t.fresh_check),
                         ("entitlement filter", t.entitlement), ("validated source", t.validated),
                         ("lineage", t.lineage)):
            if not ok:
                blocks.append(Block(prop, name, f"{name}: no {prop}", t.fix_owner, t.fix_date))
    if e.rows > ROW_BUDGET:
        blocks.append(Block("cost", e.qid, f"scans about {e.rows:,} rows; budget {ROW_BUDGET:,}", e.owner, None))
    return blocks


def ready_date(blocks) -> str | None:
    """The date the question can be ready: the latest committed date, or None if any block has none."""
    if not blocks:
        return AS_OF[:10]
    if any(b.date is None for b in blocks):
        return None
    return max(b.date for b in blocks)


# ---------------------------------------------------------------- 4. the register

@dataclass
class Row:
    qid: str
    customer: str
    contacts: int
    status: str                # READY, NOT READY or NOT OFFERED
    blocks: list
    ready_by: str | None
    reason: str = ""           # for NOT OFFERED: the decision and who made it


def build(as_of: str = AS_OF, last_load: dict | None = None) -> list[Row]:
    reg, tabs = register_as_of(as_of), tables()
    entries = {(e.qid, e.customer): e for e in Q.bank()}
    rows = []
    for q in Q.QUESTION_TYPES:
        for c in Q.CUSTOMERS:
            n = q.counts[c]
            if q.qid in Q.NOT_OFFERED:
                kind, why, who, when = Q.NOT_OFFERED[q.qid]
                rows.append(Row(q.qid, c, n, "NOT OFFERED", [], None, f"{kind}: {why} ({who}, {when})"))
                continue
            bl = assess(entries[(q.qid, c)], reg, tabs, as_of, last_load)
            rows.append(Row(q.qid, c, n, "READY" if not bl else "NOT READY", bl, ready_date(bl)))
    return rows


# ---------------------------------------------------------------- 5. scores, blocks and projection

def scores(rows: list[Row]) -> dict:
    offered = [r for r in rows if r.status != "NOT OFFERED"]
    ready = [r for r in offered if r.status == "READY"]
    allc = sum(r.contacts for r in rows)
    return dict(cells=len(rows), offered=len(offered), ready=len(ready), contacts=allc,
                offered_contacts=sum(r.contacts for r in offered), ready_contacts=sum(r.contacts for r in ready),
                not_offered_contacts=allc - sum(r.contacts for r in offered))


def holders(rows: list[Row]) -> list[tuple[str, str, str | None, int, int]]:
    """For each thing that blocks a question (a table or a term): (item, owner, date, contacts it blocks,
    contacts that would become ready if it alone were fixed), most contacts first."""
    items = {}
    for r in rows:
        for b in r.blocks:
            items.setdefault(b.item, [b.owner, b.date, set()])[2].add((r.qid, r.customer))
    out = []
    for item, (owner, date, cells) in items.items():
        rs = [r for r in rows if (r.qid, r.customer) in cells]
        alone = sum(r.contacts for r in rs if {b.item for b in r.blocks} == {item})
        out.append((item, owner, date, sum(r.contacts for r in rs), alone))
    return sorted(out, key=lambda x: (-x[3], x[0]))


def projection(rows: list[Row]) -> list[tuple[str, int, list[str]]]:
    """Contacts answerable on each committed date, if every owner keeps their date."""
    dates = sorted({r.ready_by for r in rows if r.ready_by})
    out = []
    for d in dates:
        newly = [f"{r.qid} {r.customer.split()[0]}" for r in rows if r.ready_by == d]
        out.append((d, sum(r.contacts for r in rows if r.ready_by and r.ready_by <= d), newly))
    return out


# ---------------------------------------------------------------- 6. Harrow & Pike's sixty questions

# Harrow & Pike (synthetic): forty source systems behind Pantry. Columns: owner, contract,
# freshness check, tests. A test is vacuous if it cannot fail on any data the source can produce.
VACUOUS = {"row_count >= 0", "not_null(id) on a defaulted column", "accepted_values(all)"}
REQUIRE_TESTS_THAT_CAN_FAIL = True

_OWNERLESS = ["marketing_attribution", "promo_codes_legacy", "driver_app_events", "route_optimiser_exports",
              "supplier_portal_uploads", "customer_support_tickets", "loyalty_points", "refunds_manual_sheet",
              "store_credit_ledger", "delivery_photos_index", "survey_responses"]
_OWNED = {  # source: (owner, contract, freshness check, tests)
    "oms_orders": ("Chris Walsh", True, True, ["unique(order_id)", "order_total >= 0"]),
    "product_catalogue": ("Ben Holloway", True, True, ["unique(sku)", "relationships(supplier_id)"]),
    "fc_calendar": ("Megan Ortiz", True, True, ["unique(fc_id, day)"]),
    "driver_roster": ("Megan Ortiz", True, True, ["row_count >= 0", "accepted_values(all)"]),
    "payments_gateway": ("Rachel Dunne", False, True, ["unique(payment_id)"]),
    "finance_gl_extract": ("Rachel Dunne", True, False, ["balanced(debits, credits)"]),
    "refunds_system": ("Rachel Dunne", False, False, ["unique(refund_id)"]),
    "subscriptions": ("Ben Holloway", False, True, []),
    "customer_profiles": ("Nora Keating", True, False, ["unique(customer_id)"]),
    "address_book": ("Nora Keating", False, False, []),
    "wms_eagan": ("Chris Walsh", False, True, ["unique(pick_id)"]),
    "wms_maple_grove": ("Chris Walsh", False, True, ["unique(pick_id)"]),
    "wms_des_moines": ("Chris Walsh", False, False, []),
    "wms_madison": ("Chris Walsh", False, False, []),
    "wms_sioux_falls": ("Chris Walsh", False, False, []),
    "supplier_master": ("Ben Holloway", True, False, ["unique(supplier_id)"]),
    "purchase_orders": ("Ben Holloway", False, True, ["unique(po_id)"]),
    "receiving_logs": ("Chris Walsh", False, False, []),
    "inventory_snapshots": ("Chris Walsh", True, False, ["qty >= 0"]),
    "driver_timesheets": ("Megan Ortiz", False, False, []),
    "vehicle_telematics": ("Megan Ortiz", False, True, []),
    "route_plans": ("Megan Ortiz", False, True, ["unique(route_id, day)"]),
    "delivery_events": ("Megan Ortiz", True, False, ["unique(event_id)"]),
    "substitutions": ("Chris Walsh", False, False, []),
    "ratings_reviews": ("Ben Holloway", False, False, []),
    "email_campaigns": ("Ben Holloway", False, True, []),
    "web_analytics": ("Ben Holloway", False, True, ["row_count >= 0"]),
    "pricing_engine": ("Ben Holloway", True, False, ["price > 0"]),
    "tax_rates": ("Rachel Dunne", True, False, ["rate between 0 and 0.15"]),
}


def harrow_sources() -> dict[str, tuple]:
    src = {k: v for k, v in _OWNED.items()}
    src.update({k: ("", False, False, []) for k in _OWNERLESS})
    return src


def source_blocks(name: str, src: dict) -> list[str]:
    owner, contract, fresh, tests = src[name]
    out = []
    if not owner:
        out.append("no owner")
    if not contract:
        out.append("no contract")
    if not fresh:
        out.append("no freshness check")
    real = [t for t in tests if t not in VACUOUS] if REQUIRE_TESTS_THAT_CAN_FAIL else tests
    if not real:
        out.append("no test that can fail" if tests else "no tests")
    return out


_REV = ["Revenue yesterday by fulfilment centre", "Net revenue last week after refunds", "Revenue per order in Madison this month",
        "Revenue from new customers in May", "Revenue by product category last quarter", "Revenue lost to substitutions",
        "Gross versus net revenue for Eagan", "Revenue per driver hour", "Revenue from promotions in April",
        "Revenue by state last month", "Daily revenue trend for Sioux Falls", "Revenue from subscriptions",
        "Revenue on public holidays", "Average basket revenue by weekday", "Revenue from Northwind Dairy products",
        "Revenue after store credit", "Revenue at risk from late deliveries", "Revenue by delivery slot",
        "Revenue from repeat customers", "Revenue variance against Finance's extract", "Revenue per fulfilment centre square foot",
        "Revenue by marketing channel", "Year-to-date revenue against plan"]
HARROW_QUESTIONS = (
    [(f"H{i + 1:02d}", "revenue", t, ["oms_orders"]) for i, t in enumerate(_REV)] + [
        ("H24", "orders", "Orders shipped from Eagan yesterday", ["oms_orders", "fc_calendar"]),
        ("H25", "orders", "Orders per fulfilment centre last week", ["oms_orders", "fc_calendar"]),
        ("H26", "orders", "Average items per order this month", ["oms_orders", "product_catalogue"]),
        ("H27", "orders", "Orders containing bakery items yesterday", ["oms_orders", "product_catalogue"]),
        ("H28", "orders", "Fulfilment centres open on Memorial Day", ["fc_calendar"]),
        ("H29", "orders", "Pick accuracy at Maple Grove", ["wms_maple_grove"]),
        ("H30", "orders", "Orders with a substitution yesterday", ["oms_orders", "substitutions"]),
        ("H31", "orders", "Late deliveries by fulfilment centre", ["delivery_events", "fc_calendar"]),
        ("H32", "orders", "Items out of stock at Des Moines", ["inventory_snapshots", "wms_des_moines"]),
        ("H33", "orders", "Orders cancelled before picking", ["oms_orders", "wms_eagan"]),
        ("H34", "orders", "Deliveries with a photo but no signature", ["delivery_events", "delivery_photos_index"]),
        ("H35", "orders", "Picking time per order at Madison", ["wms_madison"]),
        ("H36", "orders", "Orders received per hour on Saturdays", ["oms_orders", "web_analytics"]),
        ("H37", "orders", "Refunded orders by reason", ["refunds_system", "oms_orders"]),
        ("H38", "customers", "Active customers in Minnesota", ["customer_profiles", "address_book"]),
        ("H39", "customers", "Customers who used a promo code twice", ["promo_codes_legacy", "customer_profiles"]),
        ("H40", "customers", "Subscription cancellations last month", ["subscriptions"]),
        ("H41", "customers", "Loyalty points issued in May", ["loyalty_points"]),
        ("H42", "customers", "Support tickets about missing items", ["customer_support_tickets"]),
        ("H43", "customers", "Survey score by fulfilment centre", ["survey_responses", "fc_calendar"]),
        ("H44", "customers", "Customers with store credit", ["store_credit_ledger"]),
        ("H45", "customers", "Emily Carter's last five orders", ["oms_orders", "customer_profiles"]),
        ("H46", "customers", "Email campaign open rate by segment", ["email_campaigns", "customer_profiles"]),
        ("H47", "suppliers", "Products supplied by Northwind Dairy Cooperative", ["product_catalogue"]),
        ("H48", "suppliers", "Late supplier deliveries to Eagan", ["receiving_logs", "supplier_master"]),
        ("H49", "suppliers", "Open purchase orders for Prairie Harvest Produce", ["purchase_orders", "supplier_master"]),
        ("H50", "suppliers", "Lakeside Bakery fill rate last month", ["purchase_orders", "receiving_logs"]),
        ("H51", "suppliers", "Supplier documents uploaded this week", ["supplier_portal_uploads"]),
        ("H52", "suppliers", "Price changes from suppliers in May", ["pricing_engine", "supplier_master"]),
        ("H53", "suppliers", "Shrink by supplier at Madison", ["inventory_snapshots", "supplier_master"]),
        ("H54", "suppliers", "Suppliers with expired certificates", ["supplier_master"]),
        ("H55", "drivers", "Drivers rostered at Eagan tomorrow", ["driver_roster", "fc_calendar"]),
        ("H56", "drivers", "Drivers per fulfilment centre this week", ["driver_roster", "fc_calendar"]),
        ("H57", "drivers", "Overtime hours by driver last week", ["driver_timesheets", "driver_roster"]),
        ("H58", "drivers", "Average stops per route", ["route_plans"]),
        ("H59", "drivers", "Harsh braking events by vehicle", ["vehicle_telematics"]),
        ("H60", "drivers", "Routes re-planned after dispatch", ["route_optimiser_exports", "route_plans"]),
    ])


def revenue_reconciles() -> tuple[bool, str]:
    """Rachel Dunne's rule (Chapter 2): a revenue table may serve Pantry only if it is within $25,000 of
    Finance's extract on every day of the window."""
    from . import harrow
    best = max(harrow.REVENUE_GAPS, key=lambda t: sum(g <= harrow.TOLERANCE for g in harrow.REVENUE_GAPS[t]))
    days = sum(g <= harrow.TOLERANCE for g in harrow.REVENUE_GAPS[best])
    n = len(harrow.REVENUE_GAPS[best])
    return days == n, f"no revenue table reconciles within $25,000 every day (best {best}, {days}/{n})"


def harrow_register():
    """[(qid, family, text, blocks)] for the sixty questions."""
    src = harrow_sources()
    ok, why = revenue_reconciles()
    out = []
    for qid, fam, text, sources in HARROW_QUESTIONS:
        bl = [f"{s}: {', '.join(source_blocks(s, src))}" for s in sources if source_blocks(s, src)]
        if fam == "revenue" and not ok:
            bl.insert(0, why)
        out.append((qid, fam, text, bl))
    return out
