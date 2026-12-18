"""Chapter 42 exercises, worked.

Run: python -m westbrook_kit.ch42_exercises
42.1 how long a handler may spend reviewing an ask before the assistant
costs more than the handler alone; 42.2 which cache lifetime pays for
three patterns of calls; 42.3 the bill and the hours of a re-embedding
under a token factor and a batch; 42.4 Harrow & Pike: the cost of a
validated answer from each of four revenue tables; 42.5 which layout of
the loads table the day's queries are cheapest on.
Nothing is billed and no model is called; every Westbrook figure is
read from cost42 and the modules under it, and every Harrow & Pike
figure comes from harrow.py or is assumed in configs/ch42.yaml.
"""

import statistics
import textwrap

from . import cost42 as C
from . import deterministic as D
from . import harrow as H


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def ex1():
    rule("Exercise 42.1: how long may a handler review an ask")
    trs = C.traffic()
    rate = D.PERSON["usd_per_hour"]
    man = C.manual_usd(rate)
    acts = [t for t in trs if t.decision == "act"]
    asks = [t for t in trs if t.decision == "ask"]

    def assisted(ask_min):
        tot = 0.0
        for t in trs:
            m = C.REVIEW_MIN["act"] if t.decision == "act" else ask_min
            tot += (
                C.run_usd(t)
                + m * rate / 60
                + (0 if t.good else C.REWORK_MIN * rate / 60)
            )
        return tot / len(trs)

    print(
        f"{'ask review min':>15}{'$ a claim':>11}{'share of manual':>17}"
    )
    for m in (4, 8, 12, 16, 20):
        a = assisted(m)
        print(f"{m:>15}{a:>11.2f}{a / man:>17.0%}")
    lo, hi = 0.0, 60.0
    for _ in range(60):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if assisted(mid) < man else (lo, mid)
    out(
        f"manual is ${man:.2f} a claim. With {len(acts)} acts at "
        f"{C.REVIEW_MIN['act']:.0f} minutes and {len(asks)} asks, the "
        f"assistant costs as much as the handler alone when an ask takes "
        f"{lo:.1f} minutes to review, against {C.REVIEW_MIN['ask']:.0f} "
        "assumed. The tokens never decide it."
    )


def ex2():
    rule("Exercise 42.2: which cache lifetime pays")
    runs = C.traffic()
    day = [
        m - min(x for x, *_ in C.timeline(runs[:30]))
        for m, *_ in C.timeline(runs[:30])
    ]
    pats = {
        "the assistant, 30 runs 16 min apart": day,
        "a nightly job, 600 calls in 10 min": [
            i / 60 for i in range(600)
        ],
        "a weekly report, 3 calls in a day": [0.0, 240.0, 480.0],
    }
    print(f"{'pattern':<40}{'no cache':>9}{'5 min':>8}{'60 min':>8}")
    for k, ts in pats.items():
        row = [C.prefix_multiplier(ts, t) for t in (None, 5, 60)]
        print(f"{k:<40}" + "".join(f"{x:>8.2f}x"[-9:] for x in row))
    out(
        "the multiple is the cost of the prefix as a share of its "
        "uncached price. The report's three calls are further apart than "
        "any lifetime, so every call writes and the prefix costs more "
        "than with no cache. The nightly job is the same on either "
        "lifetime to a tenth, the short entry being a little cheaper to "
        "write; the assistant needs the long one."
    )


def ex3():
    rule("Exercise 42.3: the bill and the hours of a re-embedding")
    print(
        f"{'tokens/chunk':>13}{'factor':>8}{'batch':>7}"
        f"{'M tokens':>10}{'hours':>7}{'$':>8}"
    )
    for chunks, tok, f, b in (
        (48_000, 190, 1.0, False),
        (48_000, 190, 1.0, True),
        (48_000, 190, 1.3, False),
        (48_000, 190, 1.3, True),
        (24_000, 380, 1.0, False),
    ):
        r = C.re_embed(chunks, round(tok * f), batch=b)
        print(
            f"{tok:>13}{f:>8.1f}{'yes' if b else 'no':>7}"
            f"{r['tokens'] / 1e6:>10.2f}{r['hours']:>7.2f}"
            f"{r['usd']:>8.2f}"
        )
    out(
        "the bill is under $1.20 in every row and the time is under "
        "eight hours; neither decides when to start. The cost of the "
        "migration is the shadow period and the people who read it."
    )


def ex4():
    rule("Exercise 42.4: Harrow & Pike, a validated revenue answer")
    per = (6000 * 2.0 + 600 * 10.0) / 1e6
    fix = H.ANALYST_HOURS_PER_REQUEST * H.ANALYST_RATE
    out(
        f"an answer costs ${per:.3f} in tokens (assumed: 6,000 in, 600 "
        f"out, middle tier); a failed one goes to an analyst: "
        f"{H.ANALYST_HOURS_PER_REQUEST} h at ${H.ANALYST_RATE:.0f} = "
        f"${fix:.0f}"
    )
    print(
        f"{'table':<20}{'days ok':>8}{'share':>8}{'$/validated':>13}"
        f"{'with analyst':>14}"
    )
    for k, v in H.REVENUE_GAPS.items():
        ok = sum(x <= H.TOLERANCE for x in v)
        s = ok / len(v)
        a = per / s if s else float("inf")
        w = per + (1 - s) * fix
        print(f"{k:<20}{ok:>5}/14{s:>8.0%}" f"{a:>13.3f}{w:>14.2f}")
    out(
        "tolerance is the CFO's $25,000 a day. Where no day is within it "
        "the cost of a validated answer from tokens alone is undefined; "
        "with the analyst it is the analyst's cost plus a few cents."
    )


def ex5():
    rule("Exercise 42.5: how the loads table should be laid out")
    w = C.widths()
    n = C.SCALE
    t = w["loads"]
    cols = ("load_id", "carrier_id", "ship_date")
    full = t["rows"] * n * sum(t["cols"][c] for c in cols)
    win = C.window_share()
    log = (  # name, bytes under: none, partition, cluster; a day
        ("scorecard, fortnight", (full, full * win, full), 1),
        ("one load by id", (full, full, C.BLOCK), 40),
        ("one carrier, whole year", (full, full, full), 2),
    )
    heads = ("fortnight", "one load", "carrier year")
    print(f"{'layout':<22}" + "".join(f"{h:>14}" for h in heads))
    layouts = ("none", "partition", "cluster")
    for i, name in enumerate(layouts):
        tot = [max(C.MIN_BILLED, k[1][i]) * k[2] for k in log]
        print(
            f"{name + ' (MiB/day)':<22}"
            + "".join(
                f"{x / 2**20 / k[2]:>14.1f}" for x, k in zip(tot, log)
            )
        )
    print()
    for i, name in enumerate(layouts):
        d = sum(max(C.MIN_BILLED, k[1][i]) * k[2] for k in log)
        print(
            f"{name:<12}{d / 2**30:>8.2f} GiB a day  ${C.scan_usd(d):.4f}"
        )
    out(
        "the columns of the three layouts are the queries of the day; "
        "each layout helps the query it was built for and does nothing "
        "for the others."
    )


def main():
    for f in (ex1, ex2, ex3, ex4, ex5):
        f()


if __name__ == "__main__":
    main()
