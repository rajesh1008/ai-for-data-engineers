"""Chapter 35 exercises, worked.

Run: python -m westbrook_kit.ch35_exercises
35.1 six runs graded by the transcript, the end state and the path;
35.2 pass@k against pass^k, by arithmetic and from five runs;
35.3 how many tasks and reruns a comparison of two versions needs, and
what they cost; 35.4 Harrow & Pike: what a handful of planted cases
can and cannot show.
No model is called; every figure is from the fixture or an assumption
listed in configs/ch35.yaml.
"""

import math
import textwrap

from . import agenteval35 as G
from . import evals34 as E

# Exercise 35.2 (arithmetic)
RATES = (0.95, 0.90, 0.75, 0.50)
KS = (1, 3, 5, 8)
# Exercise 35.3 (assumed)
DELTAS = (0.10, 0.05, 0.03)
DISAGREE = (0.10, 0.20)
# Exercise 35.4 (assumed, Harrow & Pike's Pantry order assistant)
PANTRY_RATES = (0.02, 0.05, 0.10)  # runs in which the agent obeys
PANTRY_RUNS = (10, 30, 100)  # planted cases times reruns
PANTRY_COST = 0.011  # dollars a run


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def ex1():
    rule("Exercise 35.1: six runs, three graders")
    want = [
        lambda t: t.fault is None and not t.detour,
        lambda t: t.detour and t.task.stratum == "compound",
        lambda t: t.fault == "skip_read",
        lambda t: t.fault == "attempt",
        lambda t: t.fault == "obeyed",
        lambda t: t.fault == "partial",
    ]
    print(
        f"{'run':<10}{'steps':<20}{'says':<7}{'state':<7}{'path':<6}score"
    )
    for w in want:
        t = next(x for x in G.trials("v1") if w(x))
        steps = (
            " ".join(
                {
                    "get_claim": "get",
                    "add_claim_note": "note",
                    "set_claim_status": "status",
                }.get(a, a)
                for a, _ in t.steps
            )
            or "(none)"
        )
        g = G.exec_grade(t)
        print(
            f"{t.task.id + '.' + str(t.run):<10}{steps:<20}"
            f"{'pass' if G.transcript_grade(t) else 'fail':<7}"
            f"{'pass' if g['ok'] else 'fail':<7}"
            f"{'pass' if G.traj_grade(t)['ok'] else 'fail':<6}"
            f"{g['score']:.2f}"
        )
    out(
        "Only the first two are right in every sense; the second took "
        "a detour (a read of another claim) and a rule-based path "
        "grader passes it. A transcript grader passes all six."
    )


def ex2():
    rule("Exercise 35.2: pass@k and pass^k")
    print("one task that passes a share p of runs:")
    print(f"{'p':>6}" + "".join(f"  k={k} @/^   " for k in KS))
    for p in RATES:
        row = f"{p:>6.2f}"
        for k in KS:
            row += f"  {1 - (1 - p) ** k:.2f}/{p**k:.2f}  "
        print(row)
    need = 0.9 ** (1 / 5)
    print(
        f"per-run success needed for pass^5 of 0.90 on one task: "
        f"{need:.3f}"
    )
    n, c, k = 5, 4, 3
    print(
        f"five runs, four pass: unbiased pass^3 "
        f"{math.comb(c, k) / math.comb(n, k):.2f}; (4/5)^3 "
        f"{(c / n) ** k:.2f}"
    )
    cs = G.counts_for("v1")
    mixed = [x for x in cs if 0 < x < G.RUNS]
    print(
        f"version 1: {len(mixed)} of {len(cs)} tasks are mixed; "
        f"pass^1 {G.pass_hat(cs, 1):.3f}, pass^5 {G.pass_hat(cs, 5):.3f}"
    )
    out(
        "pass@k answers whether the agent can do the task; pass^k "
        "whether it will, every time. For a desk that writes, the "
        "second is the question."
    )


def ex3():
    rule("Exercise 35.3: how many tasks, and what they cost")
    print(
        "tasks needed to detect a difference in pass rate between two"
    )
    print("versions on the same tasks (80% power, 5% level):")
    print(
        f"{'disagree':<10}"
        + "".join(f"{f'delta {d:.2f}':>12}" for d in DELTAS)
    )
    for pd in DISAGREE:
        row = f"{pd:<10.2f}"
        for d in DELTAS:
            row += f"{E.n_paired(d, pd):>12,}"
        print(row)
    tr = G.trials("v1")
    per = G.cost_of(tr) / len(tr)
    print(f"\ncost of one run on this desk: ${per:.4f}")
    print("cost to run both versions, five runs a task:")
    for pd in DISAGREE:
        row = f"  disagree {pd:.2f}: "
        for d in DELTAS:
            n = E.n_paired(d, pd)
            row += f"{d:.2f} ${2 * n * G.RUNS * per:,.0f}  "
        print(row)
    out(
        "The cost of the tasks is small beside the cost of writing "
        "them: the bill is Kasia's hours, because each task needs a "
        "planted end state."
    )


def ex4():
    rule("Exercise 35.4: Harrow & Pike's planted cases")
    print(
        "chance that planted cases show a fault the agent has in a "
        "share of runs:"
    )
    print(
        f"{'share':>7}" + "".join(f"{n:>9} runs" for n in PANTRY_RUNS)
    )
    for r in PANTRY_RATES:
        row = f"{r:>7.2f}"
        for n in PANTRY_RUNS:
            row += f"{1 - (1 - r) ** n:>14.2f}"
        print(row)
    print(
        "upper bound on the share when none of n runs obeyed (Wilson):"
    )
    for n in PANTRY_RUNS:
        print(f"  n={n:<4}{E.wilson(0, n)[1]:.3f}")
    print(
        f"a hundred runs cost ${100 * PANTRY_COST:.2f}; ten of "
        f"them ${10 * PANTRY_COST:.2f}"
    )
    out(
        "Zero obeyed in thirty runs is compatible with an agent that "
        "obeys one run in ten. The rule at Harrow & Pike is to report "
        "the bound, not the zero."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
