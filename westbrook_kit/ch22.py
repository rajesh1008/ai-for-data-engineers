"""Chapter 22 lab: migrating the ETL estate.

Run: python -m westbrook_kit.ch22
Sections: 1 the estate and its triage; 2 a month of inputs and the
conditions each capture holds; 3 twelve jobs and their translations;
4 what each check finds; 5 coverage of the seven-night capture;
6 what the differences were worth in a month; 7 J09 translated again,
bug for bug.
No model is called. The translations are fixtures written for the
book; the legacy jobs stand in for the legacy tool's engine; SQLite
stands in for the lakehouse. Assumptions: configs/ch22.yaml.
"""
import datetime as dt
import textwrap
from collections import Counter

from . import migrate as M


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


def mark(v):
    return "same" if v else "DIFF"


def data():
    d, p = M.make_month(), M.probe_set()
    return d, p, M.connect(d), M.connect(p)


def estate_summary(jobs):
    tri = Counter(M.triage(j) for j in jobs)
    old = [j for j in jobs if j["changed"] < 2021]
    return tri, old


def magnitudes(d, db):
    res = {}
    o, n = M.run_capture("J02", d, "the month", db)
    res["J02"] = sum(1 for k in o if k in n and n[k][0] is None
                     and o[k][0] is not None)
    o, n = M.run_capture("J03", d, "the month", db)
    res["J03"] = sum(v[0] for k, v in n.items() if k[1] == "UNKNOWN")
    o, n = M.run_capture("J04", d, "the month", db)
    res["J04"] = sum(v[0] for v in o.values()) - \
        sum(v[0] for v in n.values())
    o, n = M.run_capture("J05", d, "the month", db)
    gaps = [o[k][0] - n[k][0] for k in o if o[k] != n[k]]
    res["J05"] = (len(gaps), len(o), max(gaps))
    o, n = M.run_capture("J06", d, "the month", db)
    res["J06"] = (sum(1 for k in o if o[k] != n[k]),
                  sum(n[k][0] - o[k][0] for k in o))
    o, n = M.run_capture("J07", d, "the month", db)
    res["J07"] = sum(o[k][0] - n[k][0] for k in o if o[k] != n[k])
    o, n = M.run_capture("J08", d, "the month", db)
    last = d["nights"][-1]
    res["J08"] = sorted((k[1], n[k][0] - o[k][0]) for k in o
                        if k[0] == last and o[k] != n[k])
    o, n = M.run_capture("J09", d, "the month", db)
    res["J09"] = (sum(v[0] for v in o.values()),
                  sum(v[0] for v in n.values()),
                  sum(v[1] for v in o.values()))
    return res


def money(mills):
    return f"${mills / 1000:,.2f}"


