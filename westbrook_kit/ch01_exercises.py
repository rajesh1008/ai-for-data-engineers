"""Worked exercises for Chapter 1. Run: python -m westbrook_kit.ch01_exercises

Every number printed here is quoted in the chapter's Worked Exercises section.
"""
from __future__ import annotations

import datetime as dt
import random
import re
import statistics

from . import capability_map as cm
from . import scrub
from .fixtures import AS_OF, Document, load_log, lake_copy, make_documents, make_holdout_documents, make_shipments
from .freshness import content_check, partition_date_check
from .shipment_answer import on_time_figures

CUSTOMER = "Halvorsen Home"


def volume_check(log: list[dict], as_of: dt.date, window: int = 7, ratio: float = 0.5, skip: int = 0):
    """Compare the latest partition's rows with the median of a reference window.

    skip=0 uses the nights immediately before the latest one; skip=7 uses a window that
    ends a week earlier, so a recent drop cannot drag its own baseline down.
    """
    ok = sorted((r for r in log if r["run_status"] == "SUCCESS"), key=lambda r: r["partition_date"])
    end = len(ok) - 1 - skip
    latest, history = ok[-1], [r["rows_written"] for r in ok[end - window:end]]
    base = statistics.median(history)
    return latest["rows_written"] >= ratio * base, latest["rows_written"], base


def exercise_1(shipments):
    print("Exercise 1: stall length sweep (Halvorsen Home on-time %, lake vs TMS)")
    tms = lake_copy(shipments, stalled_since=AS_OF)  # nothing stalled: the source of record
    tms_pct = 100 * on_time_figures(tms, CUSTOMER, AS_OF)[0]
    print(f"  TMS on-time {tms_pct:.1f}%")
    for k in (0, 1, 2, 3, 5, 7, 9, 12):
        since = AS_OF - dt.timedelta(days=k)
        log = load_log(stalled_since=since)
        p, c = partition_date_check(log, AS_OF), content_check(log, AS_OF)
        lake_pct = 100 * on_time_figures(lake_copy(shipments, stalled_since=since), CUSTOMER, AS_OF)[0]
        print(f"  stalled {k:2d}d  partition={'PASS' if p.passed else 'FAIL'}  content={'PASS' if c.passed else 'FAIL'}"
              f"  lake {lake_pct:5.1f}%  gap {tms_pct - lake_pct:5.1f} pts")


def exercise_2():
    print("Exercise 2: a half-load, not a stall (nights since an upstream filter dropped half the feed)")
    for nights in (1, 2, 3, 4, 5, 6):
        log = load_log(stalled_since=AS_OF)  # healthy history
        r = random.Random(5)
        for row in log[-nights:]:
            row["rows_written"] = r.randint(850, 950)
        c = content_check(log, AS_OF)
        ok, latest, base = volume_check(log, AS_OF)
        ok2, _, base2 = volume_check(log, AS_OF, skip=7)
        print(f"  night {nights}: content={'PASS' if c.passed else 'FAIL'}"
              f"  trailing={'PASS' if ok else 'FAIL'} (median {base:.0f})"
              f"  lagged={'PASS' if ok2 else 'FAIL'} (median {base2:.0f})  latest={latest}")


def exercise_3(shipments):
    print("Exercise 3: fixing the scrubber on the held-out set, then a second held-out set")
    hold = make_holdout_documents(shipments)
    patched = re.compile(r"(Customer reference:|PO|Your ref)\s*$", re.I)
    original = scrub.REF_CONTEXT
    scrub.REF_CONTEXT = patched
    try:
        s1 = scrub.score("patched", scrub.context_scrub, hold)
        r = random.Random(211)
        fresh = []
        for i in range(60):
            s = r.choice(shipments)
            phone = f"({r.randint(200, 989)}) 555-{r.randint(100, 199):04d}"
            ref = f"{r.randint(200, 989)}-555-{r.randint(1000, 9999)}"
            text = f"CARRIER EDI 214 NOTE\nShipment: {s.shipment_id}\nConsignee order no. {ref}\nCall {phone}\n"
            fresh.append(Document(f"F{600000 + i}", "edi_note", s.shipment_id, text,
                                  labels={"pii_spans": [phone], "reference_spans": [ref]}))
        s2 = scrub.score("patched", scrub.context_scrub, fresh)
    finally:
        scrub.REF_CONTEXT = original
    for label, s in (("held-out set A (portal, now seen)", s1), ("held-out set B (EDI, unseen)", s2)):
        print(f"  {label:36s} precision={s.precision:.3f} recall={s.recall:.3f} references_destroyed={s.references_destroyed}")


def exercise_4(shipments):
    print("Exercise 4: improve the baseline before asking a model to beat it")
    docs = make_documents(shipments)
    b = cm.classification_baseline(docs)
    wrong = [d for d in docs if (p := cm.rule_classifier(d.text)) is not None and p != d.doc_type]
    kinds = sorted({(d.doc_type, cm.rule_classifier(d.text)) for d in wrong})
    print(f"  original rules: resolved {b.resolved}/{b.records}, correct {b.correct}, accuracy {b.accuracy_on_resolved:.3f}")
    print(f"  errors: {len(wrong)}  (true, predicted) pairs: {kinds}")
    original = list(cm._RULES)
    cm._RULES[:] = [original[2], original[0], original[1]]  # check the email header first
    try:
        b2 = cm.classification_baseline(docs)
    finally:
        cm._RULES[:] = original
    print(f"  email rule first: resolved {b2.resolved}/{b2.records}, correct {b2.correct}, accuracy {b2.accuracy_on_resolved:.3f}")
    residue = b2.records - b2.resolved
    for target in (0.95, 0.98):
        need = target * b2.records - b2.correct
        print(f"  overall {target:.0%} needs {need:.1f} of {residue} residue correct -> model accuracy {need / residue:.1%}")


def main():
    shipments = make_shipments()
    exercise_1(shipments); exercise_2(); exercise_3(shipments); exercise_4(shipments)


if __name__ == "__main__":
    main()
