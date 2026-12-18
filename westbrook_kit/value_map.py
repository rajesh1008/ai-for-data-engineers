"""Chapter 2: the value map. Every line has a mechanism, an evidence grade, a start date and an owner.

Evidence grades (the CFO's rule, Chapter 2):
  A  measured on our own records, by a named person, on a stated date
  B  derived from our records through a stated assumption that someone owns
  C  published evidence about other organisations, not yet tested on ours
  D  vendor claim: stated in a proposal, not tested anywhere we can inspect
Only A and B lines count towards the business case; C is shown as upside, D is shown and excluded.
"""
from __future__ import annotations

from dataclasses import dataclass

from . import money as m

LAST_12 = ("2025-04", "2026-03")


def keying_baseline(doc_types=m.DOC_TYPES, rate=m.LOADED_RATE_KEYING):
    rows = []
    for d in doc_types:
        hours = d.per_month * d.minutes / 60 * 12
        rows.append({"doc_type": d.name, "per_month": d.per_month, "minutes": d.minutes,
                     "hours_year": round(hours), "cost_year": round(hours * rate)})
    total_h = sum(r["hours_year"] for r in rows)
    return rows, total_h, round(total_h * rate)


def capacity_hours():
    return m.KEYERS * m.PRODUCTIVE_HOURS_PER_KEYER


def rekey_error_rates(audit=m.REKEY_AUDIT):
    out = {k: (wrong / fields) for k, (_, fields, wrong) in audit.items()}
    fields = sum(f for _, f, _ in audit.values()); wrong = sum(w for _, _, w in audit.values())
    return out, wrong / fields, fields, wrong


def keying_value(doc_types=m.DOC_TYPES, rate=m.LOADED_RATE_KEYING, run_cost_per_doc=0.03, audit_share=0.02):
    """Hours a validated-extraction pipeline would remove, and what the model calls cost.

    Straight-through documents need no person except an audit sample; routed documents need a
    person to confirm pre-filled fields (review_seconds) instead of keying from scratch.
    """
    saved_h = 0.0
    for d in doc_types:
        n = d.per_month * 12
        keyed_s = d.minutes * 60
        stp, routed = n * d.stp_planned, n * (1 - d.stp_planned)
        after_s = stp * audit_share * d.review_seconds + routed * d.review_seconds
        saved_h += (n * keyed_s - after_s) / 3600
    docs = sum(d.per_month for d in doc_types) * 12
    run = docs * run_cost_per_doc
    return round(saved_h), round(saved_h * rate), round(run), round(saved_h * rate - run)


def _in(month, window=LAST_12):
    return window[0] <= month <= window[1]


def credits_by_cause(credits=m.CREDITS, apportioned=True, window=LAST_12):
    """Credits in the window by mechanism.

    Unapportioned treats any data-coded credit as wholly data."""
    tot = {"keying": 0.0, "stale": 0.0, "none": 0.0}
    for c in credits:
        if not _in(c.month, window):
            continue
        if c.mechanism == "none":
            tot["none"] += c.amount
            continue
        share = c.data_share if apportioned else 1.0
        tot[c.mechanism] += c.amount * share
        tot["none"] += c.amount * (1 - share)
    total = sum(c.amount for c in credits if _in(c.month, window))
    return {k: round(v) for k, v in tot.items()}, round(total)


def credits_value(prevention=m.PREVENTION, **kw):
    by, _ = credits_by_cause(**kw)
    return {k: round(by[k] * prevention[k]) for k in ("keying", "stale")}


def decisions_value(incidents=m.INCIDENTS, window=("2025-04-06", "2026-04-06")):
    counted, unquantified = [], []
    for i in incidents:
        if not (window[0] <= i.date <= window[1]):
            continue
        (counted if (i.cost and i.estimated_by and i.evidence) else unquantified).append(i)
    return round(sum(i.cost for i in counted)), counted, unquantified