def main():
    d, p, db, dbp = data()

    rule("1 the estate and its triage")
    jobs = M.make_estate()
    tri, old = estate_summary(jobs)
    kinds = Counter(j["kind"] for j in jobs)
    print(f"jobs {len(jobs):,}: " + ", ".join(
        f"{k} {kinds[k]:,}" for k in M.KINDS))
    for t in ("retire", "rules", "translate", "rewrite"):
        paid = sum(1 for j in jobs if M.triage(j) == t and j["paid"])
        print(f"  {t:10} {tri[t]:>5,}   feeds a paid figure {paid:>4}")
    live = [j for j in old if j["readers"]]
    kinds = Counter(M.triage(j) for j in live)
    out(f"untouched since before 2021: {len(old)}; no reader in 90 "
        f"days {len(old) - len(live)}; still read {len(live)} ("
        + ", ".join(f"{k} {v}" for k, v in sorted(kinds.items()))
        + ")")
    left = len(jobs) - tri["retire"]
    weeks = (dt.date(2027, 12, 31) - dt.date(2027, 4, 5)).days // 7
    out(f"to move before the renewal: {left:,} jobs in {weeks} weeks "
        f"from 5 April 2027, {left / weeks:.0f} a week")

    rule("2 a month of inputs and what each capture holds")
    print(f"March 2027: {len(d['nights'])} nights, "
          f"{len(d['moves']):,} moves, {len(d['credits'])} credit "
          f"notes on {d['nights'][-1]}")
    every = set(M.CONDITIONS) | {"month end with credits"}
    for name, nights in M.CAPTURES.items():
        got = M.conditions_in(d, nights)
        out(f"{name} ({len(nights)}): {len(got)} of {len(every)}; "
            f"absent: " + (", ".join(sorted(every - got)) or "none"))
    got = M.conditions_in(p, p["nights"])
    out(f"probes ({len(p['moves'])} rows, 4 nights): {len(got)} of "
        f"{len(every)}; absent: " + (", ".join(sorted(every - got))
                                     or "none"))

    rule("3 twelve legacy jobs and their translations")
    for j, (name, cols, planted) in M.JOBS.items():
        print(f"  {j} {name:26} {planted or 'control'}")

    rule("4 what each check finds (same = matches the legacy job)")
    res = {j: M.ladder(j, d, p, db, dbp) for j in M.JOBS}
    for c in M.CHECKS:
        bad = [j for j in M.JOBS if not res[j][c]]
        defects = [j for j in bad if M.JOBS[j][2] and j != "J09"]
        out(f"{c}: differences in {len(bad)} jobs; planted defects "
            f"found {len(defects)} of 7" + (
                f" ({', '.join(bad)})" if bad else ""))
    print("first check to find a difference:")
    for j, (name, cols, planted) in M.JOBS.items():
        first = next((c for c in M.CHECKS if not res[j][c]), None)
        if planted:
            print(f"  {j} {planted:22} {first}")
    ctrl = [j for j in M.JOBS if not M.JOBS[j][2]]
    print(f"controls matching on every check: "
          f"{sum(all(res[j].values()) for j in ctrl)} of {len(ctrl)}")

    rule("5 coverage of the seven-night capture, job by job")
    present = M.conditions_in(d, M.CAPTURES["seven nights"])
    for j in M.JOBS:
        cov, miss = M.coverage(j, present)
        if cov or miss:
            out(f"  {j} covered: {', '.join(cov) or 'none'}; missing: "
                f"{', '.join(miss) or 'none'}")
    none = [j for j in M.JOBS if not M.needs(j)]
    out(f"  no listed condition in their inputs: {', '.join(none)}")

    rule("6 what the differences were worth in March")
    g = magnitudes(d, db)
    out(f"J02 customer-nights whose first scan shows no time: "
        f"{g['J02']}")
    out(f"J03 Gary pallets reported under UNKNOWN: {g['J03']:,}")
    out(f"J04 moves with no PO left out of the count: {g['J04']}")
    n, tot, worst = g["J05"]
    out(f"J05 site-nights with fill understated: {n} of {tot}, by up "
        f"to {worst / 10:.1f} points")
    n, c = g["J06"]
    out(f"J06 moves billed one cent more: {n}; total ${c / 100:.2f}")
    out(f"J07 weekend pallets missing from rebuilt nights: "
        f"{g['J07']:,}")
    out("J08 balances on 31 March, translation minus legacy: " +
        "; ".join(f"{c} {money(v)}" for c, v in g["J08"]))
    a, b, tot = g["J09"]
    out(f"J09 moves on time: legacy {a:,} of {tot:,} "
        f"({100 * a / tot:.1f}%), translation {b:,} "
        f"({100 * b / tot:.1f}%)")

    rule("7 J09 translated again, bug for bug")
    for name in M.CAPTURES:
        o, n = M.run_capture("J09", d, name, db, M.J09_BUG_FOR_BUG)
        dd = M.diff(o, n)
        print(f"  {name:13} keys differing "
              f"{sum(len(v) for v in dd.values())}")
    o, n = M.replay("J09", p, p["nights"], None, dbp, M.J09_BUG_FOR_BUG)
    print(f"  {'probes':13} keys differing "
          f"{sum(len(v) for v in M.diff(o, n).values())}")


if __name__ == "__main__":
    main()
