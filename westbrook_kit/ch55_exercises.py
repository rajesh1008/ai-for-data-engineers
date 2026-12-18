"""Chapter 55 exercises: the figure page and the board pack at other
firms and in other sectors. All four firms are synthetic and every
number is assumed (configs/ch55.yaml); seed 551 for the only hashes.

Run: python -m westbrook_kit.ch55_exercises
"""

import datetime as dt
import hashlib
import textwrap

from . import board55 as B

SEED = 551


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def _u(*parts):
    h = hashlib.sha256(
        ":".join(str(x) for x in (SEED,) + parts).encode()
    ).hexdigest()
    return int(h[:8], 16) / 2**32


# --------------------------------------------- 55.1 Harrow & Pike
HP_TOL = 25_000  # Finance's daily tolerance, dollars
HP_TABLES = (
    "rev_orders",
    "rev_payments",
    "rev_fulfilled",
    "rev_ledger",
)
HP_DAYS = [f"2029-06-{d:02d}" for d in range(24, 31)]
HP_BIAS = {  # assumed daily bias and spread of each table, dollars
    "rev_orders": (180_000, 60_000),
    "rev_payments": (-40_000, 30_000),
    "rev_fulfilled": (22_000, 15_000),
    "rev_ledger": (0, 6_000),
}


def hp_diffs():
    out_ = {}
    for t in HP_TABLES:
        b, s = HP_BIAS[t]
        out_[t] = [
            round(b + (2 * _u("hp", t, d) - 1) * s) for d in HP_DAYS
        ]
    return out_


def hp_pass():
    return {
        t: sum(1 for x in v if abs(x) <= HP_TOL)
        for t, v in hp_diffs().items()
    }


def ex1():
    rule("Exercise 55.1: Harrow & Pike, four revenue tables and one")
    print("   figure (verified: computed; differences assumed)")
    d = hp_diffs()
    print(
        "table           " + " ".join(x[-2:] for x in HP_DAYS) + "  ok"
    )
    for t in HP_TABLES:
        cells = " ".join(
            "ok" if abs(x) <= HP_TOL else "--" for x in d[t]
        )
        print(f"{t:<15} {cells}  {hp_pass()[t]}/7")
    for t in HP_TABLES:
        worst = max(d[t], key=abs)
        print(f"  {t:<15} worst day ${worst:>+9,}")
    ok = [t for t, n in hp_pass().items() if n == len(HP_DAYS)]
    out(
        f"within ${HP_TOL:,} on all 7 days: {', '.join(ok) or 'none'}; "
        "the figure page names it and lists the other three as not "
        "for reporting"
    )


# ------------------------------------------ 55.2 Saltmarsh Freight
SM_CUTOFF = dt.datetime(2029, 6, 30, 23, 59)
SM_INPUTS = (  # input, owner, last saved
    ("bookings export", "analyst", "2029-07-01T08:10"),
    ("rate card", "operations manager", "2029-04-03T09:00"),
    ("fuel surcharge sheet", "operations manager", "2029-06-27T16:45"),
    ("driver PODs folder", "analyst", "2029-07-01T08:30"),
)
SM_WEEKLY = {"fuel surcharge sheet"}  # must be saved after the cut-off


def sm_check():
    rows = []
    for name, owner, t in SM_INPUTS:
        if name in SM_WEEKLY:
            ok = t > SM_CUTOFF.isoformat()
        else:
            ok = True
        rows.append((name, owner, t, ok))
    return rows


def ex2():
    rule("Exercise 55.2: Saltmarsh Freight, one analyst's figure page")
    print("   (verified: computed; inputs assumed)")
    for name, owner, t, ok in sm_check():
        print(
            f"  {name:<22} {owner:<19} {t}  {'ok' if ok else 'STALE'}"
        )
    bad = [r[0] for r in sm_check() if not r[3]]
    out(
        f"page lines: 4 inputs, 2 owners, {len(bad)} stale "
        f"({', '.join(bad)}); the quarter's figure waits for the "
        "sheet or goes out with the stale line printed beside it"
    )
    out(
        "rate card saved 2029-04-03: static, checked against the signed "
        "card, not against the cut-off"
    )


# ---------------------------------- 55.3 Calder Mutual (a lender)
CM_DUE = dt.datetime(2029, 7, 3, 9, 0)  # report due: T+1 09:00
CM_FIGURES = (  # figure, inputs with their landing times
    ("credit exposure", ("loans", "collateral")),
    ("large exposures", ("loans", "counterparties")),
    ("liquidity buffer", ("treasury", "market prices")),
    ("arrears", ("loans", "collections")),
    ("provision", ("loans", "collateral", "model run")),
    ("concentration", ("counterparties", "loans")),
)
CM_LANDED = {
    "loans": "2029-07-03T05:40",
    "collateral": "2029-07-03T10:20",
    "counterparties": "2029-07-03T06:05",
    "treasury": "2029-07-03T04:15",
    "market prices": "2029-07-03T07:50",
    "collections": "2029-07-03T08:55",
    "model run": "2029-07-03T11:30",
}


def cm_status():
    rows = []
    for f, ins in CM_FIGURES:
        late = [i for i in ins if CM_LANDED[i] > CM_DUE.isoformat()]
        rows.append((f, late))
    return rows


def ex3():
    rule("Exercise 55.3: Calder Mutual, a board risk report due at")
    print("   09:00 (verified: computed; times assumed)")
    for f, late in cm_status():
        s = "on time" if not late else "late: " + ", ".join(late)
        print(f"  {f:<17} {s}")
    n = sum(1 for _f, late in cm_status() if late)
    out(
        f"{n} of 6 figures depend on an input that landed after 09:00. "
        f"Serve-and-footnote sends {n} figures in breach; withhold sends "
        f"{6 - n} figures and {n} lines saying why; neither may send a "
        "late figure without its state"
    )


# ---------------------------------- 55.4 Penrose Cloud (a SaaS firm)
PC_CLAIMS = (  # arc, benefit line, ticket ids of the hours counted
    ("support assistant", 1_200, tuple(range(1000, 1240))),
    ("billing automation", 900, tuple(range(1180, 1360))),
    ("sales notes", 400, tuple(range(2000, 2080))),
)
PC_HOURS_PER_TICKET = 5


def pc_overlap():
    seen, dup = {}, set()
    for arc, _h, ids in PC_CLAIMS:
        for i in ids:
            if i in seen and seen[i] != arc:
                dup.add(i)
            seen.setdefault(i, arc)
    return dup


def ex4():
    rule("Exercise 55.4: Penrose Cloud, a benefit counted twice")
    print("   (verified: computed; claims assumed)")
    total = sum(h for _a, h, _i in PC_CLAIMS)
    for arc, h, ids in PC_CLAIMS:
        print(f"  {arc:<19} {h:>6,} hours  {len(ids)} tickets")
    dup = pc_overlap()
    fixed = total - len(dup) * PC_HOURS_PER_TICKET
    out(
        f"claimed {total:,} hours; {len(dup)} tickets appear in two arcs "
        f"({min(dup)} to {max(dup)}); reconciled {fixed:,} hours"
    )
    lines = B.pack(3)
    lines.append(
        dict(
            page=5,
            label="hours saved, all arcs",
            value=f"{total:,}",
            claim="Assumed",
            gate=None,
            owner="finance",
            baseline=None,
            data=False,
        )
    )
    bad = B.check_pack(lines)
    out(f"the pack checker on the unreconciled line: {'; '.join(bad)}")
    out(
        "the checker sees the missing baseline, not the double count; "
        "the overlap test is the reconciliation the checker cannot do"
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
