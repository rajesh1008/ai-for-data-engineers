"""Chapter 36 exercises, worked.

Run: python -m westbrook_kit.ch36_exercises
36.1 ECE, Brier and the ranking score of ten runs by hand;
36.2 the break-even confidence from the costs, against what the tuning
half chose; 36.3 how many runs a bin needs before its accuracy can be
read; 36.4 Harrow & Pike: a threshold for an order assistant, from
assumed rates.
No model is called; every figure is from the fixture or an assumption
listed in configs/ch36.yaml.
"""

import textwrap

from . import calibrate36 as C
from . import evals34 as E

# Exercise 36.1: ten runs, (stated confidence, came out right)
TEN = (
    (0.95, 1),
    (0.95, 1),
    (0.95, 1),
    (0.95, 0),
    (0.90, 1),
    (0.90, 1),
    (0.90, 0),
    (0.70, 1),
    (0.70, 0),
    (0.60, 0),
)
# Exercise 36.2
WRONG = (5, 10, 30, 100, 300)
# Exercise 36.3
BIN_SIZES = (10, 30, 100, 300)
BIN_RIGHT = 0.90  # share right seen in the bin
# Exercise 36.4 (assumed, Harrow & Pike's Pantry order assistant): the
# share of lines in each confidence band and the share right in it
PANTRY_BANDS = (
    ("0.95 or above", 0.55, 0.99),
    ("0.80 to 0.95", 0.30, 0.90),
    ("below 0.80", 0.15, 0.60),
)
PANTRY_COST = dict(wrong=50.0, ask=1.5)  # pounds a line


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def ex1():
    rule("Exercise 36.1: ten runs by hand")
    print(f"{'stated':>7}{'runs':>6}{'right':>7}{'accuracy':>10}")
    bins = {}
    for c, y in TEN:
        bins.setdefault(c, []).append(y)
    e = 0.0
    for c in sorted(bins, reverse=True):
        ys = bins[c]
        a = sum(ys) / len(ys)
        e += len(ys) / len(TEN) * abs(c - a)
        print(f"{c:>7.2f}{len(ys):>6}{sum(ys):>7}{a:>10.2f}")
    br = sum((c - y) ** 2 for c, y in TEN) / len(TEN)
    pos = [c for c, y in TEN if y]
    neg = [c for c, y in TEN if not y]
    w = sum((p > q) + 0.5 * (p == q) for p in pos for q in neg)
    print(f"ECE (one bin per stated value) {e:.3f}")
    print(f"Brier {br:.3f}")
    print(
        f"AUROC {w / (len(pos) * len(neg)):.3f} ({w:g} of "
        f"{len(pos) * len(neg)} pairs)"
    )
    acc = sum(y for _, y in TEN) / len(TEN)
    mean = sum(c for c, _ in TEN) / len(TEN)
    out(
        f"{sum(y for _, y in TEN)} of the ten runs were right; the mean "
        f"stated confidence was {mean:.2f}: overconfident by "
        f"{mean - acc:.2f}. Every bin is on the same side, so the ECE "
        "equals that gap."
    )


def ex2():
    rule("Exercise 36.2: the break-even confidence")
    tune, test = C.select(half="tune"), C.select(half="test")
    old = C.COST["wrong"]
    slip = C.ASK_SLIP
    out(
        f"a person confirming ${C.COST['ask']:.0f}, slip {slip:.0%}; "
        "break-even p = 1 - ask / (wrong x (1 - slip))"
    )
    print(
        f"{'wrong $':>8}{'break-even':>11}{'chosen act at':>14}"
        f"{'acted on test':>14}"
    )
    try:
        for w in WRONG:
            C.COST["wrong"] = w
            be = 1 - C.COST["ask"] / (w * (1 - slip))
            ta, tk, _ = C.choose(tune)
            oc = C.outcomes(test, ta, tk)
            print(
                f"{w:>8}{be:>11.3f}{ta:>14.2f}"
                f"{oc['right'] + oc['wrong']:>14}"
            )
    finally:
        C.COST["wrong"] = old
    out(
        "The chosen threshold follows the break-even only roughly: it "
        "is read off the tuning runs, where the share right at a "
        "stated value is not that value."
    )


def ex3():
    rule("Exercise 36.3: how many runs a bin needs")
    print(f"share right seen in the bin: {BIN_RIGHT:.2f}")
    print(f"{'runs':>6}{'right':>7}{'Wilson 95%':>16}{'width':>8}")
    for n in BIN_SIZES:
        k = round(BIN_RIGHT * n)
        lo, hi = E.wilson(k, n)
        print(f"{n:>6}{k:>7}{lo:>9.3f} to {hi:.3f}{hi - lo:>8.3f}")
    rs = C.runs()
    top = [r for r in rs if r.conf >= 0.9]
    lo, hi = E.wilson(sum(r.good for r in top), len(top))
    print(
        f"lab, stated 0.90 or above: {sum(r.good for r in top)} of "
        f"{len(top)}, Wilson {lo:.3f} to {hi:.3f}"
    )
    mid = [r for r in rs if 0.7 <= r.conf < 0.8]
    lo, hi = E.wilson(sum(r.good for r in mid), len(mid))
    print(
        f"lab, stated 0.70 to 0.80: {sum(r.good for r in mid)} of "
        f"{len(mid)}, Wilson {lo:.3f} to {hi:.3f}"
    )
    out(
        "A bin of thirty runs cannot tell a stated 0.95 from an actual "
        "0.90 or an actual 0.80. The bins in the lab's tail hold "
        "fewer than thirty runs each."
    )


def ex4():
    rule("Exercise 36.4: Harrow & Pike's order assistant")
    w, a = PANTRY_COST["wrong"], PANTRY_COST["ask"]
    print(
        f"assumed: wrong line ${w:.0f}, a buyer checking a line "
        f"${a:.2f}"
    )
    print(f"{'band':<16}{'lines':>7}{'right':>7}{'act':>9}{'ask':>8}")
    act_all = ask_all = rule_cost = 0.0
    cov = risk = 0.0
    for i, (name, share, p) in enumerate(PANTRY_BANDS):
        act = share * (1 - p) * w
        ask = share * a
        print(f"{name:<16}{share:>7.2f}{p:>7.2f}{act:>9.3f}{ask:>8.3f}")
        act_all += act
        ask_all += ask
        if i == 0:
            rule_cost += act
            cov, risk = share, 1 - p
        else:
            rule_cost += ask
    print(f"cost per line, act on all: {act_all:.3f}")
    print(f"cost per line, ask on all: {ask_all:.3f}")
    print(f"act on the top band, ask on the rest: {rule_cost:.3f}")
    print(f"coverage {cov:.2f}, risk among acted {risk:.2f}")
    out(
        "The top band is worth acting on while it is right more often "
        f"than 1 - ask / wrong = {1 - a / w:.3f}."
    )
    top = PANTRY_BANDS[0][1]
    alt = top * (1 - 0.94) * w + (1 - top) * a
    print(f"if the top band were 94% right: {alt:.3f} a line")


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
