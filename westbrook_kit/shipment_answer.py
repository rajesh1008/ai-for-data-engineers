"""Two ways to answer the customer's shipment question.

`lake_answer` is the plan on the table: read the lakehouse copy and report.
`governed_answer` is the discipline the book teaches: check freshness first,
read the system of record, attach provenance and route anything unresolved to
a named person. No language model is needed for either; the point of Chapter 1
is that the hard part of the answer is not the sentence, it is the data.
"""
from __future__ import annotations

import datetime as dt
from dataclasses import dataclass

from .freshness import content_check, partition_date_check


@dataclass
class Answer:
    route: str          # served | blocked | exception
    on_time_rate: float | None
    delivered: int
    open_late: int
    provenance: str
    note: str


def on_time_figures(rows: list[dict], customer: str, as_of: dt.date) -> tuple[float | None, int, int]:
    """On-time rate over shipments promised in the 14 days before `as_of`.

    A delivered shipment is on time if it arrived on or before its promised date.
    An undelivered shipment past its promised date counts as late.
    """
    window = [r for r in rows if r["customer"] == customer and as_of - dt.timedelta(days=14) <= r["promised_date"] < as_of]
    delivered = [r for r in window if r["delivered_date"] is not None]
    on_time = sum(1 for r in delivered if r["delivered_date"] <= r["promised_date"])
    open_late = sum(1 for r in window if r["delivered_date"] is None)
    denom = len(delivered) + open_late
    return (on_time / denom if denom else None), len(delivered), open_late


def lake_answer(lake_rows, customer, as_of) -> Answer:
    rate, delivered, open_late = on_time_figures(lake_rows, customer, as_of)
    return Answer("served", rate, delivered, open_late, "lakehouse.shipment_status (no freshness check)", "served as computed")


def governed_answer(lake_rows, tms_rows, log, customer, as_of, owner="Erik Lundgren") -> Answer:
    p = partition_date_check(log, as_of)
    c = content_check(log, as_of)
    if not (p.passed and c.passed):
        rate, delivered, open_late = on_time_figures(tms_rows, customer, as_of)
        return Answer("blocked", None, delivered, open_late,
                      f"lake copy blocked ({c.detail}); TMS read for the exception note",
                      f"figure withheld from the customer; exception raised to {owner} with the TMS figure "
                      f"{rate:.1%} attached for human review")
    rate, delivered, open_late = on_time_figures(lake_rows, customer, as_of)
    return Answer("served", rate, delivered, open_late, "lakehouse.shipment_status, freshness passed", "served")
