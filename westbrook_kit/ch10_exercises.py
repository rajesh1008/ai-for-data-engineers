"""Chapter 10 worked exercises.

Run: python -m westbrook_kit.ch10_exercises
10.1 choose a watermark bound; 10.2 grade a windowing job an agent
wrote, by replay; 10.3 crash the alert job at three moments;
10.4 Harrow & Pike's app sessions by two clocks; 10.5 Saltmarsh's
recompute. No model is called; all data synthetic (streams.py).
"""
from . import streams as S

hm = S.hm


def main():
    A = S.gate_day()
    print("Exercise 10.1: watermark bound, heartbeats, no lateness")
    print("bound  dropped  no coverage  backlog  median  max")
    for b in (2, 10, 30, 90):
        e, d, p = S.event_windows(A, bound=b, beats=True)
        s, c = S.score(e, d, p, A), S.causes(d)
        print(f"{b:>5} {s['dropped']:>8} {c['no coverage']:>12} "
              f"{c['gateway backlog']:>8} {s['median_latency']:>7} "
              f"{s['max_latency']:>4}")

    print("Exercise 10.2: grade a windowing job by replay")
    tr = S.truth(A)
    board = S.by_processing_time(A)
    print(f"single run against the board it replaces: "
          f"{sum(board[w] == S.by_processing_time(A)[w] for w in tr)} "
          f"of {len(tr)} hours match")
    runs = []
    for seed in (1, 2, 3):
        B = S.redeliver(A, seed)
        pt = S.by_processing_time(B)
        ev = S.latest(S.event_windows(B, **S.STRATEGIES[4][1])[0])
        runs.append(pt)
        print(f"delivery {seed}: hours wrong, clock job "
              f"{sum(pt[w] != tr[w] for w in tr):>2}, event-time job "
              f"{sum(ev.get(w) != tr[w] for w in tr)}")
    unstable = sum(len({r[w] for r in runs}) > 1 for w in tr)
    print(f"hours where the clock job's three replays disagree: "
          f"{unstable} of {len(tr)}")

    print("Exercise 10.3: crash the alert job at three moments")
    M = S.estimate_day()
    ref = S.run_alerts(M)
    print("crash   " + "".join(f"{k:>8}" for k in S.SINKS))
    for c in (649, 827, 1000):
        row = [S.effects(S.run_with_crash(M, c, k), ref)["extra"]
               for k in S.SINKS]
        print(f"{hm(c)}   " + "".join(f"{x:>8}" for x in row))

    print("Exercise 10.4: Harrow & Pike app sessions, 30-minute gap")
    ev = S.pantry_events()
    a, orders = S.sessions(ev)
    b, _ = S.sessions(ev, clock="seen")
    late = sum(e[2] > e[1] for e in ev)
    print(f"events {len(ev):,}; buffered offline {late}; orders "
          f"{orders}")
    print(f"sessions by event time {a:,}; conversion "
          f"{100 * orders / a:.1f}%")
    print(f"sessions by time seen  {b:,}; conversion "
          f"{100 * orders / b:.1f}%")

    print("Exercise 10.5: Saltmarsh recomputes 'late loads today'")
    r = S.saltmarsh_recompute()
    print(f"events a day {r['events_a_day']:,}; runs {r['runs']}; "
          f"rows read {r['rows_read']:,}")
    print(f"worst staleness {r['worst_staleness_min']} min; each run "
          f"rereads the day, so a late event")
    print("  is counted at the next run; no watermark, no state")


if __name__ == "__main__":
    main()
