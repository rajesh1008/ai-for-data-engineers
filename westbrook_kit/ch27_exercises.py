"""Chapter 27 worked exercises.

Run: python -m westbrook_kit.ch27_exercises
27.1 how long a wiki page may be trusted; 27.2 how many copies it takes
for a majority to be wrong; 27.3 how deep a search must go before a
filter; 27.4 whether the gain of authority over newest is more than
the noise of 240 facts. No model is called; every record is invented
(configs/ch27.yaml).
"""
import random

import numpy as np

from . import authority as A
from . import ch27 as L
from . import ch26 as L26


def head(t):
    print(f"\n{'=' * 8} {t}")


def ex1():
    head("Exercise 27.1: how long a wiki page may be trusted")
    ps, cut = L.without_top()
    print(f"{'wiki limit (days)':<20}{'right':>6}{'wrong':>7}"
          f"{'flagged':>9}")
    for lim in (30, 60, 90, 180, 365, 1000):
        lm = dict(wiki=lim, runbook=lim, onboarding=lim)
        right = wrong = flag = 0
        g = A.by_fact(ps)
        for f in cut:
            r = A.resolve(g.get(f["fid"], []), limits=lm)
            if r["status"] in ("none", "conflict", "unconfirmed"):
                flag += 1
            elif r["value"] == f["truth"]:
                right += 1
            else:
                wrong += 1
        print(f"{lim:<20}{right:>6}{wrong:>7}{flag:>9}")
    print(f"facts without a top-tier passage {len(cut)}")


def ex2():
    head("Exercise 27.2: copies against a majority")
    F = L.facts()
    amended = [f for f in F if f["mode"] == "amended"]
    g = A.by_fact(L.passages())
    print(f"{'stale copies added':<20}{'majority':>10}{'authority':>11}")
    for k in (0, 1, 2, 3, 4, 6):
        maj = auth = 0
        for f in amended:
            ps = list(g[f["fid"]])
            ps = [p for p in ps if p["value"] != f["v0"]
                  or p["tier"] == 1]
            ps += [dict(pid=f"C{j}", fid=f["fid"], source="wiki",
                        tier=3, written=A.AS_OF, eff=A.AS_OF,
                        value=f["v0"], text="copy") for j in range(k)]
            maj += A.pick(ps, "majority") == f["truth"]
            auth += A.resolve(ps)["value"] == f["truth"]
        print(f"{k:<20}{maj / len(amended):>10.3f}"
              f"{auth / len(amended):>11.3f}")
    print(f"amended facts {len(amended)}")


def ex3():
    head("Exercise 27.3: depth before the filter")
    ix = L26.bm25()
    lab = L.labels()
    qs = L26.slices()["A"]
    print(f"{'search depth':<14}{'entitled results of 10 wanted':>31}")
    for depth in (10, 15, 20, 30, 50):
        tot = 0
        for q in qs:
            top = ix.search(q["text"], depth)
            tot += min(10, sum(A.entitled(set(), lab[i]) for i in top))
        print(f"{depth:<14}{tot / len(qs):>31.2f}")
    print(f"queries {len(qs)}, handler grants none")


def ex4():
    head("Exercise 27.4: is authority better than newest, or noise")
    F, P = L.facts(), L.passages()
    g = A.by_fact(P)
    a, b = [], []
    for f in F:
        ps = g[f["fid"]]
        t = f["truth"]
        r = A.resolve(ps)
        a.append(float(r["status"] == "ok" and r["value"] == t))
        b.append(float(A.pick(ps, "newest") == t and t is not None))
    a, b = np.array(a), np.array(b)
    rng = random.Random(278)
    n = len(F)
    d = []
    for _ in range(1000):
        i = [rng.randrange(n) for _ in range(n)]
        d.append(float((a[i] - b[i]).mean()))
    lo, hi = np.percentile(d, [2.5, 97.5])
    print(f"authority {a.mean():.3f}, newest {b.mean():.3f}, "
          f"difference {a.mean() - b.mean():+.3f}")
    print(f"95% interval over {n} facts: {lo:+.3f} to {hi:+.3f}")
    print(f"facts where only authority is right: "
          f"{int(((a == 1) & (b == 0)).sum())}; only newest: "
          f"{int(((a == 0) & (b == 1)).sum())}")


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
