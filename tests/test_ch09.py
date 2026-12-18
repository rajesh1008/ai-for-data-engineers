"""Pins every Chapter 9 number quoted in the book. No model is called:
the TMS week, the stall, the carriers' messages, the orders and every
failure are planted in seeded fixtures (ingest.py, feeds.py); the
extracts, loaders, bootstraps, reconciliation and arithmetic are real
code."""
from westbrook_kit import feeds as F
from westbrook_kit import ingest as I

LOG = I.build_week()
END = 7 * I.DAY + I.EXTRACT_AT
SRC = I.state_at(LOG, END)


def counts(r):
    return {k: len(v) for k, v in r.items()}


def test_the_week():
    assert len(LOG) == 39_980
    wk = [c for c in LOG if c.commit >= 0]
    assert [sum(c.op == k for c in wk) for k in "IUD"] == [1050, 18653, 277]
    P = I.planted(LOG)
    assert [len(P[k]) for k in ("late commit", "bulk fix",
                                "ten-hour transaction")] == [83, 40, 1]
    assert all(a.lsn < b.lsn and a.commit <= b.commit
               for a, b in zip(LOG, LOG[1:]))


def test_nightly_extract_drifts_while_reporting_success():
    nightly, _ = I.run_batch(LOG)
    assert all(n["status"] == "SUCCESS" for n in nightly)
    assert [n["rows"] for n in nightly][:3] == [2305, 1944, 1873]
    seen = []
    for n in (1, 4, 7):
        _, t = I.run_batch(LOG, nights=n)
        r = I.reconcile(I.state_at(LOG, n * I.DAY + I.EXTRACT_AT), t)
        seen.append((len(r["orphan"]), len(r["stale"])))
    assert seen == [(41, 0), (181, 75), (277, 96)]
    stall, _ = I.run_batch(LOG, stall_from=5)
    assert [n["rows"] for n in stall][4:] == [0, 0, 0]
    assert all(n["status"] == "SUCCESS" for n in stall)


def test_lookback_and_full_snapshot():
    P = I.planted(LOG)
    out = {}
    for name, kw in (("none", {}), ("60", dict(lookback=60)),
                     ("240", dict(lookback=240)),
                     ("720", dict(lookback=720)),
                     ("full", dict(full=True))):
        nightly, t = I.run_batch(LOG, **kw)
        r = I.reconcile(SRC, t)
        st = set(r["stale"])
        out[name] = (sum(n["rows"] for n in nightly), len(st),
                     len(st & P["late commit"]), len(st & P["bulk fix"]),
                     len(st & P["ten-hour transaction"]),
                     len(r["orphan"]))
    assert out == {"none": (13345, 96, 55, 40, 1, 277),
                   "60": (13875, 41, 0, 40, 1, 277),
                   "240": (14831, 40, 0, 40, 0, 277),
                   "720": (16110, 40, 0, 40, 0, 277),
                   "full": (143147, 0, 0, 0, 0, 0)}


def test_replica_monitor_content_not_connection():
    rows = F.replica_monitor()
    assert F.first_breach(rows, lambda r: not r["connected"]) is None
    b = F.first_breach(rows, lambda r: r["content_lag"] > F.LIMIT_MIN)
    assert b == 617 and max(r["content_lag"] for r in rows) == 47
    assert F.answers_served_stale(rows, None) == 8
    assert F.answers_served_stale(rows, b) == 0


def test_edi_ordering():
    msgs, truth = F.edi_messages()
    n, u, a, b = F.edi_estimates(msgs)
    assert (n, u) == (26, 24)
    assert [abs(a[k][3] - truth[k]) for k in sorted(truth)] == \
        [15, 15, 15, 15, 30, 30]
    assert all(b[k][3] == truth[k] for k in truth)


def test_loaders_under_schedules():
    got = {L.name: [I.replay(LOG, L, s)[0] for s in I.SCHEDULES]
           for L in I.LOADERS}
    assert got == {
        "insert-only": ["PASS", "CRASH", "CRASH", "CRASH"],
        "upsert-arrival": ["PASS", "PASS", "WRONG", "PASS"],
        "guarded-merge": ["PASS", "PASS", "PASS", "PASS"]}
    v, d, _ = I.replay(LOG, I.UpsertArrival, "late")
    assert d == (36, 2)
    assert [I.replay(LOG, I.GuardedMerge, "late", horizon=h)[0]
            for h in (200, 500, 1000)] == ["WRONG", "WRONG", "PASS"]


def test_bootstrap_modes():
    got = {}
    for m in ("gap", "overwrite", "watermark"):
        t, s = I.bootstrap(LOG, m)
        got[m] = counts(I.reconcile(s, t))
    assert got == {"gap": {"missing": 0, "orphan": 15, "stale": 21},
                   "overwrite": {"missing": 0, "orphan": 9, "stale": 13},
                   "watermark": {"missing": 0, "orphan": 0, "stale": 0}}


def test_digests_and_settling_window():
    t, s = I.bootstrap(LOG, "overwrite")
    bad = I.differing_buckets(s, t)
    assert len(bad) == 22
    assert sum(1 for k in set(s) | set(t)
               if I.zlib.crc32(k.encode()) % 1024 in bad) == 457
    assert sum(map(len, I.reconcile(s, I.repair(s, t, bad)).values())) == 0
    cdc = I.cdc_target_at(LOG, 2 * I.DAY + 720)
    for w, n in ((0, 22), (6, 0)):
        r = I.reconcile(I.state_at(LOG, 2 * I.DAY + 720 - w), cdc)
        assert sum(map(len, r.values())) == n


def test_visibility_and_runway():
    nt = I.delivery_lags(LOG, I.visible_nightly)
    cd = I.delivery_lags(LOG, I.visible_cdc)
    assert (len(nt), I.pct(nt, .5), I.pct(nt, .95), nt[-1]) == \
        (3867, 997, 1387, 1439)
    assert (I.pct(cd, .5), I.pct(cd, .95), cd[-1]) == (3, 5, 5)
    run = {n: (round(f, 1), round(c, 1)) for n, _, f, c in F.slot_runway()}
    assert run["month-end close"] == (15.7, 8.7)
    assert round(F.resnapshot_hours(), 1) == 5.7


def test_feed_cards():
    a = F.cards("23 June")
    assert sum(len(c.gaps()) for c in a) == 19
    assert a[2].owner is None and "owner" in a[2].gaps()
    b = F.cards("10 July")
    assert [len(c.gaps()) for c in b] == [0, 0, 0, 1, 0]
    s = F.saltmarsh_cards()[0]
    assert s.gaps() == ["content_lag", "runbook"]


def test_harrow_feeds():
    o = F.harrow_orders()
    now, fixed = F.harrow_feeds(o), F.harrow_feeds(o, fixed=True)
    gap = {k: round(now[k] - now["truth"])
           for k in ("rev_orders_daily", "rev_ops_snapshot",
                     "rev_marketing_cube")}
    assert gap == {"rev_orders_daily": 63275, "rev_ops_snapshot": -49155,
                   "rev_marketing_cube": -1597664}
    assert all(abs(v) > 25_000 for v in gap.values())
    assert all(fixed[k] == fixed["truth"] for k in gap)


def test_ch09_output_matches_pinned(capsys):
    from westbrook_kit import ch09, ch09_exercises
    ch09.main()
    out = capsys.readouterr().out
    assert "content check first fails: 10:17" in out
    ch09_exercises.main()
    out = capsys.readouterr().out
    assert "single run" in out and "full snapshot" in out
