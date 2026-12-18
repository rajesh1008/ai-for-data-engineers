"""Chapter 10 lab: event time, watermarks, late data, state and the
effects of a stream that restarts.

Run: python -m westbrook_kit.ch10
Sections: 1 the Joliet gate day; 2 the board by clock hour against
the truth by event hour; 3 five watermark strategies; 4 the yard
lead's question; 5 the estimate stream and delay alerts; 6 a crash
and five ticket sinks; 7 state time-to-live; 8 stream cards. No model
is called; the ticket wording comes from a stand-in. Every arrival,
message, outage and figure is synthetic (streams.py).
"""
import textwrap

from . import streams as S

hm = S.hm
CRASH = 649                          # 10:49, nine minutes after 10:40


def main():
    A = S.gate_day()
    print("== 1. Monday 20 July at the Joliet gate")
    print(f"arrivals {len(A)} from {len(S.CARRIERS)} carriers; missed "
          f"appointment {sum(a.missed for a in A)}")
    nc = sum(a.cause == "no coverage" for a in A)
    gb = sum(a.cause == "gateway backlog" for a in A)
    print(f"reached the stream late: no coverage {nc}, "
          f"gateway backlog {gb}")
    print(f"Kestrel Freight's gateway down {hm(S.OUTAGE[0])} to "
          f"{hm(S.OUTAGE[1])}")

    print("== 2. Board by clock hour, truth by event hour")
    tr, pt = S.truth(A), S.by_processing_time(A)
    print("hour   trucks  board   missed  board")
    for w in tr:
        print(f"{hm(w)}  {tr[w][0]:>6} {pt[w][0]:>6}   {tr[w][1]:>6} "
              f"{pt[w][1]:>6}")
    diff = sum(pt[w] != tr[w] for w in tr)
    print(f"hours where the board differs from the truth: {diff} of "
          f"{len(tr)}")

    print("== 3. Five watermark strategies, hourly event-time windows")
    print("strategy                  dropped upd  median max  held")
    for name, kw in S.STRATEGIES:
        e, d, p = S.event_windows(A, **kw)
        s = S.score(e, d, p, A)
        print(f"{name:<26}{s['dropped']:>6} {s['updates']:>4} "
              f"{s['median_latency']:>6} {s['max_latency']:>4} "
              f"{s['peak_windows']:>5}")
    for name, kw in S.STRATEGIES:
        c = S.causes(S.event_windows(A, **kw)[1])
        if sum(c.values()):
            print(f"  dropped by {name[2:]}: gateway backlog "
                  f"{c['gateway backlog']}, no coverage "
                  f"{c['no coverage']}")
    back = sorted((a.seen, a.event) for a in A
                  if a.carrier == "Kestrel Freight"
                  and a.seen >= S.OUTAGE[1] and not a.cause)[0]
    last = max(a.seen for a in A if a.cause == "gateway backlog")
    print(f"  Kestrel back: first live crossing {hm(back[1])}, seen "
          f"{hm(back[0])};")
    print(f"  backlog sent {hm(S.OUTAGE[1])} to {hm(last)}")

    print("== 4. The yard lead's question, every 15 minutes")
    print("policy      answered  wrong  declined")
    for pol in S.POLICIES:
        a, w, d = S.answers(A, pol)
        print(f"{pol:<10} {a:>9} {w:>6} {d:>9}")
    marks = [(t, S.watermark_at(A, t, **S.POLICIES["watermark"]))
             for t in (840, 855, 900, 915)]
    print("watermark with heartbeats at")
    print("  " + ", ".join(f"{hm(t)}: {hm(m)}" for t, m in marks))

    print("== 5. Estimates for Wednesday 12 August")
    M = S.estimate_day()
    ref = S.run_alerts(M)
    late = sum(t.kind == "late" for t in ref)
    pairs = len({(m.load, m.sent) for m in M})
    print(f"messages {len(M):,}; loads {len({m.load for m in M})}; "
          f"distinct (load, sent) {pairs:,}")
    print(f"reference run: {len(ref)} tickets ({late} late, "
          f"{len(ref) - late} clear)")
    x, lost = S.compare(S.run_alerts(M, order="received"), ref)
    print(f"last received wins: {x} extra tickets, {lost} missing")

    print(f"== 6. A crash at {hm(CRASH)} (checkpoint 10:40, restart "
          f"{hm(CRASH + S.RESTART_MIN)})")
    print("sink     tickets extra lost worded  delay med max")
    for k in S.SINKS:
        e = S.effects(S.run_with_crash(M, CRASH, k), ref)
        print(f"{k:<8} {e['tickets']:>7} {e['extra']:>5} "
              f"{e['lost']:>4} {e['worded_twice']:>6} "
              f"{e['median_delay']:>10} {e['max_delay']:>3}")

    print("== 7. State time-to-live for the alert job")
    print("ttl       tickets extra lost  keys at 18:00")
    for ttl, n, x, lost, keys in S.ttl_sweep(M):
        lab = f"{ttl} min" if ttl else "all day"
        print(f"{lab:<9} {n:>7} {x:>5} {lost:>4} {keys:>14}")

    print("== 8. Stream cards")
    for stage in ("20 July", "4 September"):
        cs = S.stream_cards(stage)
        print(f"{stage}: {sum(len(c.gaps()) for c in cs)} gap(s)")
        for c in cs:
            print(f"  {c.feed}; owner {c.owner}")
            g = ", ".join(c.gaps()) or "none"
            for line in textwrap.wrap("gaps: " + g, 62):
                print("      " + line)


if __name__ == "__main__":
    main()
