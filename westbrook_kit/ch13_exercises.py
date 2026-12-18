"""Chapter 13 worked exercises.

Run: python -m westbrook_kit.ch13_exercises
13.1 retries that multiply; 13.2 a backfill's size and duration;
13.3 how long a change-triggered build should wait; 13.4 Harrow &
Pike's night batch and its revenue backfill; 13.5 Saltmarsh's cron
job. No model is called; every value is synthetic (orchestrate.py).
"""
from . import grain as G
from . import orchestrate as O

hm = O.hm


def main():
    print("== Exercise 13.1: retries that multiply")
    for label, layers in (("scheduler 3, driver 3, pool 2", (3, 3, 2)),
                          ("scheduler 3 only", (3,)),
                          ("five layers, three tries each",
                           (2, 2, 2, 2, 2))):
        print(f"  {label:<30} attempts per query "
              f"{O.layered_attempts(*layers)}")
    print("  backoff delays, base 60 s, cap 960 s: "
          + ", ".join(str(int(O.backoff(n))) for n in range(1, 8)))

    print("== Exercise 13.2: a backfill's size and duration (1-19 Oct)")
    for r in O.REPROCESS:
        days = O.plan_backfill(O.ALERT_RUNS, 1, 19, r)
        print(f"  reprocess {r:<9} runs {len(days):>2}; hours at "
              f"max_active 1: {O.backfill_hours(days, 1):>4}; "
              f"at 4: {O.backfill_hours(days, 4):>4}")

    print("== Exercise 13.3: how long a change-triggered build waits")
    msgs, loads = G.day()
    pos, links = G.orders(loads)
    ch = O.plan_changes(loads, links)
    cs = O.order_contacts(loads, links, ch)
    keep = O.DEBOUNCE
    for d in (1, 5, 15):
        O.DEBOUNCE = d
        a = O.score_day(loads, links, ch, cs, "on_change")
        g = O.score_day(loads, links, ch, cs, "on_change", gate=True)
        lag = max(v for _, v in O.staleness_curve(links, ch,
                                                   "on_change", 1))
        print(f"  debounce {d:>2}: builds {a['builds']:>2}; stale "
              f"{a['stale']}, told to wait {g['wait']}; longest "
              f"lag {lag} min")
    O.DEBOUNCE = keep

    print("== Exercise 13.4: Harrow & Pike's night batch (30 nights)")
    n = O.harrow_nights()
    for mode in ("clock", "dependency"):
        x = O.harrow_schedule(n, mode)
        print(f"  {mode:<10} by 06:00 {x['by6']} of {len(n)}; "
              f"unfinished input {x['partial']}; latest "
              f"{hm(x['latest'])}")
    for mode in ("append", "overwrite"):
        rows = O.harrow_backfill(mode=mode)
        print(f"  backfill run twice, {mode:<9}: {rows[0]:,} rows a "
              f"day, {sum(rows):,} in 7 days")

    print("== Exercise 13.5: Saltmarsh's 06:00 cron job (30 days)")
    s = O.saltmarsh_month()
    print(f"  ran {s['ran']} of 30; reports with an earlier day's "
          f"figures {s['stale_reports']}")
    print(f"  held back by a data-date check: {s['held']}")


if __name__ == "__main__":
    main()
