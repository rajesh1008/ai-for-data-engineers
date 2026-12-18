"""Chapter 9 worked exercises.
Run: python -m westbrook_kit.ch09_exercises

9.1 lookback, full snapshots and what each costs; 9.2 grading a loader
an agent wrote; 9.3 building a copy from table plus log, and repairing
it; 9.4 Harrow & Pike: four feeds, one revenue number; 9.5 Saltmarsh
Freight's one feed. No model is called; every input is synthetic.
"""
from . import feeds as F
from . import ingest as I

END = 7 * I.DAY + I.EXTRACT_AT


def wrong(r):
    return sum(len(v) for v in r.values())


def main():
    log = I.build_week()
    P = I.planted(log)
    src = I.state_at(log, END)

    print("== Exercise 9.1: lookback and a full snapshot, 7 nights")
    print("plan                rows moved stale late bulk long orphan")
    plans = [("no lookback", dict()), ("60 min", dict(lookback=60)),
             ("240 min", dict(lookback=240)),
             ("720 min", dict(lookback=720)),
             ("full snapshot", dict(full=True))]
    for name, kw in plans:
        nightly, t = I.run_batch(log, **kw)
        r = I.reconcile(src, t)
        st = set(r["stale"])
        print(f"{name:<19} {sum(n['rows'] for n in nightly):>10,} "
              f"{len(st):>5} {len(st & P['late commit']):>4} "
              f"{len(st & P['bulk fix']):>4} "
              f"{len(st & P['ten-hour transaction']):>4} "
              f"{len(r['orphan']):>6}")

    print("== Exercise 9.2: grading a loader an agent wrote")
    print("loader          single run   four replays   verdicts")
    for L in I.LOADERS:
        res = [I.replay(log, L, s)[0] for s in I.SCHEDULES]
        single = "certified" if res[0] == "PASS" else "rejected"
        ok = res.count("PASS")
        crashes, silent = res.count("CRASH"), res.count("WRONG")
        print(f"{L.name:<15} {single:<12} {ok} of 4 pass     "
              f"{crashes} crash, {silent} silently wrong")
    for h in (200, 500, 1000):
        v = I.replay(log, I.GuardedMerge, "late", horizon=h)[0]
        print(f"tombstones kept {h:>4} deliveries, late schedule: {v}")

    print("== Exercise 9.3: a copy from table plus log")
    print("mode       delay  missing orphan stale")
    for mode in ("gap", "overwrite", "watermark"):
        for delay in (2, 8, 20):
            t, s = I.bootstrap(log, mode, delay=delay)
            r = I.reconcile(s, t)
            print(f"{mode:<10} {delay:>4}  {len(r['missing']):>7} "
                  f"{len(r['orphan']):>6} {len(r['stale']):>5}")

    print("== Exercise 9.4: Harrow & Pike, one day of revenue")
    o = F.harrow_orders()
    now, fixed = F.harrow_feeds(o), F.harrow_feeds(o, fixed=True)
    truth = now["truth"]
    print(f"Finance's reconciled extract: ${truth:,.0f}")
    for k in ("rev_orders_daily", "rev_ops_snapshot",
              "rev_marketing_cube"):
        gap = now[k] - truth
        side = "inside" if abs(gap) <= 25_000 else "outside"
        print(f"{k:<19} ${now[k]:>10,.0f} gap {gap:>+10,.0f} {side}")
    canc = sum(a for t, a, j, g, l in o if g) / 100
    canc_seen = sum(a + j for t, a, j, g, l in o if g and not l) / 100
    late = sum(a + j for t, a, j, g, l in o if l and not g) / 100
    adj = sum(j for t, a, j, g, l in o if not g) / 100
    print(f"cancelled orders still in the append table: ${canc:,.0f}")
    print(f"retried batches counted twice: ${now['duplicates']:,.0f}")
    print(f"net adjustments the append table ignores: ${adj:+,.0f}")
    print(f"pull never deletes cancelled orders: ${canc_seen:,.0f}")
    print(f"pull never sees late commits: ${late:,.0f}")
    print("with merge, delete propagation and a content check: "
          + ", ".join(f"{abs(fixed[k] - truth):,.0f}" for k in
                      ("rev_orders_daily", "rev_ops_snapshot",
                       "rev_marketing_cube")))

    print("== Exercise 9.5: Saltmarsh Freight")
    west = F.cards("23 June")
    west_n = sum(1 for c in west for p in F.PROMISES
                 if c.promises.get(p) is not None)
    salt = F.saltmarsh_cards()
    salt_n = sum(1 for c in salt for p in F.PROMISES
                 if c.promises.get(p) is not None)
    print(f"Westbrook: {len(west)} feeds, {west_n} promises apply, "
          f"{sum(len(c.gaps()) for c in west)} gaps on 23 June")
    print(f"Saltmarsh: {len(salt)} feed, {salt_n} promises apply, "
          f"gaps {len(salt[0].gaps())}: {', '.join(salt[0].gaps())}")
    secs = F.SALTMARSH_EVENTS_PER_YEAR / I.ROWS_PER_S
    print(f"full copy of a year's events at 20,000 rows/s: {secs:.0f} s")


if __name__ == "__main__":
    main()
