"""Chapter 43 exercises, worked.

Run: python -m westbrook_kit.ch43_exercises
43.1 a provider brings a retirement forward: when the route fails the
gate and how long the release path takes; 43.2 a cache that expires
in the middle of a replay; 43.3 Saltmarsh Freight: a missed nightly
file at a carrier with one analyst; 43.4 Harrow & Pike: stock lookups
from a streamed table whose consumer falls behind; 43.5 how often the
reconcile runs, and what a suspect catalogue costs at each cadence.
Nothing is called. Westbrook figures are read from incident43 and the
modules under it; Saltmarsh and Harrow & Pike figures are assumed in
configs/ch43.yaml.
"""

import datetime as dt
import math
import textwrap

from . import agenteval35 as G
from . import cost42 as C
from . import incident43 as I
from . import release40 as R
from . import surface41 as V


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def workdays(a, b):
    """Working days from a (exclusive) to b (inclusive)."""
    n, d = 0, a
    while d < b:
        d += dt.timedelta(days=1)
        n += d.weekday() < 5
    return n


def add_workdays(a, n):
    d = a
    while n:
        d += dt.timedelta(days=1)
        n -= d.weekday() < 5
    return d


NOTICE2 = dt.date(2028, 8, 1)  # Tuesday: the second notice (assumed)
NEW_RETIRE = dt.date(2028, 10, 31)  # model a, brought forward (assumed)
SHADOW_DAYS = 20  # Chapter 38's four weeks
CANARY_DAYS = sum(s[2] for s in R.STAGES)  # Chapter 40's stages


def ex1():
    rule("Exercise 43.1: a retirement brought forward")
    m = "claims-model-a@2028-02"
    old = V.iso(V.RETIRES[m])
    margin = dt.timedelta(days=V.RETIRE_MARGIN)
    print(f"route claims-model -> {m}; margin {V.RETIRE_MARGIN} days")
    print(
        f"{'calendar':<14}{'retires':>12}{'fails gate':>12}"
        f"{'days left':>11}"
    )
    for name, r in (
        ("first notice", old),
        ("second notice", NEW_RETIRE),
    ):
        print(
            f"{name:<14}{str(r):>12}{str(r - margin):>12}"
            f"{(r - NOTICE2).days:>11}"
        )
    fails = NEW_RETIRE - margin
    have = workdays(NOTICE2, fails - dt.timedelta(days=1))
    need = SHADOW_DAYS + CANARY_DAYS
    done = add_workdays(NOTICE2, need)
    off = workdays(fails - dt.timedelta(days=1), done)
    print(f"working days from the notice to the failing date: {have}")
    print(
        f"a move to another model: shadow {SHADOW_DAYS} + canary "
        f"{CANARY_DAYS} = {need} working days"
    )
    print(f"earliest the move completes, starting the next day: {done}")
    print(f"working days the route would sit at L3 (off): {off}")
    out(
        "the policy sends the route to off on the failing date whatever "
        "the release plan says; the choices are to start the move the "
        "day the notice lands, to shorten a stage by a ruling on the "
        "register, or to plan for the manual path."
    )


def ex2():
    rule(
        "Exercise 43.2: a cache that expires in the middle of a replay"
    )
    r = I.recovery()
    n = r["exposed"]
    prefix = C.SYSTEM_TOKENS + C.V8_ADD
    print(
        f"{n} replayed runs; prefix {prefix} tokens (prompt v8); "
        "minimum 1,024"
    )
    print(f"{'gap (min)':<11}{'5-min entry':>12}{'60-min entry':>14}")
    for gap in (0.5, 4, 6, 16, 75):
        ts = [gap * i for i in range(n)]
        a = C.prefix_multiplier(ts, 5, prefix)
        b = C.prefix_multiplier(ts, 60, prefix)
        print(f"{gap:<11}{a:>12.3f}{b:>14.3f}")
    ts = [6 * i for i in range(n)]
    print(
        "with today's prefix of "
        f"{C.SYSTEM_TOKENS} tokens: "
        f"{C.prefix_multiplier(ts, 5, C.SYSTEM_TOKENS):.3f} at any gap"
    )
    out(
        "the multiple is of the uncached price of the prefix; above 1 "
        "the cache costs more than having none. A replay paced to "
        "spare the warehouse can be paced past the cache's lifetime."
    )


SM_ASKS = 12  # questions a day to Saltmarsh's assistant (assumed)
SM_ANALYST_MIN = 6.0  # minutes the analyst takes to answer one
SM_TAU_H = 30.0  # hours between changes of a shipment's status


