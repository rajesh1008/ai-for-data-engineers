"""Chapter 2 worked exercises. Run: python -m westbrook_kit.ch02_exercises"""
import copy
import random
from dataclasses import replace

from . import harrow as hp
from . import money as m
from . import value_map as v


def ab_total(lines):
    g = v.totals_by_grade(lines)
    return g.get("A", 0) + g.get("B", 0)


def ex1_apportion():
    print("== Exercise 2.1: how much does one apportionment move the map?")
    base = copy.deepcopy(m.CREDITS)
    for share in (0.0, 0.25, 0.5, 0.75, 1.0):
        credits = [replace(c, data_share=share) if c.credit_id == "C-2025-14" else c for c in base]
        app, _ = v.credits_by_cause(credits=credits)
        prevented = round(app["stale"] * m.PREVENTION["stale"])
        print(f"C-2025-14 data share {share:.2f}: stale credits ${app['stale']:>8,}  prevented ${prevented:>8,}")


def ex2_tornado():
    print("== Exercise 2.2: which assumption moves the business case most? (each varied -50% / +50%)")
    base = ab_total(v.value_map())
    results = []

    def stp(f):
        old = m.DOC_TYPES[:]
        m.DOC_TYPES[:] = [replace(d, stp_planned=min(1.0, d.stp_planned * f)) for d in old]
        try:
            return ab_total(v.value_map())
        finally:
            m.DOC_TYPES[:] = old

    def prevention(f):
        old = dict(m.PREVENTION)
        m.PREVENTION.update({k: min(1.0, val * f) for k, val in old.items()})
        try:
            return ab_total(v.value_map())
        finally:
            m.PREVENTION.clear(); m.PREVENTION.update(old)

    def change_after(f):
        old = m.HOURS_PER_CHANGE_AFTER
        m.HOURS_PER_CHANGE_AFTER = old * f
        try:
            return ab_total(v.value_map())
        finally:
            m.HOURS_PER_CHANGE_AFTER = old

    def run_cost(f):
        return ab_total(v.value_map(run_cost_per_doc=0.03 * f))

    for name, fn in (("straight-through rates", stp), ("credit prevention rates", prevention),
                     ("hours per change after migration", change_after), ("model cost per document", run_cost)):
        lo, hi = fn(0.5), fn(1.5)
        results.append((abs(hi - lo), name, lo, hi))
    print(f"base case ${base:,.0f}")
    for swing, name, lo, hi in sorted(results, reverse=True):
        print(f"{name:<34} -50%: ${lo:>11,.0f}  +50%: ${hi:>11,.0f}  swing ${swing:>9,.0f}")


def ex3_thresholds():
    print("== Exercise 2.3: how many POD dates clear the break-even threshold?")
    r = random.Random(22)
    rows = []
    for _ in range(2000):
        conf = min(0.9999, max(0.5, r.betavariate(18, 1.2)))
        correct = r.random() < (conf - 0.035)       # the model is overconfident by about 3.5 points
        rows.append((conf, correct))
    _, review, wrong, p_star = [t for t in v.thresholds() if t[0] == "pod_delivery_date"][0]
    for label, thr in (("break-even", p_star), ("0.95", 0.95), ("0.90", 0.90)):
        auto = [c for c in rows if c[0] > thr]
        err = sum(1 for c in auto if not c[1])
        cost = err * wrong + (len(rows) - len(auto)) * review
        print(f"threshold {label:<10} ({thr:.4f}): auto {len(auto):>4}/2000, wrong among auto {err:>3}, "
              f"expected cost ${cost:,.2f}")
    validated = sum(1 for c in rows if c[1])  # a TMS match confirms the correct ones deterministically
    print(f"validated against the TMS delivery event: {validated}/2000 confirmed without a person, "
          f"{2000 - validated} routed; wrong fields accepted 0")


def ex4_harrow():
    print("== Exercise 2.4: Harrow & Pike, where the money is not keying")
    hours = hp.REQUESTS_PER_QUARTER * 4 * hp.ANALYST_HOURS_PER_REQUEST
    print(f"analyst time on requests: {hours:,.0f} h a year, ${hours * hp.ANALYST_RATE:,.0f}")
    within = {t: sum(1 for g in gaps if g <= hp.TOLERANCE) for t, gaps in hp.REVENUE_GAPS.items()}
    for t, n in within.items():
        print(f"{t:<20} days within $25,000: {n:>2}/14   worst ${max(hp.REVENUE_GAPS[t]):,}")
    eligible_now = (1 - hp.REVENUE_SHARE_OF_REQUESTS) * hp.PANTRY_TARGET
    eligible_later = hp.PANTRY_TARGET
    print(f"Pantry may answer now (non-revenue only): {eligible_now:.1%} of requests, "
          f"${hours * eligible_now * hp.ANALYST_RATE:,.0f} a year of analyst time")
    print(f"after revenue reconciles: {eligible_later:.1%}, ${hours * eligible_later * hp.ANALYST_RATE:,.0f}")


if __name__ == "__main__":
    ex1_apportion(); ex2_tornado(); ex3_thresholds(); ex4_harrow()
