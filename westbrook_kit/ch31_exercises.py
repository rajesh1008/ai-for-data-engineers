"""Chapter 31 worked exercises.

Run: python -m westbrook_kit.ch31_exercises
31.1 how the error in a figure grows with the age of its table; 31.2
what the response route does to the figures served and the notices
sent; 31.3 the correction note for the notices that went; 31.4 which
review actions are fit to be written down. No model is called; every
row and every incident is invented (configs/ch31.yaml)."""

import datetime as dt
import textwrap

from . import autopsy31 as A

F = A.F


def head(t):
    print(f"\n{'=' * 8} {t}")


def para(s):
    print(textwrap.fill(s, 72))


def ex1():
    head("Exercise 31.1: how fast does the error grow?")
    t = A.at(A.REPORT_DAYS[1], 10)
    d = t.date()
    print(
        f"{'age (days)':>11}{'network':>9}{'error':>8}"
        f"{'under 85%':>11}{'loads seen':>12}"
    )
    rows = A.shipments()
    for age in (0, 1, 2, 3, 5, 7, 9, 12):
        wm = F.midnight(d - dt.timedelta(days=age))
        sh, tr = A.network(t, wm=wm)
        under = sum(
            1
            for c in A.carriers()
            if (A.figure(c["carrier_id"], t, wm=wm)[0][0] or 0)
            < A.SERVICE_LEVEL
        )
        seen = len(A.warehouse_view(rows, wm))
        print(
            f"{age:>11}{sh * 100:>8.1f}%{(tr - sh) * 100:>7.1f}"
            f"{under:>11}{seen:>12}"
        )
    para(
        "The 14-day on-time figure for Tuesday 11 January, read from a "
        "table complete to a morning that many days before. error is "
        "the points by which the figure is too low against a complete "
        "table; under 85% is the carriers shown under the service "
        "level; loads seen is how many loads the table holds. A table "
        "two days old is already nine points low."
    )


def ex2():
    head("Exercise 31.2: the response route")
    x = A.stall()
    print(
        f"{'route':<36}{'fixed':>7}{'unlabelled':>11}{'notices':>8}"
        f"{'gated':>7}"
    )
    routes = (
        ("found by a carrier (as it was)", None),
        ("mailbox, deputy reads at 09:00", A.at(A.day_n(1), 9)),
        ("mailbox, deputy reads Tue 09:00", A.at(A.day_n(2), 9)),
        ("page at the warning, 30-min reply", A.at(A.day_n(1), 7)),
        ("page from the extract-lag monitor", A.at(A.day_n(1), 3, 30)),
    )
    for name, fix in routes:
        end = x.end if fix is None else None
        fix = fix or A.at(A.day_n(9), 15)
        r = A.route_outcome(fix, end)
        g = A.route_outcome(fix, end, True)
        print(
            f"{name:<36}{r['end']:%d %b}{r['unlabelled']:>11}"
            f"{r['notices']:>8}{g['unlabelled']:>7}"
        )
    para(
        "fixed is the day the correct batch lands, at 03:00 after the "
        "fix (02:42 on 12 January as it happened); unlabelled is "
        "figures shown without a label from the stale table before it; "
        "gated is the same count with the gate on every path. "
        "Every route that acts on the first day still shows the 07:00 "
        "dashboard of 3 January, which is stale before anyone could "
        "have fixed it; only a gate on the dashboard removes that."
    )


def ex3():
    head("Exercise 31.3: the correction note")
    rep = A.notices(A.REPORT_DAYS[1])
    sent = [r for r in rep if r["sent"]]
    for r in sent:
        para(A.correction_note(r))
    wrong = [r for r in sent if not r["owed"]]
    print(
        f"\n{len(sent)} notices, {len(wrong)} not owed; withheld "
        f"wrongly ${A.holdback(rep):,.0f}"
    )
    para(
        "Each line gives the scale (points), the nature (a report from "
        "a table nine days old), the cause (nine days is the stall) and "
        "the impact (the withholding). The one carrier that is under "
        "the level on correct figures keeps its notice and is told so."
    )


def ex4():
    head("Exercise 31.4: actions fit to be written down")
    cands = [
        A.Action("improve monitoring", "", None, ""),
        A.Action(
            "review the alert thresholds",
            "Tomás Reyes",
            dt.date(2028, 2, 11),
            "",
        ),
        A.Action(
            "page the owner and a deputy on every error",
            "Erik Lundgren",
            None,
            "drill: 30 minutes",
        ),
        A.Action(
            "put the dashboard behind the gate",
            "Kasia Dziedzic",
            dt.date(2028, 2, 18),
            "unlabelled figures in breach read 0",
        ),
    ]
    for a in cands:
        p = A.action_problems(a)
        print(f"{'fit' if not p else 'not fit':<8}{a.what}")
        if p:
            print(f"        {', '.join(p)}")
    r = A.review()
    bad = sum(1 for a in r.actions if A.action_problems(a))
    print(f"\nthe review's own {len(r.actions)} actions: {bad} not fit")
    para(
        "An action is fit to be written down when it names an owner, a "
        "date and a measure that a drill or a replay can read."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
