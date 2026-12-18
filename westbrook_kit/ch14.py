"""Chapter 14 lab: quality, testing, lineage and monitors.

Run: python -m westbrook_kit.ch14
Sections: 1 the tests and what each blocks; 2 eight faults against
eight tests; 3 a unit test of the build logic; 4 declared lineage and
column lineage; 5 14 October: who read the bridge; 6 three monitors
on October's row counts; 7 false alarms; 8 one failure's alert storm;
9 the triage assistant's authority. No model is called; every table,
query and alert is synthetic (quality.py, lineage.py, watch.py).
"""
from . import lineage as L
from . import quality as Q
from . import watch as W


def main():
    print("== 1. The bridge's tests: where each runs, what it blocks")
    print("test                    kind          where          warn "
          "error")
    for c in Q.CHECKS:
        print(f"{c.name:<23} {c.kind:<13} {c.where:<14} "
              f"{str(c.warn_if or '-'):>4} {str(c.error_if or '-'):>5}")

    print("== 2. Eight faults against the tests (failing rows)")
    for f, (ok, res) in Q.fault_matrix().items():
        hits = ", ".join(f"{k.replace('bridge_', '')} {n} {s}"
                         for k, (n, s) in res.items()) or "none"
        print(f"{f:<8} {'published' if ok else 'refused':<9} {hits}")

    print("== 3. A unit test of the build logic (static input)")
    lines = [("H-58101", "PF-745", 261), ("H-58101", "PF-451", 200),
             ("H-58101", "PF-366", 217), ("H-58101", "PF-745", 0)]
    for row in Q.bridge_from_plan_lines(lines):
        print(f"  {row}")

    print("== 4. Declared lineage and column lineage")
    d = L.downstream(L.EDGES, "po_load_links")
    print("readers of po_load_links (hops):")
    for t, n in d.items():
        print(f"  {t} ({n})")
    print("tables upstream of order_answers: "
          f"{len(L.upstream(L.EDGES, 'order_answers'))}")
    print("root of order_answers.text: "
          f"{L.column_sources('order_answers.text')[0][0]}")
    print("depend on tms_plan.cases: "
          f"{len(L.column_impact('tms_plan.cases'))} columns")

    print("== 5. 14 October: who read the bridge while it was wrong")
    h = L.query_history()
    tab = L.reads_by_version(h)
    print("account            queries  partial  doubled")
    accts = list(L.DECLARED_READERS) + list(L.UNDECLARED_READERS)
    for a in accts:
        tot = sum(n for (x, _), n in tab.items() if x == a)
        print(f"{a:<18} {tot:>7} {tab[(a, 'partial')]:>8} "
              f"{tab[(a, 'doubled')]:>8}")
    tot = sum(tab.values())
    bad = sum(n for (_, s), n in tab.items() if s != "complete")
    print(f"all accounts {tot:,} queries; {bad:,} on a bad version")
    ev = L.run_events(h)
    hit, jobs, taint = L.impact(ev)
    print(f"runs with a lineage record {len(ev)}; on a bad version "
          f"{len(hit)}")
    for j, n in jobs.items():
        print(f"  runs on a bad version, {j}: {n}")
    print(f"  tables tainted: {len(taint)}")
    for t in taint:
        print(f"    {t}")
    dark = L.dark_readers(h)
    print("accounts with no lineage record, queries on a bad version:")
    for a, n in dark.items():
        print(f"  {a:<18} {n}")

    print("== 6. Three monitors on October's bridge row counts")
    print("monitor   alerts  caught  false  missed")
    for m in W.MONITORS:
        r = W.score(m)
        print(f"{m:<9} {r['alerts']:>6} {r['caught']:>7} "
              f"{r['false']:>6} {r['missed']:>7}")

    print("== 7. False alarms across many checks")
    for n, a in ((60, 0.01), (300, 0.01), (300, 0.001)):
        e, p = W.false_alarm_load(n, a)
        print(f"  {n} checks at {a:.1%}: {e:.1f} a day; "
              f"{p:.0%} of days have one")
    t, mx, nd = W.simulated_days()
    print("  300 checks at 1.0%, 30 days simulated:")
    print(f"    {t} alerts, worst day {mx}, {nd} days with one")

    print("== 8. One failure's alert storm, collapsed by lineage")
    for roots in (["po_load_links"], ["po_load_links",
                                      "carrier_estimates"]):
        a = W.storm(roots)
        print(f"  roots {', '.join(roots)}:")
        print(f"    {sum(a.values())} alerts on {len(a)} tables -> "
              f"{len(W.incidents(a))} incident(s)")

    print("== 9. The triage assistant and the authority rule")
    _, wanted = W.triage(W.storm(["po_load_links"]))
    for w in wanted:
        print(f"  {w:<26} {W.authorise(w)}")
    ok = W.authorise("propose_threshold_change", "Kasia Dziedzic")
    print(f"  propose_threshold_change, approved: {ok}")


if __name__ == "__main__":
    main()
