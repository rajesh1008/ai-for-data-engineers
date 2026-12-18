"""Chapter 26 worked exercises.

Run: python -m westbrook_kit.ch26_exercises
26.1 the analyser decides what a lexical query can find; 26.2 the
window and constant of rank fusion; 26.3 where a context stops being
worth its tokens; 26.4 whether a difference between two finders is
more than the noise of the judged set. No model is called; every
record is invented (configs/ch26.yaml).
"""
import random

import numpy as np

from . import ch26 as L
from . import retrieval as R


def head(t):
    print(f"\n{'=' * 8} {t}")


def ex1():
    head("Exercise 26.1: the analyser and a bare order number")
    N = L.notes()
    qs = L.slices()["C"]
    print(f"{'analyser':<22}{'full PO':>9}{'digits only':>13}")
    for label, an in (("keep hyphens", R.tokens),
                      ("split at hyphens", R.tokens_split)):
        ix = R.BM25(L.texts(), analyser=an)
        row = []
        for strip in (False, True):
            hit = 0
            for q in qs:
                t = q["text"].split("-")[1] if strip else q["text"]
                top = ix.search(t, 1)
                hit += bool(top) and top[0] in q["rel"]
            row.append(hit / len(qs))
        print(f"{label:<22}{row[0]:>9.2f}{row[1]:>13.2f}")
    print(f"notes {len(N)}, queries {len(qs)}")


def ex2():
    head("Exercise 26.2: window and constant of rank fusion")
    print(f"{'k':>4}{'window':>8}{'A p@10':>8}{'A P@R':>8}")
    for k in (10, 60):
        for w in (10, 30, 100):
            a = L.finder("bm25", "A", w)
            b = L.finder("v2", "A", w)
            rk = [R.rrf([x, y], k, w) for x, y in zip(a, b)]
            p, r = L.measure("A", rk)
            print(f"{k:>4}{w:>8}{p:>8.3f}{r:>8.3f}")


def ex3():
    head("Exercise 26.3: where a context stops paying")
    qs = L.slices()["A"]
    alt = [i for i, q in enumerate(qs) if q["kind"] == "alt"]
    print(f"{'budget':>7}{'passages':>10}{'relevant':>10}")
    stop = None
    for budget in range(100, 1301, 200):
        n = rel = 0
        for i in alt:
            ps, _ = L.pack(i, "rrf", budget)
            n += len(ps)
            rel += sum(p["idx"] in L.rel_set(qs[i]) for p in ps)
        share = rel / n
        print(f"{budget:>7}{n / len(alt):>10.1f}{share:>10.3f}")
        if stop is None and share < 0.9:
            stop = budget
    print(f"first budget with under 90% relevant passages: {stop}")


def ex4():
    head("Exercise 26.4: is hybrid worse than lexical, or is it noise")
    rng = random.Random(263)
    for sl, a, b, k in (("A", "rrf", "bm25", 10),
                        ("B", "rrf", "bm25", 100)):
        qs = L.slices()[sl]
        ra, rb = L.finder(a, sl), L.finder(b, sl)
        d = np.array([(sum(j in L.rel_set(q) for j in x[:k])
                       - sum(j in L.rel_set(q) for j in y[:k])) / k
                      for q, x, y in zip(qs, ra, rb)])
        boots = []
        for _ in range(1000):
            pick = [d[rng.randrange(len(d))] for _ in d]
            boots.append(float(np.mean(pick)))
        boots.sort()
        lo, hi = boots[25], boots[974]
        edge = "excludes" if lo > 0 or hi < 0 else "includes"
        print(f"slice {sl}: mean difference {d.mean():+.3f}, 95% "
              f"interval\n    {lo:+.3f} to {hi:+.3f} ({edge} 0)")


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
