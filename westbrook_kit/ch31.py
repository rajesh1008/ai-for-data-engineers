"""Chapter 31 lab: an autopsy of a nine-day stall. Two stalls of the
loads feed in a fixed history from 1 December 2027 (the four days of
Chapter 30 and a nine-day one from Monday 3 January 2028), a month of
carrier shipments, the figures served from the stale table and to whom,
the recall list built from that log, and a blameless review generated
from the same facts.

Run: python -m westbrook_kit.ch31
Sections: 1 the fixture and the controls in place; 2 the nine days, day
by day; 3 what each control would have shown; 4 what was served, and to
whom; 5 the figure that was acted on; 6 the recall list; 7 the review
record; 8 what each earlier chapter's control caught; 9 one answer in
full.
No model is called; every row and every incident is invented.
Assumptions: configs/ch31.yaml.
"""

import datetime as dt
import textwrap

from . import autopsy31 as A
from . import sqlgov as Q

F = A.F


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pct(x):
    return "-" if x is None else f"{100 * x:.1f}"


def mins(x):
    return "-" if x is None else f"{x:.0f}"


def s1():
    rule("1. the fixture and the controls in place")
    h, inc = A.history()
    out(
        f"Four nightly feeds into the warehouse for {A.DAYS} days from "
        f"{A.D0}. Two stalls of the loads feed are planted; every batch "
        "of a stall arrives on time with the usual rows and the newest "
        "event it holds is the one the last good batch held."
    )
    print(
        "incident        first day   days  breach from      hours  cause"
    )
    for x in inc:
        d = (x.end - x.start).total_seconds() / 3600
        print(
            f"loads stall     {x.start.date()}  "
            f"{(x.end.date() - x.start.date()).days + 0:>4}  "
            f"{x.start:%Y-%m-%d %H:%M}  {d:6.1f}  {A.cause(x)}"
        )
    print(
        f"\ncarriers {len(A.carriers())}, loads {len(A.shipments())} "
        f"from {A.shipments()[0]['ship_date']} to "
        f"{A.shipments()[-1]['ship_date']}"
    )
    print("\ncontrol in place on 3 January 2028       live from")
    for name, live in (
        ("job status and arrival (Chapters 13, 14)", "before December"),
        (
            "contract and five monitors on the board",
            f"{A.CONTRACT_LIVE:%d %b}",
        ),
        (
            "gate in the claims-desk assistant's path",
            f"{A.CONTRACT_LIVE:%d %b}",
        ),
        ("scorecard watermark monitor", f"{A.CONTRACT_LIVE:%d %b}"),
    ):
        print(f"  {name:<41}{live}")
    print(
        "not in place: a page route, a deputy owner, a monitor on the"
    )
    print("    extract's lag to its source, a monitor on the replica,")
    print("    a gate on the dashboard, the pack or the weekly report.")
    out(
        f"Ray Marchant, owner of loads, is on leave "
        f"{A.LEAVE[0]:%d %b} to {A.LEAVE[1]:%d %b}; flags go to a shared "
        "mailbox he reads."
    )


def s2():
    rule("2. the nine days, day by day")
    h, _ = A.history()
    b = A.board()
    print(
        "day date    status  arr  rows vs exp  lag  src  board  card  "
        "shown  true"
    )
    for n in range(1, A.STALL_DAYS + 2):
        d = A.day_n(n)
        bt = h["loads"][(d - A.D0).days]
        t9 = A.at(d, 9)
        ok = [x for x in h["loads"] if x.arrival <= t9]
        last = ok[-1]
        lvl = ("ok", "warn", "error")[b.at("loads", t9)[0]]
        t10 = A.at(d, 10)
        card = F.hours(A.table_wm(t10), t10)
        sh, tr = A.network(A.at(d, 7))
        print(
            f"{n:>3} {d:%d %b}  {bt.status:<7}"
            f"{(bt.arrival - bt.due).total_seconds() / 60:>4.0f}"
            f"  {bt.rows:>5} {bt.rows / bt.ratio:>5.0f}"
            f"  {F.hours(last.wm, t9):>3.0f}"
            f"  {F.hours(last.wm, last.source_max):>3.0f}"
            f"  {lvl:<6}{card:>5.0f}"
            f"  {pct(sh):>5} {pct(tr):>5}"
        )
    out(
        "status is the job's; arr is minutes after the due time; rows "
        "are against the median of the last four same-weekday batches; "
        "lag is hours of event-time lag at 09:00; src is the batch's "
        "watermark against the newest event at the source; card is the "
        "scorecard's lag at 10:00; shown and true are the network "
        "on-time rate at 07:00 from the table as it stood and from a "
        "table complete to that morning. Day 10 is the correct batch."
    )


