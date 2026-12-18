"""Chapter 53 exercises: the same slice, four more ways.

53.1 Harrow & Pike: sixty questions, two phrasings each, put to one
     platform's native agent before and after its semantic layer is
     wired in (no real platform is scored).
53.2 Brindley Foods: a scoring table for four unnamed platforms, and
     the weight that changes the winner.
53.3 Lowther Home: one AI filter over 12,000 reviews under three
     error contracts.
53.4 Tamsin Parcels: a four-hour promise counted in hours, four ways.

Every company, figure and platform below is synthetic and assumed
(configs/ch53.yaml). Run: python -m westbrook_kit.ch53_exercises
"""

import datetime as dt
import hashlib
import math
import textwrap

from . import harrow as H
from . import slice53 as X

SEED = 531


def _u(*parts):
    h = hashlib.sha256(
        ":".join(str(x) for x in (SEED,) + parts).encode()
    ).hexdigest()
    return int(h[:8], 16) / 2**32


def head(n, t):
    print(f"\n======== Exercise 53.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pc(a, n):
    return f"{100 * a / n:.0f}%"


# ------------------------------------------------ 53.1 Harrow & Pike
QUESTIONS = 60
PHRASINGS = 2
PICK = {  # how often the agent, without the layer, picks each table
    "rev_orders_daily": 0.20,
    "rev_finance_mart": 0.60,
    "rev_marketing_cube": 0.08,
    "rev_ops_snapshot": 0.12,
}
P_OTHER = 0.95  # a non-revenue question answered right, either arm
P_UNMODELLED = 0.15  # a revenue question needing a dimension the
# layer does not yet hold (supplier, promotion)


def harrow_questions():
    n_rev = round(QUESTIONS * H.REVENUE_SHARE_OF_REQUESTS)
    qs = []
    for q in range(QUESTIONS):
        for ph in range(PHRASINGS):
            qs.append((q, ph, q < n_rev))
    return qs


def _pick(q, ph):
    x, acc = _u("pick", q, ph), 0.0
    for t, w in PICK.items():
        acc += w
        if x < acc:
            return t
    return t


def harrow_answer(q, ph, revenue, layer):
    """True when the answer is right: a revenue figure must sit
    within the CFO's $25,000 of Finance's reconciled extract."""
    if not revenue:
        return _u("other", q, ph) < P_OTHER
    if layer:
        return _u("dim", q) >= P_UNMODELLED
    t = _pick(q, ph)
    day = int(_u("day", q, ph) * len(H.REVENUE_GAPS[t]))
    return H.REVENUE_GAPS[t][day] <= H.TOLERANCE


def ex1():
    head(1, "Harrow & Pike, before and after the layer")
    qs = harrow_questions()
    n_rev = sum(1 for q in qs if q[2])
    out(
        f"{QUESTIONS} questions x {PHRASINGS} phrasings = {len(qs)}; "
        f"{n_rev} phrasings ask for revenue"
    )
    print("arm            right  share  revenue right  other right")
    for layer in (False, True):
        res = [harrow_answer(*q, layer) for q in qs]
        rr = sum(r for r, q in zip(res, qs) if q[2])
        ro = sum(r for r, q in zip(res, qs) if not q[2])
        name = "with layer" if layer else "without layer"
        print(
            f"{name:<14} {sum(res):>5} {pc(sum(res), len(qs)):>6} "
            f"{rr:>8} of {n_rev:<3} {ro:>6} of {len(qs) - n_rev}"
        )
    split = sum(
        1
        for q in range(QUESTIONS)
        if harrow_answer(q, 0, q < n_rev // PHRASINGS, False)
        != harrow_answer(q, 1, q < n_rev // PHRASINGS, False)
    )
    out(
        f"questions whose two phrasings got different verdicts without "
        f"the layer: {split} of {QUESTIONS}"
    )
    out(
        "without the layer the agent picks one of four revenue tables; "
        "only rev_finance_mart is ever within $25,000, and not on every "
        "day"
    )


# ------------------------------------------------ 53.2 Brindley Foods
CRITERIA = (
    # criterion, weight before, weight after
    ("answers match the reference", 0.30, 0.30),
    ("definition held in one place", 0.20, 0.15),
    ("AI function error contract", 0.15, 0.10),
    ("cost at our volume", 0.25, 0.15),
    ("artefacts we can take away", 0.10, 0.30),
)
SCORES = {  # 1 to 5, Brindley's own judgement
    "P": (5, 4, 3, 3, 2),
    "Q": (5, 3, 4, 4, 2),
    "R": (4, 3, 3, 5, 2),
    "S": (4, 2, 4, 2, 5),
}


def weighted(col):
    return {
        k: round(sum(s * c[col] for s, c in zip(v, CRITERIA)), 2)
        for k, v in SCORES.items()
    }


def ex2():
    head(2, "Brindley Foods, a scoring table and its weights")
    print("criterion                      before  after  P Q R S")
    for i, (c, w0, w1) in enumerate(CRITERIA):
        sc = " ".join(str(SCORES[k][i]) for k in SCORES)
        print(f"{c:<30} {w0:>6.2f} {w1:>6.2f}  {sc}")
    for col, name in ((1, "before"), (2, "after")):
        w = weighted(col)
        best = max(w, key=w.get)
        line = ", ".join(f"{k} {v:.2f}" for k, v in w.items())
        out(f"{name}: {line}; highest {best}")
    out(
        "moving weight to what can be taken away changes the winner; "
        "the scores did not move"
    )


# ------------------------------------------------ 53.3 Lowther Home
REVIEWS = 12000
P_ERR = 0.012
P_LONG = 0.08  # share of reviews over the length most calls handle
P_ERR_LONG = 0.30
P_DEFECT = 0.18  # share that truly describe a defect


def lowther():
    rows = []
    for i in range(REVIEWS):
        long = _u("long", i) < P_LONG
        err = _u("err", i) < (P_ERR_LONG if long else P_ERR)
        defect = _u("def", i) < P_DEFECT
        rows.append((long, err, defect))
    return rows


def ex3():
    head(3, "Lowther Home, one filter, three contracts")
    rows = lowther()
    errs = sum(1 for r in rows if r[1])
    err_def = sum(1 for r in rows if r[1] and r[2])
    long_err = sum(1 for r in rows if r[1] and r[0])
    ratio = errs / REVIEWS
    out(
        f"{REVIEWS} reviews; {errs} calls fail ({100 * ratio:.1f}%), "
        f"{long_err} of them on long reviews; {err_def} of the failed "
        "rows truly describe a defect"
    )
    print("contract                          result")
    print(f"{'WHERE, no options':<33} {errs} rows dropped, no message")
    for limit in (0.05, X.ERROR_STOP):
        res = "query fails" if ratio > limit else f"{errs} rows dropped"
        print(f"{'stop above ' + format(limit, '.0%'):<33} {res}")
    print(
        f"{'details on, route to review':<33} {errs} rows to a person"
    )
    out(
        "the failures are not random: long reviews fail far more often, "
        "so the dropped rows are not a fair sample of the rest"
    )


# ------------------------------------------------ 53.4 Tamsin Parcels
PARCELS = 1000
PROMISE_H = 4


def tamsin():
    rows = []
    for i in range(PARCELS):
        start = dt.datetime(2029, 3, 5, 7, 0) + dt.timedelta(
            seconds=int(_u("s", i) * 10 * 3600)
        )
        took = int(_u("t", i) * 2 * 3600) + 3 * 3600  # 3 to 5 hours
        rows.append((start, start + dt.timedelta(seconds=took)))
    return rows


def ex4():
    head(4, "Tamsin Parcels, four hours counted in hours")
    rows = tamsin()
    truth = sum(
        1 for a, b in rows if (b - a).total_seconds() <= 4 * 3600
    )
    print("rule                               on time  differs")
    rules = (
        ("DATEDIFF('hour'): hour part", "part"),
        ("timestampdiff(HOUR): whole", "whole"),
        ("EXTRACT(EPOCH) / 3600: exact", "exact"),
    )
    for name, rule in rules:
        n = 0
        for a, b in rows:
            secs = (b - a).total_seconds()
            if rule == "part":
                v = (
                    b.replace(minute=0, second=0)
                    - a.replace(minute=0, second=0)
                ).total_seconds() // 3600
            elif rule == "whole":
                v = math.trunc(secs / 3600)
            else:
                v = secs / 3600
            n += v <= PROMISE_H
        print(f"{name:<34} {n:>7} {n - truth:>+8}")
    print(f"{'seconds against 14,400':<34} {truth:>7} {0:>+8}")
    out(
        "the coarser the unit, the larger the disagreement; counting "
        "seconds against the promise in seconds gives one answer"
    )


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
