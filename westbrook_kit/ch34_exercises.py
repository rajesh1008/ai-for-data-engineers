"""Chapter 34 exercises, worked.

Run: python -m westbrook_kit.ch34_exercises
34.1 eight answers graded by the guide, two people and three graders;
34.2 agreement against kappa, and the grader that passes everything;
34.3 Chapter 3's open question: how many labelled handwritten fields a
reasoning-budget comparison needs; 34.4 Harrow & Pike: the chance that
a gate ships a release, and what each kind of error costs.
No model is called; every figure is from the fixture or an assumption
listed in configs/ch34.yaml.
"""

import math
import textwrap

from . import evals34 as E

# Exercise 34.3 (assumed, except the audit volume, which is Chapter 5's)
HANDWRITTEN_PER_WEEK = 452  # Chapter 5: audited handwritten fields
DISAGREE = (0.01, 0.02, 0.04)  # share of fields the two runs differ on
DROPS = (0.005, 0.01, 0.02)  # loss of accuracy worth detecting

# Exercise 34.4 (assumed)
PANTRY_N = 200  # golden questions for the Pantry assistant
TRUE_RATES = (0.86, 0.90, 0.94)
GATES = (
    0.82,
    0.85,
    0.88,
)  # ship if the Wilson lower bound reaches this
WRONG_COST = 40.0  # dollars per wrong answer acted on by a buyer
ASKS_A_MONTH = 9000
WAIT_COST = 6000.0  # a month's delay of a release that was ready
CURRENT_RATE = 0.88


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def pick():
    """One golden question of each kind the guide and graders separate,
    the first in the set's order."""
    qs = E.scored(E.golden())
    rs = E.responses("r1")
    lab = E.labels()
    tags = [
        (
            "right",
            lambda q, r, l: r["verdict"] == "correct"
            and not r["fault"]
            and q["kind"] == "carrier_claims",
        ),
        (
            "right, weight",
            lambda q, r, l: r["verdict"] == "correct"
            and not r["fault"]
            and q["kind"] == "avg_weight",
        ),
        (
            "no period",
            lambda q, r, l: r["fault"] == "missing"
            and q["kind"] != "avg_weight",
        ),
        (
            "no unit",
            lambda q, r, l: r["fault"] == "missing"
            and q["kind"] == "avg_weight",
        ),
        ("wrong figure", lambda q, r, l: r["verdict"] == "wrong_shown"),
        ("remark, number", lambda q, r, l: r["fault"] == "unsup_num"),
        ("remark, words", lambda q, r, l: r["fault"] == "unsup_text"),
        ("declined", lambda q, r, l: r["outcome"] == "declined"),
    ]
    got = []
    for t, f in tags:
        for q, r, l in zip(qs, rs, lab):
            if f(q, r, l):
                got.append((t, q, r, l))
                break
    return got


def ex1():
    rule("Exercise 34.1: eight answers, graded")
    print(
        f"{'case':<16}{'qid':<7}{'guide':<6}{'K':<6}{'T':<6}"
        f"{'code':<6}{'rubric':<8}{'model':<6}"
    )
    for t, q, r, (a, b, _) in pick():
        g = [f(q, r) for f in E.GRADERS.values()]
        print(
            f"{t:<16}{q['qid']:<7}{E.guide(q, r):<6}{a:<6}{b:<6}"
            f"{g[0]:<6}{g[1]:<8}{g[2]:<6}"
        )
    for t, q, r, _ in pick():
        out(f"{q['qid']}: {r['text']}", "       ")
    out(
        "K and T: Kasia's and Tomás's labels. The guide fails an answer "
        "that drops its period or unit, or says what the result does "
        "not support."
    )


