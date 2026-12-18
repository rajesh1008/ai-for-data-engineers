"""Chapter 9 lab: how each copy is fed, and what each feed gets wrong.

Run: python -m westbrook_kit.ch09
Sections: 1 the TMS week and its log; 2 the nightly extract, night by
night; 3 the replica under a month-end report; 4 carriers' estimates
by EDI; 5 three loaders under four delivery schedules; 6 building a
copy from table plus log; 7 reconciliation by key-range digest;
8 when a copy learns of a delivery, and the slot's runway; 9 feed
cards. No model is called. The log, the stall, the planted failures
and every figure are synthetic (ingest.py, feeds.py).
"""
import textwrap

from . import feeds as F
from . import ingest as I

END = 7 * I.DAY + I.EXTRACT_AT


def hhmm(m):
    return f"{m // 60 % 24:02d}:{m % 60:02d}"


def main():
    log = I.build_week()
    P = I.planted(log)
    kinds = {k: sum(c.op == k for c in log if c.commit >= 0)
             for k in "IUD"}
    print("== 1. The TMS week")
    week = sum(kinds.values())
    print(f"changes in the log {len(log):,}; this week {week:,}")
    print(f"  inserts {kinds['I']:,}, updates {kinds['U']:,}, "
          f"deletes {kinds['D']:,}")
    print(f"planted: {len(P['late commit'])} late commits, "
          f"{len(P['bulk fix'])} bulk-fix rows, "
          f"{len(P['ten-hour transaction'])} ten-hour transaction")

    print("== 2. Nightly extract at 06:40, no lookback")
    nightly, _ = I.run_batch(log)
    print("night  rows  status   missing orphan stale")
    for n in range(1, 8):
        nt, tgt = I.run_batch(log, nights=n)
        r = I.reconcile(I.state_at(log, n * I.DAY + I.EXTRACT_AT), tgt)
        print(f"{n:>5} {nightly[n - 1]['rows']:>5}  "
              f"{nightly[n - 1]['status']}  {len(r['missing']):>7} "
              f"{len(r['orphan']):>6} {len(r['stale']):>5}")
    nt, _ = I.run_batch(log, stall_from=5)
    print("extract returning nothing from night 5, rows by night:")
    rows_by_night = ", ".join(str(x["rows"]) for x in nt)
    print(f"  {rows_by_night} (all SUCCESS)")

    print("== 3. The replica on 30 June")
    rows = F.replica_monitor()
    b = F.first_breach(rows, lambda r: r["content_lag"] > F.LIMIT_MIN)
    print(f"stall begins {hhmm(612)}, lasts 47 min; receiver connected "
          "throughout")
    print(f"connection check first fails: "
          f"{F.first_breach(rows, lambda r: not r['connected'])}")
    print(f"content check first fails: {hhmm(b)} (lag "
          f"{rows[b]['content_lag']} min, limit {F.LIMIT_MIN})")
    print(f"peak content lag {max(r['content_lag'] for r in rows)} min")
    print(f"Q01 answers read stale: gate on connection "
          f"{F.answers_served_stale(rows, None)}, gate on content "
          f"{F.answers_served_stale(rows, b)}")

    print("== 4. Carriers' estimates by EDI at 11:00")
    msgs, truth = F.edi_messages()
    n, u, a, bb = F.edi_estimates(msgs)
    print(f"messages received {n}; after dropping repeats {u}")
    print("load  actual  last-received  err  carrier-time  err")
    for k in sorted(truth):
        print(f"{k}  {hhmm(truth[k])}   {hhmm(a[k][3])}         "
              f"{abs(a[k][3] - truth[k]):>3}  {hhmm(bb[k][3])}         "
              f"{abs(bb[k][3] - truth[k]):>3}")

    print("== 5. Three loaders, four delivery schedules")
    print(f"{'loader':<16}" + "".join(f"{x:<11}" for x in I.SCHEDULES))
    notes = []
    for L in I.LOADERS:
        cells = []
        for sch in I.SCHEDULES:
            v, d, _ = I.replay(log, L, sch)
            cells.append(v)
            if v == "WRONG":
                notes.append(f"{L.name}, {sch}: {d[0]} keys differ, "
                             f"delivered count off by {d[1]}")
        print(f"{L.name:<16}" + "".join(f"{x:<11}" for x in cells))
    for line in notes:
        print("  " + line)
    for h in (200, 500, 1000):
        v, d, ld = I.replay(log, I.GuardedMerge, "late", horizon=h)
        print(f"guarded-merge, tombstones kept {h:>4} deliveries: {v}")

    print("== 6. A copy from table plus log, from 12:00 on Wednesday")
    for m in ("gap", "overwrite", "watermark"):
        t, s = I.bootstrap(log, m)
        r = I.reconcile(s, t)
        print(f"{m:<10} missing {len(r['missing'])} orphan "
              f"{len(r['orphan'])} stale {len(r['stale'])}")

    print("== 7. Reconciliation by key-range digest")
    t, s6 = I.bootstrap(log, "overwrite")
    bad = I.differing_buckets(s6, t)
    read = sum(1 for k in set(s6) | set(t)
               if I.zlib.crc32(k.encode()) % 1024 in bad)
    n_bad = sum(len(v) for v in I.reconcile(s6, t).values())
    print(f"copy with {n_bad} wrong keys; 1,024 digests compared")
    print(f"{len(bad)} digests differ; keys re-read {read} of "
          f"{len(s6):,}")
    fixed = I.repair(s6, t, bad)
    left = sum(len(v) for v in I.reconcile(s6, fixed).values())
    print(f"after re-reading those keys: {left} wrong")

    t_chk = 2 * I.DAY + 720
    cdc = I.cdc_target_at(log, t_chk)
    for w in (0, 6):
        r = I.reconcile(I.state_at(log, t_chk - w), cdc)
        print(f"micro-batch copy at 12:00, source {w} min earlier: "
              f"{sum(len(v) for v in r.values())} differences")

    print("== 8. When the EDW learns of a delivery")
    for name, fn in (("nightly extract", I.visible_nightly),
                     ("5-minute batch", I.visible_cdc)):
        x = I.delivery_lags(log, fn)
        print(f"{name:<16} {len(x):,} deliveries; median {I.pct(x, .5)}"
              f", p95 {I.pct(x, .95)}, max {x[-1]} min")
    _, tg = I.run_batch(log)
    st = I.reconcile(I.state_at(log, END), tg)["stale"]
    srcs = I.state_at(log, END)
    lost = sum(1 for k in st if srcs[k].sidx == 3 and tg[k].sidx < 3)
    print(f"delivered at source, not in nightly copy: {lost}")
    print("slot runway at the primary (180 GB free, 100 GB cap)")
    for name, rate, full, cap in F.slot_runway():
        print(f"  {name:<16} {rate:>4.1f} GB/h  disk full "
              f"{full:>5.1f} h  slot lost {cap:>5.1f} h")
    print(f"  re-snapshot of 410M rows at 20,000 rows/s: "
          f"{F.resnapshot_hours():.1f} h")

    print("== 9. Feed cards")
    for stage in ("23 June", "10 July"):
        cs = F.cards(stage)
        n = sum(len(c.gaps()) for c in cs)
        print(f"{stage}: {n} gap(s)")
        for c in cs:
            g = ", ".join(c.gaps()) or "none"
            print(f"  {c.feed}; owner {c.owner}")
            for line in textwrap.wrap("gaps: " + g, 66):
                print("      " + line)


if __name__ == "__main__":
    main()
