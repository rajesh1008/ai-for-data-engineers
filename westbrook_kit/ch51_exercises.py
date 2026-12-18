"""Chapter 51 exercises: the team, the queue and the language at four
more sites.

51.1 Hartwell Foods: one person carries too much; who takes what.
51.2 Larkmoor Stores: the steward's queue at four volumes and four
     thresholds.
51.3 Pinecrest Freight: three postings read for the duties they name.
51.4 Orrin Analytics: a survey claim at four sample sizes.

Every company, figure and posting text below is synthetic and assumed
(configs/ch51.yaml). Run: python -m westbrook_kit.ch51_exercises
"""

import textwrap

from . import team51 as T


def head(n, t):
    print(f"\n======== Exercise 51.{n}: {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


# ------------------------------------------------------------- 51.1
HART_PEOPLE = {
    "Beth": (600, dict(eval=3, gov=2, ops=1)),
    "Cal": (600, dict(eval=2, gov=1, ops=3)),
    "Dev": (300, dict(eval=1, gov=3, ops=2)),
}
HART_DUTIES = (
    ("held-out refresh", 240, "eval", "Beth", "Dev"),
    ("ready checks", 180, "eval", "Beth", "Cal"),
    ("never-list upkeep", 150, "gov", "Beth", "Cal"),
    ("weekly settings check", 120, "ops", "Beth", "Dev"),
    ("register", 90, "gov", "Beth", "Dev"),
    ("cost review", 60, "ops", "Cal", "Dev"),
)


def loads(assign):
    ld = {p: 0 for p in HART_PEOPLE}
    for name, mins, _s, who, _a in assign:
        ld[who] += mins
    return ld


def rebalance(assign, level=2):
    """Move the largest movable duty off the person furthest over
    their allotment to the qualified person with most headroom who is
    not its acceptor. Returns the new assignment and the moves."""
    assign = list(assign)
    moves = []
    while True:
        ld = loads(assign)
        over = [p for p, (a, _s) in HART_PEOPLE.items() if ld[p] > a]
        if not over:
            return assign, moves
        src = max(over, key=lambda p: ld[p] - HART_PEOPLE[p][0])
        done = False
        for i, (nm, mins, sk, who, acc) in sorted(
            enumerate(assign), key=lambda t: -t[1][1]
        ):
            if who != src:
                continue
            ok = [
                p
                for p, (a, s) in HART_PEOPLE.items()
                if p not in (src, acc)
                and s[sk] >= level
                and ld[p] + mins <= a
            ]
            if ok:
                dst = max(ok, key=lambda p: HART_PEOPLE[p][0] - ld[p])
                assign[i] = (nm, mins, sk, dst, acc)
                moves.append((nm, src, dst))
                done = True
                break
        if not done:
            return assign, moves


def ex1():
    head(1, "Hartwell Foods: one person carries too much")
    print("person  allotment  load  share")
    ld = loads(HART_DUTIES)
    for p, (a, _s) in HART_PEOPLE.items():
        print(f"{p:<7} {a:>9} {ld[p]:>5} {100 * ld[p] / a:>5.0f}%")
    new, moves = rebalance(HART_DUTIES)
    for nm, a, b in moves:
        print(f"move {nm}: {a} to {b}")
    ld = loads(new)
    print("after")
    for p, (a, _s) in HART_PEOPLE.items():
        print(f"{p:<7} {a:>9} {ld[p]:>5} {100 * ld[p] / a:>5.0f}%")
    same = [n for n, _m, _s, w, a in new if w == a]
    out(f"duties where the doer is the acceptor: {len(same)}")


# ------------------------------------------------------------- 51.2
def ex2():
    head(2, "Larkmoor Stores: the queue at four volumes")
    allot = 1500
    print(f"allotment {allot} min; proposals a month")
    print("volume  review_all  triage  wrong through: all vs triage")
    for n in (240, 480, 720, 1200):
        a = T.queue("review_all", n)
        b = T.queue("triage", n)
        print(
            f"{n:>6} {a['minutes']:>10} {b['minutes']:>7}  "
            f"{a['reaches_production']:>4} vs {b['reaches_production']:>3}"
            f"   {'over' if a['minutes'] > allot else 'within'}/"
            f"{'over' if b['minutes'] > allot else 'within'}"
        )
    print("threshold  auto  read  minutes  wrong reaching production")
    for t in (0.80, 0.85, 0.90, 0.95):
        q = T.queue("triage", 240, auto_at=t)
        print(
            f"{t:>9.2f} {q['auto']:>5} {q['reviewed']:>5} "
            f"{q['minutes']:>8} {q['reaches_production']:>10}"
        )
    out(
        "raising the threshold reads more and lets fewer wrong "
        "proposals through; the sample stays at "
        f"{T.Z.sample_needed(T.FAULT)} while the unread pool lasts"
    )


# ------------------------------------------------------------- 51.3
PINE = (
    (
        "data governance analyst",
        "Own the business glossary and the metric definitions. "
        "Certification of metrics before release. Work as the human "
        "in the loop on AI-suggested tags.",
    ),
    (
        "AI platform engineer",
        "Build agent tooling. Run evals on every release against a "
        "benchmark. Document tool permissions and the exit plan for "
        "each vendor.",
    ),
    (
        "operations analyst",
        "Report on shipments. Use Excel and dashboards. Support "
        "month-end close.",
    ),
)


def ex3():
    head(3, "Pinecrest Freight: three postings, duties named")
    seen = set()
    for title, text in PINE:
        t = T.tag(text)
        seen.update(t)
        out(f"{title}: {','.join(t) or 'none'}", "      ")
    left = [d for d in T.METHOD if d not in seen]
    out(
        f"named by any: {','.join(sorted(seen, key=lambda d: int(d[1:])))}"
    )
    out(f"left out: {','.join(left)}")
    out(
        f"{len(seen)} of {len(T.METHOD)} method duties named; a "
        "posting that names a duty names the work, not the control "
        "that checks it"
    )


# ------------------------------------------------------------- 51.4
def ex4():
    head(4, "Orrin Analytics: one claim at four sample sizes")
    print("sample  count  interval         half-width")
    for n in (40, 100, 201, 1000):
        k, lo, hi = T.survey(0.73, n)
        print(
            f"{n:>6} {k:>6}  {lo:.3f} to {hi:.3f}  {(hi - lo) / 2:>9.3f}"
        )
    k, lo, hi = T.survey(0.90, 30)
    out(
        f"a claim of 9 in 10 from 30 answers: {k} of 30, interval "
        f"{lo:.3f} to {hi:.3f}"
    )
    out(
        "the interval is the sampling error of a random sample; it "
        "says nothing of the frame, the response rate or the wording"
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
