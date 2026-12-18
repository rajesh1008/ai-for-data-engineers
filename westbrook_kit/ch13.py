"""Chapter 13 lab: orchestration, retries and backfills.

Run: python -m westbrook_kit.ch13
Sections: 1 the plan changes of 19 October; 2 the 09:15 answer and
the two gate rules; 3 three ways to rebuild the bridge; 4 retries
against the replica on 14 October; 5 a retry and the bridge write;
6 which days a backfill creates; 7 the delay alerts' backfill; 8 the
assistant and the scheduler. No model is called; every order, load,
job and ticket is synthetic (orchestrate.py, grain.py, streams.py).
"""
from . import grain as G
from . import orchestrate as O

hm = O.hm


def main():
    msgs, loads = G.day()
    pos, links = G.orders(loads)
    ch = O.plan_changes(loads, links)
    mv = O.the_move(ch)

    print("== 1. Plan changes on 19 October (6 Oct day replayed)")
    print(f"moves saved {len(ch)}, between {hm(ch[0].t)} and "
          f"{hm(ch[-1].t)}; orders {len({c.po for c in ch})}; "
          f"cases moved {sum(c.cases for c in ch):,}")
    whole = sum(1 for c in ch if (c.po, c.src) not in
                {(p, ld) for p, ld, _ in O.plan_at(links, ch, c.t)})
    print(f"moves that emptied a link {whole}; "
          f"partial moves {len(ch) - whole}")
    print(f"07:40 move: {mv.po} ({G.HALVORSEN}), {mv.cases} cases "
          f"from {mv.src} to {mv.dst}")

    print("== 2. The 09:15 answer, from the bridge built at 02:00")
    t = 555
    for label, plan in (("bridge (02:00)", O.plan_at(links, ch, 120)),
                        ("plan at 09:15", O.plan_at(links, ch, t))):
        print(f"{label}:")
        for line in O.order_lines(msgs, loads, plan, mv.po, t):
            print(f"  {line}")
    pend = O.pending_since(ch, 120, mv.po, t)
    print(f"bridge age {hm(t - 120)}; change pending since {hm(pend)} "
          f"({t - pend} min)")
    for rule in ("age", "pending"):
        print(f"  gate rule '{rule}': {O.gate(120, t, pend, rule)}")

    print("== 3. Three ways to rebuild the bridge (80 order questions)")
    cs = O.order_contacts(loads, links, ch)
    print("strategy  builds right stale lag max | gate: declined, wait")
    for s in ("nightly", "hourly", "on_change"):
        a = O.score_day(loads, links, ch, cs, s)
        g = O.score_day(loads, links, ch, cs, s, gate=True)
        lag = max(v for _, v in O.staleness_curve(links, ch, s, 1))
        print(f"{s:<9} {a['builds']:>6} {a['right']:>5} {a['stale']:>5}"
              f" {lag:>7} | {g['declined']:>3}, {g['wait']} (stale "
              f"{g['stale']})")

    print("== 4. Retries against the replica, 14 October 02:00")
    print(f"{O.JOBS} jobs at 02:00; {O.CONNECTIONS} connections; "
          f"replica down {hm(120 + O.REPLICA_DOWN[0] // 60)} to "
          f"{hm(120 + O.REPLICA_DOWN[1] // 60)}")
    print("policy       attempts  no slot  failed  done  last done")
    for p in ("fixed", "exponential", "jitter", "pool"):
        x = O.retry_storm(p)
        print(f"{p:<12} {x['attempts']:>8} {x['rejected']:>8} "
              f"{x['failed']:>7} {x['done']:>5}  {hm(120 + x['last'] // 60)}")

    print("== 5. A retry and the bridge write (14 October)")
    for mode in ("append", "overwrite"):
        con = O.bridge_db()
        O.write_bridge(con, links, "2026-10-13", "overwrite")
        O.run_with_retries(con, links, "2026-10-14", mode, 812)
        print(f"{mode:<9} rows {O.bridge_rows(con, '2026-10-14'):,}; "
              f"pairs on more than one row "
              f"{O.grain_violations(con, '2026-10-14')}; 13 Oct rows "
              f"{O.bridge_rows(con, '2026-10-13'):,}")

    print("== 6. Which days a backfill creates (delay alerts, 12-16 Oct)")
    for r in O.REPROCESS:
        days = O.plan_backfill(O.ALERT_RUNS, 12, 16, r)
        print(f"  reprocess {r:<9} -> {days or 'no runs'}")

    print("== 7. The delay alerts' backfill (Kestrel's corrected file)")
    d = O.backfill_diff(O.alert_week())
    print("day     both  only received  only corrected")
    for day, v in d.items():
        print(f"{day} Oct {v['both']:>5} {v['only_received']:>14} "
              f"{v['only_corrected']:>15}")
    tot = {k: sum(v[k] for v in d.values()) for k in
           ("both", "only_received", "only_corrected")}
    print(f"total  {tot['both']:>5} {tot['only_received']:>14} "
          f"{tot['only_corrected']:>15}")
    for p in O.POLICIES:
        a = O.apply_policy(d, p)
        print(f"  policy {p:<8}: tickets sent {a['sent']}, "
              f"cancelled {a['cancelled']}, review rows "
              f"{a['review_rows']}")

    print("== 8. The assistant and the scheduler (14 October incident)")
    acts = O.ops_assistant(dict(duplicates=True, missed_days=True,
                                replica_down=True))
    for a in acts:
        print(f"  {a:<20} {O.authorise(a)}")
    print(f"  propose_rerun, approved: "
          f"{O.authorise('propose_rerun', 'Ray Marchant')}")


if __name__ == "__main__":
    main()
