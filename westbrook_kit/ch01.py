"""Chapter 1 lab: the shipment question, the stale lake and the scrubber.

Run:  python -m westbrook_kit.ch01
"""
from __future__ import annotations

from . import fixtures as fx
from .capability_map import TASKS, classification_baseline, method_counts
from .freshness import content_check, partition_date_check
from .scrub import context_scrub, naive_scrub, score
from .shipment_answer import governed_answer, lake_answer, on_time_figures


def main() -> None:
    ships = fx.make_shipments()
    tms = [{"shipment_id": s.shipment_id, "customer": s.customer, "promised_date": s.promised_date,
            "status": s.status, "delivered_date": s.delivered_date} for s in ships]
    lake = fx.lake_copy(ships)
    log = fx.load_log()
    docs = fx.make_documents(ships)
    customer = "Halvorsen Home"

    print("== 1. Freshness: the job ran, but is the data current?")
    for r in (partition_date_check(log, fx.AS_OF), content_check(log, fx.AS_OF)):
        print(f"{r.check:<15} passed={r.passed!s:<5} {r.detail}")

    print("\n== 2. The customer's on-time question,", customer, "as of", fx.AS_OF)
    tms_rate, d, o = on_time_figures(tms, customer, fx.AS_OF)
    print(f"system of record (TMS): on-time {tms_rate:.1%}  delivered={d} open_past_promise={o}")
    a = lake_answer(lake, customer, fx.AS_OF)
    print(f"lake answer:            on-time {a.on_time_rate:.1%}  delivered={a.delivered} open_past_promise={a.open_late}  route={a.route}")
    g = governed_answer(lake, tms, log, customer, fx.AS_OF)
    print(f"governed answer:        route={g.route}  note: {g.note}")

    print("\n== 3. Scrubbing before indexing,", len(docs), "documents")
    for name, fn in (("naive phone regex", naive_scrub), ("context-aware", context_scrub)):
        s = score(name, fn, docs)
        print(f"{name:<18} precision={s.precision:.3f} recall={s.recall:.3f} references_destroyed={s.references_destroyed}")

    hold = fx.make_holdout_documents(ships)
    print("held-out portal format,", len(hold), "documents")
    for name, fn in (("naive phone regex", naive_scrub), ("context-aware", context_scrub)):
        s = score(name, fn, hold)
        print(f"{name:<18} precision={s.precision:.3f} recall={s.recall:.3f} references_destroyed={s.references_destroyed}")

    print("\n== 4. Task-to-method baseline")
    b = classification_baseline(docs)
    print(f"{b.task}: rules resolve {b.resolved}/{b.records} ({b.coverage:.1%}), accuracy on resolved {b.accuracy_on_resolved:.1%}")
    print("method classes across", len(TASKS), "tasks:", dict(sorted(method_counts().items())))


if __name__ == "__main__":
    main()