def s3():
    rule("3. what each control would have shown")
    x, y = A.stall(), A.ch30_stall()
    print("control                    this stall  Chapter 30's")
    print("(minutes from the start of the breach)")
    for c in A.CONTROLS:
        print(
            f"{c:<26}{mins(A.first_flag(c, x)):>10}"
            f"{mins(A.first_flag(c, y)):>14}"
        )
    out(
        "A dash is a control that never flags inside the incident. The "
        "extract-lag monitor compares a batch with the source it read; "
        "when the replica is what stopped (Chapter 30's four days), "
        "the replica is its source and the two agree. The replica "
        "monitor flags before the breach in that case and not at all "
        "in this one."
    )


def s4():
    rule("4. what was served, and to whom")
    log = A.figure_log()
    rows = A.by_day_audience(log)
    print("             desk (S/L/B)   dashboard  pack  weekly report")
    for n in sorted(rows):
        r = rows[n]
        d = r[A.AUDIENCES[0]]
        print(
            f"day {n} {A.day_n(n):%d %b}  {d[0]:>3} {d[1]:>3} {d[2]:>3}"
            f"      {sum(r[A.AUDIENCES[1]]):>5}"
            f"     {sum(r[A.AUDIENCES[2]]):>3}   "
            f"{sum(r[A.AUDIENCES[3]]):>8}"
        )
    ung = A.served_in_breach_unlabelled(log)
    print(
        f"\nfigures from loads in nine days: {len(log)}; shown "
        f"unlabelled in breach: {len(ung)}"
    )
    for a in A.AUDIENCES:
        n = [s for s in log if s.audience == a]
        print(
            f"  {a:<31}{len(n):>3}: "
            f"{sum(1 for s in n if s.action == 'serve'):>2} served, "
            f"{sum(1 for s in n if s.action == 'label'):>2} labelled, "
            f"{sum(1 for s in n if s.action == 'block'):>2} blocked"
        )
    out(
        "S, L and B are figures served, labelled and blocked. The "
        "assistant's path has the gate; the dashboard, the pack and the "
        "report read the scorecard and have none."
    )


def s5():
    rule("5. the figure that was acted on")
    for d in A.REPORT_DAYS:
        rep = A.notices(d)
        t = A.at(d, 10)
        print(
            f"\nweekly report {d:%a %d %b}, table complete to "
            f"{A.table_wm(t):%d %b}"
        )
        print("carrier  shown  true  loads  notice  owed")
        for r in rep:
            print(
                f"{r['carrier']}  {pct(r['shown']):>5} {pct(r['true']):>5}"
                f"  {r['loads_shown']:>2}/{r['loads_true']:<2}"
                f"  {'sent' if r['sent'] else '-':>6}"
                f"  {'owed' if r['owed'] else '-':>4}"
            )
        print(
            f"notices sent {sum(r['sent'] for r in rep)}, owed "
            f"{sum(r['owed'] for r in rep)}, withheld wrongly "
            f"${A.holdback(rep):,.0f}"
        )
    out(
        f"A carrier under {A.SERVICE_LEVEL:.0%} on time in two reports "
        f"running gets a notice and {A.HOLDBACK:.0%} of the fortnight's "
        f"freight bill is withheld (an assumed {A.LOAD_MILES} miles a "
        "load at the contract rate). loads is the number in the "
        "fortnight from the table as it stood over the number from a "
        "complete one."
    )
    sh, tr = A.network(A.at(A.PACK_DAY, 8))
    out(
        f"The Monday pack gave the network on-time rate as {pct(sh)}% "
        f"against {pct(tr)}% from a complete table."
    )


