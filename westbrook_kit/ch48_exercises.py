"""Chapter 48 exercises: ready, done and accepted at three other sites,
and a hand-over audit at Westbrook.

48.1 Saltmarsh Freight: a three-week pilot of a hosted mailbox
     assistant; which of six items are ready, and what done means.
48.2 Harrow & Pike: nine deliveries and a deemed-acceptance clause;
     the shortest review window that accepts no failing work.
48.3 A components maker: three runtimes on 80 held-out questions;
     ranking by raw accuracy and by lower bound.
48.4 Westbrook: a vendor's hand-over pack audited, and the days to
     the first change nobody from the vendor touched.

Every company, figure and date is synthetic and assumed
(configs/ch48.yaml).
Run: python -m westbrook_kit.ch48_exercises
"""

import datetime as dt
import textwrap

from . import sprint48 as S


def head(n, t):
    print(f"\n======== Exercise 48.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


# ------------------------------------------------------------- 48.1
SALT = ("the analyst", "the owner")
HOME = "Saltmarsh's shared drive"
SALT_ITEMS = (
    S.Item(
        "A",
        "the twelve templates render with real data",
        "the analyst",
        "t_templates",
        "the twelve templates",
        (),
        3,
        HOME,
        True,
        25,
    ),
    S.Item(
        "B",
        "the assistant never replies to a customer unseen",
        "the owner",
        "t_review",
        "ten test mails",
        ("N-send",),
        2,
        HOME,
        True,
        25,
    ),
    S.Item(
        "C",
        "the assistant is faster",
        "the analyst",
        "",
        "",
        (),
        2,
        HOME,
        True,
        0,
    ),
    S.Item(
        "D",
        "the vendor builds the dashboard in its console",
        "the owner",
        "t_dash",
        "the weekly counts",
        (),
        2,
        "vendor console",
        True,
        0,
    ),
    S.Item(
        "E",
        "export of all sent drafts, in CSV",
        "the vendor's lead",
        "t_export",
        "last month's drafts",
        (),
        2,
        HOME,
        True,
        25,
    ),
    S.Item(
        "F",
        "the carrier address book is cleaned",
        "the analyst",
        "t_book",
        "the old address book",
        (),
        3,
        HOME,
        False,
        25,
    ),
)


def ex1():
    head(1, "Saltmarsh Freight: which pilot items are ready")
    n = 0
    for it in SALT_ITEMS:
        ck = S.ready_checks(it, SALT, HOME)
        ok = all(ck)
        n += ok
        why = [S.READY_CHECKS[i] for i, c in enumerate(ck) if not c]
        mark = "ready" if ok else "NOT ready"
        print(
            f"  {it.sid}  {''.join('x' if c else '.' for c in ck)}  {mark}"
        )
        if why:
            out("       fails: " + "; ".join(why), "         ")
    print(f"ready {n} of {len(SALT_ITEMS)}")
    w = sum(
        it.weight
        for it in SALT_ITEMS
        if all(S.ready_checks(it, SALT, HOME))
    )
    print(f"fee weight in ready items: {w} of 100")


# ------------------------------------------------------------- 48.2
# (delivery, passes its test, business days to a verdict), assumed
HARROW = (
    ("D1", True, 2),
    ("D2", False, 3),
    ("D3", True, 1),
    ("D4", False, 8),
    ("D5", True, 4),
    ("D6", False, 6),
    ("D7", True, 9),
    ("D8", True, 2),
    ("D9", False, 5),
)


def window_hits(limit, rows=HARROW):
    late = [r for r in rows if r[2] > limit]
    return len(late), sum(not r[1] for r in late)


def ex2():
    head(2, "Harrow & Pike: a deemed-acceptance window")
    print("window  late  late and failing")
    first = None
    for lim in range(3, 11):
        late, bad = window_hits(lim)
        print(f"  {lim:>3}   {late:>4}  {bad:>4}")
        if bad == 0 and first is None:
            first = lim
    print(f"shortest window that accepts no failing delivery: {first}")
    waits = [r[2] for r in HARROW]
    print(
        f"longest wait {max(waits)} business days; deliveries "
        f"{len(HARROW)}, failing {sum(not r[1] for r in HARROW)}"
    )
    out(
        "with silence never accepting, a window decides only when the "
        "vendor may escalate"
    )


# ------------------------------------------------------------- 48.3
N_HELD = 80
TARGET3 = 0.80
RUNTIMES = (("R1", 74), ("R2", 72), ("R3", 66))


def ex3():
    head(3, "a components maker: three runtimes, 80 held out")
    print(f"target lower bound {TARGET3}, one-sided {S.CONFIDENCE:.0%}")
    for name, k in RUNTIMES:
        lb = S.lower_bound(k, N_HELD)
        v = "qualifies" if lb >= TARGET3 else "does not qualify"
        print(
            f"  {name}  {k} of {N_HELD}  rate {k / N_HELD:.3f}  "
            f"bound {lb:.3f}  {v}"
        )
    for rate in (0.90, 0.95):
        n = next(
            n
            for n in range(20, 400)
            if S.lower_bound(round(rate * n), n) >= TARGET3
        )
        print(
            f"a true pass rate of {rate:.2f} first clears the bound at "
            f"about {n} questions"
        )
    print(
        "raw accuracy ranks R1 first; only the bound says who may ship"
    )


# ------------------------------------------------------------- 48.4
OFFERED = (
    ("definition files", 24, "open"),
    ("manifest and its digest", 1, "open"),
    ("token map", 5, "console"),
    ("register extract", 4, "open"),
    ("acceptance suite and results", 8, "none"),
    ("replay results", 2, "open"),
    ("runbook", 3, "open"),
    ("vendor configuration", 1, "export"),
    ("components and licences", 1, "open"),
)
HANDOVER = "2028-10-25"
# (date, who made the change, vendor contact), assumed
CHANGES = (
    ("2028-11-02", "Westbrook", True),
    ("2028-11-09", "Westbrook", True),
    ("2028-11-16", "Westbrook", False),
    ("2028-11-23", "Westbrook", False),
)


def first_unaided(changes=CHANGES, on=HANDOVER):
    for d, who, contact in changes:
        if who == "Westbrook" and not contact:
            return (
                dt.date.fromisoformat(d) - dt.date.fromisoformat(on)
            ).days
    return None


def ex4():
    head(4, "a hand-over pack, audited")
    bad = [(n, f) for n, _, f in OFFERED if f not in ("open", "export")]
    for n, f in bad:
        print(f"  not readable without the vendor: {n} ({f})")
    print(f"artefacts in the pack: {len(OFFERED)} of {len(S.PACK)}")
    print(f"complete: {S.pack_complete(OFFERED)}")
    print(
        "drill with this runbook: "
        + S.t_pack(dict(runbook=S.RUNBOOK_V1))[1]
    )
    d = first_unaided()
    print(f"days to the first change with no vendor contact: {d}")
    print(
        "verdict: return the pack; accept nothing until it is complete"
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