def ex3():
    rule("Exercise 43.3: Saltmarsh Freight, a missed nightly file")
    print(
        f"{SM_ASKS} questions a day, 09:00 to 17:00; nightly file "
        "lands 05:30"
    )
    print("Friday's file does not land; Thursday's is used all Friday")
    ages = [24 + 3.5 + 8 * i / (SM_ASKS - 1) for i in range(SM_ASKS)]
    changed = sum(
        G.u(I.SEED, "saltmarsh", i) < 1 - math.exp(-a / SM_TAU_H)
        for i, a in enumerate(ages)
    )
    print(
        f"age of the data at the answers: {ages[0]:.1f} to "
        f"{ages[-1]:.1f} hours"
    )
    print(f"answers whose shipment had changed status: {changed}")
    print(f"{'design':<34}{'wrong':>6}{'labelled':>9}{'minutes':>8}")
    for name, w, lab, mins in (
        ("no check", changed, 0, 0),
        ("check at 06:00, answers labelled", 0, SM_ASKS, 0),
        (
            "check at 06:00, assistant off",
            0,
            0,
            SM_ASKS * SM_ANALYST_MIN,
        ),
    ):
        print(f"{name:<34}{w:>6}{lab:>9}{mins:>8.0f}")
    out(
        "with one analyst there is no review desk to send asks to, so "
        "the ladder has two useful rungs: answer with the data's age "
        "stated, or switch off and answer by hand."
    )


HP_LOOKUPS = 2000  # stock lookups a day by Pantry (assumed)
HP_OPEN = (7 * 60, 21 * 60)
HP_BUDGET_S = 60
HP_SPIKE = (11 * 60, 11 * 60 + 20, 600)  # start, end, peak lag (s)
HP_CHANGE_S = 900.0  # seconds between stock changes of an item


def hp_lag(i, m):
    base = 2 + 18 * G.u(I.SEED, "hp-lag", i)
    a, b, peak = HP_SPIKE
    if a <= m < b:
        return base + peak * (m - a) / (b - a)
    if b <= m < b + 10:
        return base + peak * (1 - (m - b) / 10)
    return base


def ex4():
    rule("Exercise 43.4: Harrow & Pike, a streamed table falls behind")
    span = HP_OPEN[1] - HP_OPEN[0]
    over, wrong = 0, 0
    for i in range(HP_LOOKUPS):
        m = HP_OPEN[0] + span * i / HP_LOOKUPS
        lag = hp_lag(i, m)
        if lag > HP_BUDGET_S:
            over += 1
            p = 1 - math.exp(-lag / HP_CHANGE_S)
            wrong += G.u(I.SEED, "hp-chg", i) < p
    print(
        f"{HP_LOOKUPS} lookups, {I.hhmm(HP_OPEN[0])} to "
        f"{I.hhmm(HP_OPEN[1])}; budget {HP_BUDGET_S} s of consumer lag"
    )
    print(
        f"lag spike {I.hhmm(HP_SPIKE[0])} to {I.hhmm(HP_SPIKE[1])}, "
        f"peak {HP_SPIKE[2]} s"
    )
    print(f"lookups over the budget: {over}")
    print(f"  of which the item's stock had changed: {wrong}")
    print(
        f"{'policy':<30}{'silent wrong':>13}{'flagged':>9}"
        f"{'withheld':>9}"
    )
    for name, sw, fl, wh in (
        ("answer from the table", wrong, 0, 0),
        ("answer, annotate the age", 0, over, 0),
        ("suppress, say unavailable", 0, 0, over),
    ):
        print(f"{name:<30}{sw:>13}{fl:>9}{wh:>9}")
    out(
        "the stream is replayable and the table is fast; neither says "
        "how far behind the consumer is. The age has to be measured "
        "at the lookup and compared with a budget the agent's owner "
        "set."
    )


def ex5():
    rule("Exercise 43.5: how often should the reconcile run")
    print(
        f"console edit {I.EDIT[0]} {I.hhmm(I.EDIT[1])}; record fixed "
        f"{I.hhmm(I.RECORD_FIXED)}"
    )
    print(
        f"{'every':<9}{'found':>7}{'acted unrecorded':>18}"
        f"{'turned to asks':>16}"
    )
    for every in (15, 60, 240, 1440):
        r = I.suspect_catalogue(every=every)
        f = "next day" if r["found"] >= 1440 else I.hhmm(r["found"])
        print(
            f"{every:<9}{f:>7}{r['acted_unrecorded']:>18}"
            f"{r['turned']:>16}"
        )
    out(
        "a faster reconcile finds the edit sooner and moves more of the "
        "day to read-only; a nightly one lets every act that afternoon "
        "run on a catalogue nobody recorded and turns none into asks."
    )


def main():
    for f in (ex1, ex2, ex3, ex4, ex5):
        f()


if __name__ == "__main__":
    main()
