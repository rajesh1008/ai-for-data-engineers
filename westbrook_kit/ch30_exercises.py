"""Chapter 30 worked exercises.

Run: python -m westbrook_kit.ch30_exercises
30.1 how noisy arrival may be before a grace period stops working;
30.2 what a holiday calendar buys; 30.3 how a derived table's schedule
amplifies a late feed; 30.4 how late the first flag may come before
figures are shown unlabelled. No model is called; every row and every
incident is invented (configs/ch30.yaml)."""

import textwrap
from dataclasses import replace

from . import ch30 as L
from . import fresh30 as F


def head(t):
    print(f"\n{'=' * 8} {t}")


def para(s):
    print(textwrap.fill(s, 72))


def ex1():
    head("Exercise 30.1: how noisy may arrival be?")
    print(
        f"{'sd (min)':>9}{'slow':>6}{'false at 45m':>14}"
        f"{'chosen grace':>14}{'delay (min)':>13}"
    )
    for sd in (5, 12, 20, 30, 45):
        h, inc = F.make_history(jitter=sd)
        slow = sum(
            1
            for f in h
            for b in h[f]
            if not b.kind
            and (b.arrival - b.due).total_seconds() / 60 > 45
        )
        b45 = F.Board(h, F.only("arrival", grace=45, late_error=10**6))
        fa = F.score(b45, inc, kinds=("late", "missing"))["false"]
        rows = F.sweep_grace(h, inc)
        g = F.choose(rows)
        de = [r[3] for r in rows if r[0] == g][0]
        print(f"{sd:>9}{slow:>6}{fa:>14}{g:>13}m{L.mins(de):>13}")
    para(
        "slow: batches more than 45 minutes after their due time that "
        "are not planted incidents, over all four feeds and 91 days. "
        "false at 45m: false episodes of the arrival monitor alone at "
        "a grace of 45 minutes. chosen grace: the smallest on the grid "
        "with no false episode in the first 61 days; delay: mean "
        "minutes from the start of a late or missing incident to the "
        "first flag at that grace."
    )


def ex2():
    head("Exercise 30.2: what a calendar buys")
    h, inc, hc, incc = L.world()
    print(f"{'band':>6}  {'no calendar':^18}{'calendar':^18}")
    print(
        f"{'':>6}  {'false':>8}{'missed':>10}{'false':>8}{'missed':>10}"
    )
    for g in (0.15, 0.2, 0.3, 0.4, 0.5, 0.6):
        cells = []
        for hh, ii in ((h, inc), (hc, incc)):
            cs = F.only("volume", band=g)
            sub = ("orders", "loads")
            b = F.Board(
                {f: hh[f] for f in sub}, {f: cs[f] for f in sub}
            )
            s = F.score(b, ii, feeds=list(sub), kinds=F.VOLUME_KINDS)
            cells += [s["false"], s["missed"]]
        print(
            f"{g:>6.2f}  {cells[0]:>8}{cells[1]:>10}"
            f"{cells[2]:>8}{cells[3]:>10}"
        )
    para(
        "Volume monitor alone on orders and loads over all 91 days, "
        "warning level. Missed counts the three planted volume "
        "incidents on orders (two partial loads and a doubled one). "
        "The calendar is the exact factors the lab used to generate "
        "the holiday, which is the best case."
    )


def ex3():
    head("Exercise 30.3: how a schedule amplifies a late feed")
    h, inc, _, _ = L.world()
    stall = (F.dt.date(2027, 10, 19), F.dt.date(2027, 10, 23))
    print(
        f"{'schedule':<18}{'builds':>7}{'behind (h)':>12}"
        f"{'without stall':>15}"
    )
    for label, hour, every in (
        ("daily 06:00", 6, None),
        ("daily 08:00", 8, None),
        ("daily 09:00", 9, None),
        ("every 6 hours", 0, 6),
        ("hourly", 0, 1),
    ):
        sc = F.scorecard_batches(h, hour=hour, every=every)
        n = F.scorecard_stale_ticks(sc)
        m = F.scorecard_stale_ticks(sc, skip=stall)
        print(f"{label:<18}{len(sc):>7}{n / 2:>12.1f}{m / 2:>15.1f}")
    para(
        "Hours in the 91 days when the scorecard was behind from 10:00, "
        "its promised time. The second column leaves out 19 to 23 "
        "October, the loads stall, which no rebuild repairs. The "
        "loads and claims feeds that arrive after a 06:00 build (14 "
        "September, 28 September, 16 November) cost a day each at "
        "06:00 and nothing at 08:00 or later, except 16 November, "
        "which arrives at 12:00."
    )


def ex4():
    head("Exercise 30.4: how late may the first flag come?")
    h, inc, hc, incc = L.world()
    asks = F.make_asks()
    base = L.contracts()
    print(
        f"{'warn at':>8}{'error at':>9}{'unlabelled':>11}"
        f"{'labelled':>9}{'blocked':>8}{'stall flag':>12}"
    )
    for w in (30.0, 36.0, 48.0, 72.0):
        cs = {
            f: replace(c, wm_warn=w, wm_error=w + 6)
            for f, c in base.items()
        }
        b = F.Board(hc, cs)
        r = F.run_asks(hc, incc, asks, "contract", board=b)
        x = [
            y for y in incc if y.kind == "stall" and y.feed == "loads"
        ][0]
        first = next(
            t
            for t, (lvl, _) in zip(b.t, b.state["loads"])
            if x.start <= t < x.end and lvl
        )
        print(
            f"{w:>7.0f}h{w + 6:>8.0f}h{r['served']:>11}"
            f"{r['labelled']:>9}{r['blocked']:>8}"
            f"{(first - x.start).total_seconds() / 3600:>11.1f}h"
        )
    para(
        "Event-time lag limits on the contract arm of Lab section 7, "
        "all else as chosen. stall flag: hours from the start of the "
        "loads stall to its first flag. unlabelled is the count that "
        "must read zero."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