def migration_value():
    change = m.CHANGE_REQUESTS_PER_YEAR * (m.HOURS_PER_CHANGE_NOW - m.HOURS_PER_CHANGE_AFTER) * m.CONTRACTOR_RATE
    return round(change), m.LEGACY_ETL_LICENCE


def agent_readiness(tables=m.AGENT_TABLES):
    rows, blockers = [], []
    for t, contract, fresh, ent, valid in tables:
        checks = (("contract", contract), ("content freshness", fresh),
                  ("entitlement filter", ent), ("validated source", valid))
        missing = [name for name, ok in checks if not ok]
        rows.append((t, missing))
        blockers += [(t, x) for x in missing]
    ready = [t for t, miss in rows if not miss]
    return ready, rows, blockers


def agent_value(deflection, queries=m.SHIPMENT_QUERIES_PER_YEAR, cost=m.COST_PER_CONTACT):
    return round(queries * cost * deflection)


def break_even(c_review: float, c_wrong: float) -> float:
    """Lowest probability of being right at which acting automatically beats sending to a person.

    Expected cost of acting = (1 - p) * c_wrong; cost of review = c_review (a person catches the error).
    Act automatically only when (1 - p) * c_wrong < c_review, that is p > 1 - c_review / c_wrong.
    """
    return 1 - c_review / c_wrong


# Cost of one wrong field reaching a customer-facing figure or invoice, from the credit and dispute
# replay (grade B), and seconds a person needs to confirm that field on screen.
FIELD_COSTS = [
    ("bol_gross_weight", 12.0, 5),
    ("email_instruction_ref", 35.0, 6),
    ("pod_delivery_date", 58.0, 6),
    ("invoice_line_amount", 140.0, 8),
    ("customs_hs_code", 420.0, 12),
]


def thresholds(rate=m.LOADED_RATE_KEYING, fields=FIELD_COSTS):
    out = []
    for f, wrong, secs in fields:
        review = secs / 3600 * rate
        out.append((f, round(review, 3), wrong, break_even(review, wrong)))
    return out


@dataclass
class Line:
    arc: str
    line: str
    mechanism: str
    amount: float
    grade: str
    starts: str
    owner: str


def value_map(run_cost_per_doc=0.03):
    k_h, k_gross, k_run, k_net = keying_value(run_cost_per_doc=run_cost_per_doc)
    cv = credits_value()
    dv, _, _ = decisions_value()
    change, licence = migration_value()
    ready, _, _ = agent_readiness()
    lines = [
        Line("Documents", "Keying hours removed, net of review and model calls",
             f"{k_h:,} hours a year at ${m.LOADED_RATE_KEYING}; run cost ${k_run:,}", k_net, "B", "2026-Q4", "Kasia Dziedzic"),
        Line("Documents", "Keying-error credits prevented", "validated fields catch keyed errors before invoicing",
             cv["keying"], "B", "2026-Q4", "Kasia Dziedzic"),
        Line("Questions", "Stale-figure credits prevented", "content freshness blocks the figure during a breach",
             cv["stale"], "B", "2026-Q3", "Erik Lundgren"),
        Line("Questions", "Decisions on wrong figures avoided", "incidents with a named estimator and evidence",
             dv, "B", "2026-Q3", "Erik Lundgren"),
        Line("Migration", "Change cost on the nightly jobs", "contractor hours per change, 26 now, 9 after",
             change, "B", "2027-Q2", "Ray Marchant"),
        Line("Migration", "Legacy ETL licence retired", "renewal schedule; only when the last job moves",
             licence, "A", "2028-Q1", "Aidan Dunleavy"),
        Line("Agent", "Shipment queries deflected", f"cannot start: {len(ready)} of {len(m.AGENT_TABLES)} tables ready",
             0, "D", "after gates", "Linda Kessler"),
    ]
    return lines


def totals_by_grade(lines):
    out = {}
    for ln in lines:
        out[ln.grade] = out.get(ln.grade, 0) + ln.amount
    return out
