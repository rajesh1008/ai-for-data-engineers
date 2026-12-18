"""Chapter 25 worked exercises.

Run: python -m westbrook_kit.ch25_exercises
25.1 how many numbers a vector needs; 25.2 lists and probes for an
inverted-file index; 25.3 a filter applied after the approximate
search; 25.4 how large a judged set must be to see a model change.
No model is called; every record is invented (configs/ch25.yaml).
"""
import numpy as np

from . import ch25 as C
from . import vectors as V


def head(t):
    print(f"\n{'=' * 8} {t}")


def ex1():
    head("Exercise 25.1: how many numbers per vector (exact search)")
    qs = V.make_queries()
    texts = [n["text"] for n in C.notes()]
    print(f"{'numbers':>8}{'bytes':>8}{'p@10':>8}{'R-prec':>8}")
    for d in (16, 32, 64, 128, 256, 512):
        X = np.array([V.embed_one(t, "ngram-v1", d) for t in texts])
        Q = np.array([V.embed_one(q["text"], "ngram-v1", d)
                      for q in qs])
        ids = V.exact(Q, X, 10)[0]
        full = V.exact(Q, X, 60)[0]
        print(f"{d:>8}{d * 4:>8}"
              f"{V.precision_at_k(ids, qs, C.labels()):>8.3f}"
              f"{V.r_precision(full, qs, C.labels()):>8.3f}")


def ex2():
    head("Exercise 25.2: lists and probes (recall@10 of 0.95 or more)")
    X = C.matrix()
    n = len(X)
    idx = V.similar_queries(n)
    truth = V.drop_self(V.exact(X[idx], X, 11)[0], idx)
    print(f"{'lists':>6}{'probes':>8}{'recall':>8}{'distances':>11}"
          f"{'% of n':>8}")
    for nl in (16, 32, 64, 128):
        ix = V.IVF(X, nl)
        for p in range(1, nl + 1):
            f, cost = ix.search_all(X[idx], 11, p)
            r = V.recall_at_k(V.drop_self(f, idx), truth)
            if r >= 0.95:
                break
        print(f"{nl:>6}{p:>8}{r:>8.3f}{cost:>11,.0f}"
              f"{100 * cost / n:>8.1f}")


def ex3():
    head("Exercise 25.3: a warehouse filter after the search")
    X = C.matrix()
    N = C.notes()
    keep = np.array([n["wh"] == "STL-07" for n in N])
    idx = [i for i in V.similar_queries(len(N), 200)
           if N[i]["wh"] != "STL-07"]
    ix = C.indexes()["hnsw"]
    print(f"rows passing the filter: {keep.sum()} of {len(N)} "
          f"({100 * keep.mean():.0f}%); queries {len(idx)}")
    print(f"{'search':26}{'rows returned of 10':>21}")
    for ef in (40, 200):
        got = []
        for i in idx:
            ids = ix.search(X[i], max(ef, 10), ef)[0]
            got.append(min(10, int(sum(keep[j] for j in ids))))
        print(f"{'hnsw ef ' + str(ef) + ', filter after':26}"
              f"{np.mean(got):>21.2f}")
    got = []
    for i in idx:
        s = X[keep] @ X[i]
        got.append(min(10, len(s)))
    print(f"{'filter first, exact':26}{np.mean(got):>21.2f}")


def boot(a, b, seed=257, reps=1000):
    rs = np.random.RandomState(seed)
    d = np.array(b) - np.array(a)
    m = [d[rs.randint(0, len(d), len(d))].mean() for _ in range(reps)]
    return d.mean(), np.percentile(m, 2.5), np.percentile(m, 97.5)


per_query = C.per_query


def ex4():
    head("Exercise 25.4: how many judged queries to see v2 against v1")
    p1, r1 = per_query("ngram-v1")
    p2, r2 = per_query("ngram-v2")
    print(f"{'queries':>8}{'metric':>10}{'v2 - v1':>9}"
          f"{'95% interval':>20}")
    for n in (100, 50, 25):
        for name, a, b in (("p@10", p1, p2), ("R-prec", r1, r2)):
            m, lo, hi = boot(a[:n], b[:n])
            print(f"{n:>8}{name:>10}{m:>+9.3f}  [{lo:+.3f}, {hi:+.3f}]")


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