def s6():
    rule("6. the recall list")
    rl = A.recall_list()
    print(
        "shown at          audience         age h  shown  true  acted on"
    )
    for s in rl:
        a = {
            A.AUDIENCES[1]: "dashboard",
            A.AUDIENCES[2]: "executive pack",
            A.AUDIENCES[3]: "weekly report",
        }[s.audience]
        sh = "-" if s.shown is None else pct(s.shown)
        tr = "-" if s.true is None else pct(s.true)
        print(
            f"{s.t:%a %d %b %H:%M}  {a:<15}{s.age_h:>6.0f} "
            f"{sh:>6} {tr:>5}  {'yes' if s.acted_on else '':<3}"
        )
    print(
        f"{len(rl)} figures to correct; oldest table "
        f"{max(s.age_h for s in rl):.0f} hours; "
        f"{sum(s.acted_on for s in rl)} acted on"
    )
    dl = A.desk_list()
    print()
    out(
        f"Chapter 30's open item, from the assistant's log: {len(dl)} "
        f"figures read loads between {A.ch30_stall().start:%d %b %H:%M} "
        f"and {A.ch30_stall().end:%d %b %H:%M}, the oldest table "
        f"{max(x[2] for x in dl):.0f} hours old."
    )
    out(
        "The list is a query over the log of figures served: audience, "
        "time and the age of the table when it was shown, for every "
        "figure not labelled while its table was in breach."
    )


def s7():
    rule("7. the review record")
    r = A.review()
    print("Facts")
    for f in r.facts:
        out("  - " + f, "    ")
    print("Contributing factors")
    for f in r.factors:
        out("  - " + f, "    ")
    print("What went well")
    for f in r.went_well:
        out("  - " + f, "    ")
    print("Actions")
    for a in r.actions:
        out(f"  - {a.what} ({a.owner}, {a.due:%d %b %Y})", "    ")
        out(f"      measure: {a.measure}", "        ")
        assert not A.action_problems(a)


def s8():
    rule("8. what each earlier chapter's control caught")
    x = A.stall()
    log = A.figure_log()
    g = A.figure_log(gate_reports=True)
    rows = (
        ("13 job status", "job status"),
        ("13 arrival deadline", "arrival"),
        ("14 volume band", "volume"),
        ("14 null rate", "nulls"),
        ("30 event-time lag", "event-time lag"),
        ("30 scorecard lag", "scorecard lag"),
        ("31 extract lag", "extract lag to source"),
        ("31 replica lag", "replica lag"),
    )
    print("control               first flag (min)  sees the stall")
    for name, c in rows:
        m = A.first_flag(c, x)
        print(
            f"{name:<22}{mins(m):>10}        "
            f"{'yes' if m is not None else 'no'}"
        )
    print("\nfigures shown unlabelled while loads was in breach")
    print(
        f"  as it happened (gate on the assistant only)   "
        f"{len(A.served_in_breach_unlabelled(log)):>3}"
    )
    print(
        f"  gate on every path that reads the scorecard    "
        f"{len(A.served_in_breach_unlabelled(g)):>3}"
    )
    print(
        f"  gate that reads only the scorecard's own flag  "
        f"{len(A.unlabelled_if_scorecard_only(log)):>3}"
    )
    out(
        "Chapter 29's result checks read the answer and not the table's "
        "age; Chapter 30 showed they raise nothing on a stale count, and "
        "section 9 shows the same here."
    )


def s9():
    rule("9. one answer in full")
    D = Q.make_data()
    b = A.board()
    sql = Q.compile_metric(
        "claim_count", carrier="CAR-001", **Q.window("September")
    )
    out(
        "Question: how many claims did Westfield Trucking have in September?"
    )
    out(f"SQL: {sql}")
    for label, t in (
        ("last clean morning", A.at(dt.date(2028, 1, 2), 9)),
        ("stall, first morning", dt.datetime(2028, 1, 3, 9, 8)),
        ("stall, ninth morning", A.at(A.day_n(9), 9)),
    ):
        s = Q.Session(Q.build_db(D), "ops_analyst")
        a = F.answer(sql, s, b, t)
        s.close()
        print(f"\n[{label}, {F.stamp(t)}] action: {a['action']}")
        g = a["gate"]
        out(f"  tables read: {', '.join(g['tables'])}")
        if g["breaches"]:
            out(f"  {F.label_text(g)}")
        if a["rows"] is not None:
            out(
                f"  figure: {a['rows'][0][0]}; result flags: {len(a['flags'])}"
            )
        else:
            out("  figure: none shown")


def main():
    for f in (s1, s2, s3, s4, s5, s6, s7, s8, s9):
        f()


if __name__ == "__main__":
    main()
