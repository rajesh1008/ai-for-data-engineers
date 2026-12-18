"""Chapter 21 worked exercises.

Run: python -m westbrook_kit.ch21_exercises
21.1 the same explanations, read against the reviewed rule; 21.2
which tests fail which candidates; 21.3 how large a sample shows the
clock defect; 21.4 checking a review's comments by running them.
No model is called; every assistant output is a book fixture.
"""
import textwrap

from . import assist as A


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


def ex1():
    print("\nExercise 21.1: the explanations, against the reviewed "
          "rule (T1C)")
    for e, (_, claims) in A.EXPLANATIONS.items():
        a = A.check_claims(claims, A.t1_numeric)
        c = A.check_claims(claims, A.t1_anchored)
        flips = [x[0] for x, y in zip(a, c) if x[1] != y[1]]
        out(f"{e}: true of T1A {sum(x[1] for x in a)} of {len(a)}, "
            f"true of T1C {sum(y[1] for y in c)} of {len(c)}")
        for f in flips:
            out(f"  changes: {f}")
    b = A.behaviour(A.t1_anchored)
    out("T1C removes: " + ", ".join(k for k, v in b.items()
                                    if v == "removed"))


def ex2():
    print("\nExercise 21.2: which tests fail which candidates")
    for name, kills in A.kill_matrix():
        k = sum(x for _, x in kills)
        out(f"{name}: fails {k} of {len(kills)} defective "
            f"candidates (" + ", ".join(
                f"{c} {'fails' if x else 'passes'}"
                for c, x in kills) + ")")
    rows = A.ladder()
    bad = [r for r in rows if r["defect"]]
    q = sum(any(r[x] is False for x, _, _ in A.QUESTIONS)
            for r in bad)
    out(f"the six review questions as probes: fail {q} of {len(bad)}")


def ex3():
    print("\nExercise 21.3: how large a sample shows the clock defect")
    res, trials = A.detection()
    sizes = sorted({n for _, n in res})
    print(f"  {'Ridgeway share':>14}" + "".join(f"{n:>8,}"
                                                for n in sizes))
    for s in sorted({s for s, _ in res}):
        print(f"  {s:>14.0%}" + "".join(
            f"{res[(s, n)]:>5}/{trials}" for n in sizes))
    out("cells: samples (of 20, each a different seed) in which T2A "
        "differs from the trusted answer; columns: orders in the "
        "sample")


CHECKABLE = {
    "Seven to nine characters may also match long seal numbers":
        (("seal number",), "removed"),
    "The pattern matches the seven digits after WB- and PO-, so "
    "both keys are removed": (("order ref", "purchase order"),
                              "removed"),
    "Split references survive by accident, not design":
        (("order ref split",), "kept"),
    "Dates such as 2026-12-14 will be boxed as well":
        (("date",), "removed"),
}


def ex4():
    print("\nExercise 21.4: running a review's comments")
    b = A.behaviour(A.t1_numeric)
    n = ok = 0
    for k, (_, cs) in A.REVIEWS.items():
        for text, tag in cs:
            if text in CHECKABLE:
                ks, says = CHECKABLE[text]
                t = all(b[x] == says for x in ks)
                n += 1
                ok += t
                out(f"  {k}: {'true ' if t else 'FALSE'} {text}")
    out(f"comments that make a claim a probe can check: {n} of "
        f"{sum(len(cs) for _, cs in A.REVIEWS.values())}; true {ok}")


def main():
    ex1()
    ex2()
    ex3()
    ex4()


if __name__ == "__main__":
    main()
