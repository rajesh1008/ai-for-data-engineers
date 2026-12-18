"""Chapter 52 exercises: adoption measured at four more sites.

52.1 Fernhill Dairies: one month's log read four ways.
52.2 Brackenridge Parcel: twelve reasons classified, and the order of
     the rules.
52.3 Hollin Freight: a script and a power user in the same log.
52.4 Ashby Insurance: a training week on a team of nine.

Every company, figure and reason below is synthetic and assumed
(configs/ch52.yaml). Run: python -m westbrook_kit.ch52_exercises
"""

import statistics
import textwrap

from . import adopt52 as A
from . import team51 as T


def head(n, t):
    print(f"\n======== Exercise 52.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pc(x):
    return f"{100 * x:.0f}%"


# ------------------------------------------------------------- 52.1
def fernhill():
    """Forty seats in one month: 6 never open it, 10 try it on one to
    three days, 24 use it on four days or more; the people who check
    hardest override about a fifth of what they get."""
    rows = []
    for i in range(1, 41):
        if i <= 6:
            days = 0
        elif i <= 16:
            days = 1 + i % 3
        else:
            days = 4 + i % 9
        req = days * (3 + i % 5)
        rate = 0.22 if i % 4 == 0 else 0.06
        rows.append(
            A.Row(
                "fern",
                f"f{i:02d}",
                "2029-03",
                days,
                req,
                round(req * rate),
                0.0,
            )
        )
    return rows


def ex1():
    head(1, "Fernhill Dairies, one month read four ways")
    m = A.measures(fernhill())
    for k in ("seats", "active", "regular", "kept"):
        print(f"{k:<8} {m[k]:>3}  {pc(m[k] / m['seats']):>4}")
    out(
        f"a dashboard that reports monthly active users says "
        f"{pc(m['active'] / m['seats'])}; regular use is "
        f"{pc(m['regular'] / m['seats'])} and regular use that keeps "
        f"{A.KEEP_AT:.0%} of its answers is {pc(m['kept'] / m['seats'])}"
    )


# ------------------------------------------------------------- 52.2
BRACK = (
    "the parcel counts are yesterday's",
    "it's slow because the data is stale",
    "another login on the depot PC",
    "it gave me a wrong postcode",
    "not allowed for customer complaints",
    "I prefer the old report",
    "no time during the evening sort",
    "the depot screen times out",
    "it doesn't have the returns",
    "wait of ten seconds at the counter",
    "my manager never uses it",
    "had to check the totals twice",
)


def ex2():
    head(2, "Brackenridge Parcel, twelve reasons classified")
    for text in BRACK:
        c = A.classify(text)
        out(f"{'unread' if c == A.UNREAD else c:<12} {text}", " " * 13)
    c = A.causes([("b", t) for t in BRACK])
    out(
        "counts: "
        + ", ".join(
            f"{'unread' if k == A.UNREAD else k} {v}"
            for k, v in c.items()
        )
    )
    out("unread: left for a person to read; nothing is guessed")
    out(
        "the second reason names a wait and stale data; readiness is "
        "tried first, so it counts once, as readiness"
    )


# ------------------------------------------------------------- 52.3
def hollin():
    rows = []
    for team, n in (("plan", 12), ("yard", 10), ("billing", 8)):
        for i in range(1, n + 1):
            days = 5 + (i * 7) % 11
            rows.append(
                A.Row(
                    team,
                    f"{team}-{i:02d}",
                    "2029-03",
                    days,
                    days * (3 + i % 4),
                    0,
                    0.02,
                )
            )
    rows.append(A.Row("yard", "yard-11", "2029-03", 21, 3900, 0, 0.88))
    rows.append(
        A.Row("billing", "billing-09", "2029-03", 19, 420, 0, 0.03)
    )
    return rows


def ex3():
    head(3, "Hollin Freight, a script and a power user")
    rows = hollin()
    for team in ("plan", "yard", "billing"):
        rs = [r for r in rows if r.team == team]
        tot = sum(r.requests for r in rs)
        top = max(rs, key=lambda r: r.requests)
        out(
            f"{team:<8} {tot:>5} requests; top {top.user} "
            f"{pc(top.requests / tot)}, night {pc(top.night)}"
        )
    flagged = sorted(u for u, _m in A.scripted(rows))
    out(f"flagged as a script: {', '.join(flagged)}")
    rs = [r for r in rows if r.team == "billing"]
    b9 = [r for r in rs if r.user == "billing-09"][0]
    out(
        f"billing-09 sends {pc(b9.requests / sum(r.requests for r in rs))}"
        " of billing's requests, in working hours: a heavy user, not a "
        "script, and counted"
    )


# ------------------------------------------------------------- 52.4
ASHBY_QUIET = (3, 4, 4, 3, 4, 3, 3)  # regular of 9, seven quiet months
ASHBY_AFTER = 5  # regular of 9 the month after the training week


def ex4():
    head(4, "Ashby Insurance, a training week, a team of nine")
    moves = [
        abs(b - a) / 9 for a, b in zip(ASHBY_QUIET, ASHBY_QUIET[1:])
    ]
    bar = 2 * 2 * statistics.mean(moves)
    before = ASHBY_QUIET[-1]
    change = (ASHBY_AFTER - before) / 9
    out(
        f"before {before} of 9, after {ASHBY_AFTER} of 9: a change of "
        f"{100 * change:.1f} points against a bar of {100 * bar:.1f}"
    )
    out(f"moved: {'yes' if change > bar else 'no'}")
    for k in (before, ASHBY_AFTER):
        lo, hi = T.wilson(k, 9)
        out(f"{k} of 9: 95% Wilson {lo:.3f} to {hi:.3f}")
    out(
        "the two intervals overlap almost entirely; at nine seats two "
        "people are what quiet months move"
    )


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
