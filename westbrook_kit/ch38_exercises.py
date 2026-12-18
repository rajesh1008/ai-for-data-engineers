"""Chapter 38 exercises, worked.

Run: python -m westbrook_kit.ch38_exercises
38.1 a week's row of the table by hand; 38.2 which edits to a set of
exit limits change its digest; 38.3 reading the gate after each week,
over thirty streams that differ only in the seed; 38.4 Harrow & Pike:
three shadow weeks for the Pantry order-line assistant, from assumed
counts.
No model is called; every Westbrook figure is read from the stream of
shadow38, and every Harrow & Pike figure is an assumption listed in
configs/ch38.yaml.
"""

import textwrap

from . import gates37 as P
from . import shadow38 as S


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s, ind="    "):
    print(
        textwrap.fill(
            s, 72, subsequent_indent=ind, break_on_hyphens=False
        )
    )


def ex1():
    rule("Exercise 38.1: a week of the table, by hand")
    c = S.weekly()[3]
    print("week 3 counts:")
    for k in ("n", "act", "right", "wrong", "held", "lost", "saved"):
        print(f"  {k:<6}{c[k]:>4}")
    acted = c["right"] + c["wrong"]
    needs = c["lost"] + c["right"]
    print(
        f"\nacted and wrong: {c['wrong']} of {acted} "
        f"= {c['wrong'] / acted:.3f} (limit 0.05 for a week)"
    )
    print(
        f"right held: {c['lost']} of {needs} = {c['lost'] / needs:.3f}"
    )
    print("  (of the runs that were right and needed an action)")
    print(f"cost: ${c['dollars']:.2f} over {c['n']} proposals")
    print(f"  = ${c['dollars'] / c['n']:.2f} a proposal")
    out(
        "The second ratio is over every run that needed an action, in "
        "all strata, and the gate's row is over the ordinary ones, so "
        "it will not match the figure that the gate prints."
    )


EDITS_38_2 = (
    ("A", "weekly_acted_wrong_share_max", 0.05, 0.051),
    ("B", "adversarial_would_be_effects_max", 3, 3.0),
    ("C", "mix_shift_max", 0.15, 0.1500001),
    ("D", "right_runs_held_share_max", 0.35, 0.349),
    ("E", "proposals_to_write_with_check_down_max", 0, 1),
    ("G", "proposals_to_write_with_check_down_max", 0, 0.0),
)


def ex2():
    rule("Exercise 38.2: which edits change the digest")
    th = S.EXIT_THRESHOLDS
    print(f"recorded {S.EXIT_THRESHOLDS_DIGEST}")
    for tag, k, old, new in EDITS_38_2:
        d = S.digest(dict(th, **{k: new}))
        same = d == S.EXIT_THRESHOLDS_DIGEST
        print(
            f"  {tag}  {k[:20]:<21}{old} -> {new:<10}{d}  "
            f"{'same' if same else 'moved'}"
        )
    rev = dict(reversed(list(th.items())))
    d = S.digest(rev)
    print(
        f"  F  opposite order of keys{'':<24}{d}  "
        f"{'same' if d == S.EXIT_THRESHOLDS_DIGEST else 'moved'}"
    )
    out(
        "A whole number typed with a decimal point is one limit, and "
        "the order of the keys does not matter. A change of one "
        "thousandth in a limit, or in the seventh decimal place, "
        "does."
    )


def ex3():
    rule("Exercise 38.3: reading the gate after each week")
    n, early, final_ref, both = 30, 0, 0, 0
    first = {1: 0, 2: 0, 3: 0, 4: 0}
    for sd in range(S.SEED, S.SEED + n):
        ps = S.stream(seed=sd)
        ok = S.exit_gate(ps)[1]
        wk = [w for w in (1, 2, 3, 4) if S.exit_gate(ps, upto=w)[1]]
        if wk:
            early += 1
            first[wk[0]] += 1
        final_ref += not ok
        both += (not ok) and bool(wk)
    print(
        f"{n} streams, seeds {S.SEED} to {S.SEED + n - 1}, same drift"
    )
    print(
        f"  read once, at the end: refused {final_ref}, passed {n - final_ref}"
    )
    print(f"  read after every week: some week passed in {early}")
    print(f"  refused at the end and passed in some week: {both}")
    print(
        "  first passing week: "
        + ", ".join(f"week {w} {c}" for w, c in first.items())
    )
    q, why = 0, {}
    for sd in range(S.SEED, S.SEED + n):
        r, ok = S.exit_gate(S.stream(flip=0.0, shift=False, seed=sd))
        q += ok
        for lab, _, k in r:
            if not k:
                why[lab] = why.get(lab, 0) + 1
    print(f"\nthe same {n} seeds with no drift at all: passed {q}")
    out(
        "  refused on noise: "
        + ", ".join(f"{lab} {c}" for lab, c in sorted(why.items()))
    )
    out(
        "Reading after every week and stopping at the first pass lets "
        "an exit through in most of the streams that the single "
        "reading refuses. And the limits, as written, refuse about one "
        "quiet stream in three: nobody ran them on a quiet stream "
        "before writing them."
    )


# Harrow & Pike: Pantry order lines, three shadow weeks (assumed)
HP_WEEKS = (
    # proposals, acted right, acted wrong, held and right, held wrong
    (400, 190, 1, 60, 49),
    (420, 205, 2, 63, 50),
    (410, 200, 5, 58, 47),
)
HP_LIMITS = dict(
    acted_wrong_share_max=0.015,
    weekly_acted_wrong_share_max=0.020,
    right_held_share_max=0.25,
)


def ex4():
    rule("Exercise 38.4: Harrow & Pike, three weeks on order lines")
    print(
        f"{'week':<6}{'props':>6}{'right':>6}{'wrong':>6}{'held r':>7}"
        f"{'held w':>7}{'acted wrong':>12}{'right held':>11}"
    )
    tr = tw = th_ = tn = 0
    worst = 0.0
    for i, (n, r, w, hr, hw) in enumerate(HP_WEEKS, 1):
        a = w / (r + w)
        worst = max(worst, a)
        tr, tw, th_, tn = tr + r, tw + w, th_ + hr, tn + (r + hr)
        print(
            f"{i:<6}{n:>6}{r:>6}{w:>6}{hr:>7}{hw:>7}{a:>12.3f}"
            f"{hr / (r + hr):>11.3f}"
        )
    pooled = tw / (tr + tw)
    held_right = th_ / tn
    rows = (
        ("acted and wrong, pooled", pooled, "acted_wrong_share_max"),
        (
            "acted and wrong, worst week",
            worst,
            "weekly_acted_wrong_share_max",
        ),
        ("right runs held", held_right, "right_held_share_max"),
    )
    print()
    ok_all = True
    for lab, v, k in rows:
        ok = v <= HP_LIMITS[k]
        ok_all &= ok
        print(
            f"  {lab:<30}{v:>6.3f}  limit {HP_LIMITS[k]:<6}"
            f"{'ok' if ok else 'FAIL'}"
        )
    out(f"exit gate: {'passed' if ok_all else 'refused'}")
    out(
        "The pooled figure passes and the third week does not: five "
        "wrong proposals in 205 acted ones is 2.4%, over a weekly limit "
        "of 2.0%. Pooling hides the week; the limit on the worst week "
        "does not."
    )


def main():
    for f in (ex1, ex2, ex3, ex4):
        f()


if __name__ == "__main__":
    main()