def ex2():
    rule("Exercise 34.2: agreement is not kappa")
    adj = [x[2] for x in E.labels()]
    yes = ["pass"] * len(adj)
    po, pe, k = E.kappa(yes, adj)
    print(
        f"a grader that passes all {len(adj)}: agreement {100*po:.1f}%"
        f", kappa {k:.2f}"
    )
    qs = E.scored(E.golden())
    rs = E.responses("r1")
    for g in ("code", "model"):
        v = [E.GRADERS[g](q, r) for q, r in zip(qs, rs)]
        po, pe, k = E.kappa(v, adj)
        print(
            f"{g} grader: agreement {100*po:.1f}%, chance "
            f"{100*pe:.1f}%, kappa {k:.2f}"
        )
    ans = [i for i, q in enumerate(qs) if q["kind"] in E.ANSWERABLE]
    for g in ("code", "model"):
        v = [E.GRADERS[g](qs[i], rs[i]) for i in ans]
        po, pe, k = E.kappa(v, [adj[i] for i in ans])
        print(
            f"{g} grader, answerable only ({len(ans)}): agreement "
            f"{100*po:.1f}%, kappa {k:.2f}"
        )
    print(
        "\nmodel grader at other leniencies (share of wrong values it "
        "passes):"
    )
    for lean in (0.2, 0.5, 0.8, 1.0):
        v = [E.model_grader(q, r, lean) for q, r in zip(qs, rs)]
        po, pe, k = E.kappa(v, adj)
        print(f"  {lean:.1f}: agreement {100*po:.1f}%, kappa {k:.2f}")
    out(
        "When nine answers in ten pass, a grader that never fails "
        "anything agrees nine times in ten. Kappa says how much of the "
        "agreement is more than the base rate gives for free."
    )


def ex3():
    rule("Exercise 34.3: Chapter 3's question, sized")
    out(
        "handwritten fields needed to detect a drop in accuracy when "
        "reasoning is off (80% power, 5% level)"
    )
    print(
        f"{'fields differing':<18}"
        + "".join(f"{'drop ' + format(d, '.1%'):>12}" for d in DROPS)
    )
    for pd in DISAGREE:
        cells = []
        for d in DROPS:
            n = E.n_paired(d, pd)
            cells.append("-" if n is None else f"{n:,}")
        print(f"{pd:<18.0%}" + "".join(f"{c:>12}" for c in cells))
    print(
        f"\nweeks of Chapter 5's audit ({HANDWRITTEN_PER_WEEK} "
        "handwritten fields a week):"
    )
    for pd in DISAGREE:
        cells = []
        for d in DROPS:
            n = E.n_paired(d, pd)
            cells.append(
                "-"
                if n is None
                else f"{math.ceil(n / HANDWRITTEN_PER_WEEK)}"
            )
        print(f"{pd:<18.0%}" + "".join(f"{c:>12}" for c in cells))
    out(
        "Both runs read the same fields, so the test is paired; the "
        "share on which they differ is unknown until a pilot of a few "
        "hundred fields measures it."
    )


def p_ship(true, n, gate):
    """Chance that a set of n questions shows a Wilson lower bound at or
    above `gate`, when the release is right with probability `true`."""
    k0 = next(
        (k for k in range(n + 1) if E.wilson(k, n)[0] >= gate), n + 1
    )
    return (
        sum(
            math.comb(n, k) * true**k * (1 - true) ** (n - k)
            for k in range(k0, n + 1)
        ),
        k0,
    )


def ex4():
    rule("Exercise 34.4: Harrow & Pike, the chance a gate ships")
    print(
        f"Pantry golden set {PANTRY_N}; ship if the Wilson lower bound "
        "reaches the gate"
    )
    print(
        f"{'true rate':<11}"
        + "".join(f"{'gate ' + format(g, '.0%'):>12}" for g in GATES)
    )
    for t in TRUE_RATES:
        print(
            f"{t:<11.0%}"
            + "".join(
                f"{p_ship(t, PANTRY_N, g)[0]:>12.2f}" for g in GATES
            )
        )
    print(
        f"{'passes need':<11}"
        + "".join(
            f"{str(p_ship(0.9, PANTRY_N, g)[1]) + ' of 200':>12}"
            for g in GATES
        )
    )
    print(
        "\nexpected monthly cost against the current release "
        f"({CURRENT_RATE:.0%})"
    )
    print(
        f"{'true rate':<11}"
        + "".join(f"{'gate ' + format(g, '.0%'):>12}" for g in GATES)
    )
    for t in TRUE_RATES:
        cells = []
        for g in GATES:
            ps, _ = p_ship(t, PANTRY_N, g)
            extra = (CURRENT_RATE - t) * ASKS_A_MONTH * WRONG_COST
            if t >= CURRENT_RATE:
                cost = (1 - ps) * WAIT_COST
            else:
                cost = ps * extra
            cells.append(f"${cost:,.0f}")
        print(f"{t:<11.0%}" + "".join(f"{c:>12}" for c in cells))
    out(
        f"Assumed: {ASKS_A_MONTH:,} questions a month, ${WRONG_COST:.0f} "
        "for each wrong answer a buyer acts on, and "
        f"${WAIT_COST:,.0f} for each month a better release waits. A "
        "worse release that ships costs the extra wrong answers; a "
        "better one that is held costs the wait."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
