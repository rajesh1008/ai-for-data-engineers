"""Chapter 14 worked exercises.

Run: python -m westbrook_kit.ch14_exercises
14.1 how many false alarms a check set makes; 14.2 which test catches
which fault; 14.3 warn and error thresholds; 14.4 what a changed
column touches; 14.5 Harrow & Pike's thirty feeds; 14.6 Saltmarsh's one
check. No model is called; every value is synthetic.
"""
from . import lineage as L
from . import quality as Q
from . import watch as W


def main():
    print("== Exercise 14.1: false alarms across many checks")
    for n in (60, 300, 900):
        row = []
        for a in (0.01, 0.001):
            e, p = W.false_alarm_load(n, a)
            row.append(f"{a:.1%}: {e:.2f} a day, {p:.0%} of days")
        print(f"  {n:>3} checks at {row[0]}")
        print(f"{'':>13}at {row[1]}")

    print("== Exercise 14.2: which tests catch only one fault")
    m = Q.fault_matrix()
    for name in [c.name for c in Q.CHECKS]:
        only = [f for f, (_, r) in m.items() if name in r
                and len(r) == 1]
        print(f"  {name:<24} sole catch: {', '.join(only) or '-'}")

    print("== Exercise 14.3: warn and error thresholds on nulls")
    c = [x for x in Q.CHECKS if x.kind == "completeness"][0]
    for n in (0, 1, 5, 6, 60):
        print(f"  {n:>2} null rows -> {Q.status(c, n)}")

    print("== Exercise 14.4: what a change to tms_plan.cases touches")
    ch = L.column_impact("tms_plan.cases")
    print(f"  {len(ch)} columns:")
    for c in ch:
        print(f"    {c}")

    print("== Exercise 14.5: Harrow & Pike's thirty store feeds")
    f = W.harrow_feeds()
    for mode in ("flat", "weekday"):
        r = W.harrow_monitor(f, mode)
        print(f"  {mode:<8} {r['checks']} checks, caught "
              f"{r['caught']} of 3 outages, false alarms {r['false']}")

    print("== Exercise 14.6: Saltmarsh's morning sheet")
    s = W.saltmarsh_sheet()
    print(f"  stale days {s['stale']}, doubled days {s['doubled']}")
    print(f"  date check holds {s['date']}; date and count check "
          f"holds {s['both']}")
    print(f"  missed by the date check: {s['missed_by_date']}")


if __name__ == "__main__":
    main()
