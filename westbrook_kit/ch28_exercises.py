"""Chapter 28 worked exercises.

Run: python -m westbrook_kit.ch28_exercises
28.1 where to put the thresholds; 28.2 what stops one wrong link from
merging two carriers; 28.3 how deep a search must go to answer a
two-hop question; 28.4 how fast a key map goes stale. No model is
called; every record is invented (configs/ch28.yaml).
"""
import random
import textwrap
from collections import Counter

from . import entities as E
from . import graphqa as G
from . import ch28 as L


def head(t):
    print(f"\n{'=' * 8} {t}")


def ex1():
    head("Exercise 28.1: where to put the thresholds")
    S = L.setup()
    held = S.held
    by = {r["rid"]: r for r in held}
    tp = E.true_pairs(list(by), by)
    print(f"{'auto at':>8}{'auto':>6}{'band':>6}{'looked':>7}"
          f"{'P auto':>8}{'R auto':>8}{'P rev':>7}{'R rev':>7}"
          f"{'mixed':>6}")
    for hi in (0.5, 0.9, 0.99, 0.999, 0.9999):
        lo = min(0.5, hi / 2)
        a = E.resolve_records(held, S.model, hi, lo, False)
        b = E.resolve_records(held, S.model, hi, lo, True)
        pa = E.pair_scores(None, E.cluster_pairs(a[0]), tp)
        pb = E.pair_scores(None, E.cluster_pairs(b[0]), tp)
        print(f"{hi:>8}{len(a[1]):>6}{len(a[2]):>6}{b[3]:>7}"
              f"{pa[0]:>8.3f}{pa[1]:>8.3f}{pb[0]:>7.3f}{pb[1]:>7.3f}"
              f"{E.cluster_stats(b[0], by)[1]:>6}")
    print(f"true pairs {len(tp)} among {len(held)} records")


def ex2():
    head("Exercise 28.2: one wrong link, two carriers merged")
    S = L.setup()
    held = S.held
    by = {r["rid"]: r for r in held}
    tp = E.true_pairs(list(by), by)
    print(f"{'rule':<34}{'prec':>6}{'recall':>8}{'mixed':>6}"
          f"{'wrong':>6}")

    def show(name, cl):
        p, r, _ = E.pair_scores(None, E.cluster_pairs(cl), tp)
        n, mixed, wrong = E.cluster_stats(cl, by)
        print(f"{name:<34}{p:>6.3f}{r:>8.3f}{mixed:>6}{wrong:>6}")

    for fld in ("mc", "phone"):
        match = {(a["rid"], b["rid"]) for i, a in enumerate(held)
                 for b in held[i + 1:] if a[fld] and a[fld] == b[fld]}
        show(f"same {fld} means same carrier",
             E.cluster([r["rid"] for r in held], sorted(match)))
    show("FS auto, 0.99 (no review)",
         E.resolve_records(held, S.model, 0.99, 0.5, False)[0])
    show("FS loose 0.80, with review",
         E.resolve_records(held, S.model, 0.80, 0.3, True)[0])
    show("  and one TMS record per cluster",
         E.resolve_records(held, S.model, 0.80, 0.3, True,
                           cannot=("tms", "contract"))[0])
    shared = Counter(r["phone"] for r in held if r["phone"]
                     and r["system"] == "contract")
    owners = {}
    for r in held:
        if r["phone"]:
            owners.setdefault(r["phone"], set()).add(r["truth"])
    print(f"phone numbers shared by two carriers in this half: "
          f"{sum(1 for v in owners.values() if len(v) > 1)}")


def ex3():
    head("Exercise 28.3: how deep must the search go")
    S = L.setup()
    N = S.search()
    qs = [q for q in L.questions() if q[0] == 2]
    g = L.graphs()["er"]
    print(f"{'notes read':>10}{'precision':>11}{'recall':>8}{'F1':>7}")
    for k in (5, 10, 20, 50, 100, 200):
        P, Rc, F = [], [], []
        for _, item, text in qs:
            truth = G.truth_sets(S, 2, item)
            got = {N.notes[i]["carrier"] for i in N.rank(text, k)}
            tp = len(got & truth)
            P.append(tp / len(got) if got else 0)
            Rc.append(tp / len(truth))
            F.append(G.f1(got, truth))
        n = len(qs)
        print(f"{k:>10}{sum(P) / n:>11.3f}{sum(Rc) / n:>8.3f}"
              f"{sum(F) / n:>7.3f}")
    P, Rc, F = [], [], []
    for _, item, text in qs:
        truth = G.truth_sets(S, 2, item)
        got = S.true_of(G.graph_answer(g, S, 2, item, "er"))
        tp = len(got & truth)
        P.append(tp / len(got))
        Rc.append(tp / len(truth))
        F.append(G.f1(got, truth))
    n = len(qs)
    print(f"{'graph':>10}{sum(P) / n:>11.3f}{sum(Rc) / n:>8.3f}"
          f"{sum(F) / n:>7.3f}")
    print(f"{n} two-hop questions; the question is the query")


def new_record(S, rng, k):
    """A string nobody has seen: a fresh typo or abbreviation of a
    carrier's name, as a rate confirmation would carry it."""
    car = S.w["carriers"][k]
    base = car["base"]
    f, s = base.split()
    nm = rng.choice([E.typo(rng, base), f"{f} {s[:2]}.", f"{f} {s}, Inc.",
                     f"{base.upper()[:-1]}", f"{f[:-1]} {s}"])
    ref = S.by[car["contract"][0]]
    return dict(rid=f"W{rng.randrange(10 ** 6)}", system="ratecon",
                name=nm, code=None, truth=car["cid"],
                mc=ref["mc"] if rng.random() < 0.85 else None,
                phone=ref["phone"] if rng.random() < 0.9 else None,
                city=ref["city"] if rng.random() < 0.8 else None)


def ex4(seed=286, per_week=6):
    head("Exercise 28.4: how fast a key map goes stale")
    S = L.setup()
    rng = random.Random(seed)
    known = {E.norm(r["name"]) for r in S.car}
    pool = list(S.car)
    seen = Counter()
    print(f"{'week':>5}{'new':>6}{'key map':>9}{'ER auto':>9}"
          f"{'ER review':>10}{'ER wrong':>9}{'unplaced':>9}")
    new = []
    for week in range(1, 27):
        for _ in range(per_week):
            new.append(new_record(S, rng, rng.randrange(60)))
        if week not in (1, 4, 13, 26):
            continue
        km = auto = rev = wrong = lost = 0
        for r in new:
            if E.norm(r["name"]) in S.km and \
                    S.km[E.norm(r["name"])] == r["truth"]:
                km += 1
            best, bt = 0.0, None
            for o in pool:
                if E.block_keys(o) & E.block_keys(r):
                    p = E.FS.prob(S.model.weight(r, o))
                    if p > best:
                        best, bt = p, o["truth"]
            if best >= 0.99 and bt == r["truth"]:
                auto += 1
            elif best >= 0.99:
                wrong += 1
            elif best > 0.5:
                rev += 1
            else:
                lost += 1
        print(f"{week:>5}{len(new):>6}{km:>9}{auto:>9}{rev:>10}"
              f"{wrong:>9}{lost:>9}")
    print(f"{per_week} new strings a week, assumed; {len(known)} "
          "known at the start")
    print(textwrap.fill(
        "columns: strings placed on the right carrier by the key map, "
        "or by the scorer automatically, sent to review, placed on the "
        "wrong carrier, or not placed", 72, subsequent_indent="    "))


def main():
    for e in (ex1, ex2, ex3, ex4):
        e()


if __name__ == "__main__":
    main()
