"""Chapter 18 worked exercises. Run: python -m westbrook_kit.ch18_exercises
Every number is computed from the kit's fixtures; nothing is a model."""
from . import ch15 as C15
from . import ch17 as L
from . import ch18 as M
from . import intake as I
from . import pagecorpus as P
from . import provlab as G
from . import rights as RT
from . import textquality as Q
from . import versions as V


def ex1():
    print("== Exercise 18.1: the same paper, new bytes")
    arr = P.make_arrivals(C15.corpus())
    first = {}
    rows = []
    for f, how in arr:
        if how == "original":
            first[f.content_id] = f
        elif how == "rescan":
            o = first[f.content_id]
            ta, tb = Q.file_tokens(o), Q.file_tokens(f)
            rows.append((o.sha() != f.sha(), ta == tb,
                         I.hamming(I.simhash(ta), I.simhash(tb)),
                         I.same_paper(ta, tb)))
    d = sorted(r[2] for r in rows)
    print(f"rescans {len(rows)}: new file hash {sum(r[0] for r in rows)}"
          f", identical text {sum(r[1] for r in rows)}")
    print(f"simhash distance: median {d[len(d) // 2]}, max {d[-1]}; "
          f"same identifiers {sum(r[3] for r in rows)}")


def ex2():
    print("== Exercise 18.2: the PSI by hand")
    ref = M.scores([f for w in M.weeks()[:2] for f in w])
    cur = M.scores(M.drift_weeks()[0][1])
    e = Q.EDGES
    print(f"{'bin':<12}{'ref':>7}{'week':>7}{'term':>8}")
    tot = 0.0
    for i in range(len(e) - 1):
        a = sum(e[i] <= x < e[i + 1] for x in ref) / len(ref)
        b = sum(e[i] <= x < e[i + 1] for x in cur) / len(cur)
        a, b = max(a, 1e-4), max(b, 1e-4)
        t = (b - a) * Q.math.log(b / a)
        tot += t
        print(f"{e[i]:.2f}-{min(e[i + 1], 1.0):.2f}  {a:>7.1%}{b:>7.1%}"
              f"{t:>8.3f}")
    print(f"PSI {tot:.3f}")


def ex3():
    print("== Exercise 18.3: a configuration's identity")
    a = dict(mode="raster", pad=5.0, detectors=["patterns", "lm"])
    b = dict(detectors=["patterns", "lm"], pad=5.0, mode="raster")
    c = dict(a, pad=2.0)
    for name, x in (("as written", a), ("reordered", b),
                    ("pad 2", c)):
        print(f"{name:<11} {V.policy_hash(x)}")


def ex4():
    print("== Exercise 18.4: two reads of one page")
    tot = {}
    one = None
    for pd in L.pds():
        if pd.page.kind == "born_digital":
            continue
        d = V.word_diff(G.text_of(G.read_words(pd)),
                        G.text_of(G.read_words(pd, "standin-v2")))
        for k, v in d.items():
            tot[k] = tot.get(k, 0) + v
        if one is None and d.get("replaced", 0) >= 3:
            one = (pd.page.doc_id, d)
    print(f"{one[0]}: {one[1]}")
    print("all OCR pages: " + ", ".join(f"{k} {v}" for k, v in
                                        sorted(tot.items())))


def ex5():
    print("== Exercise 18.5: erasure reach for a second subject")
    st, pages, _ = G.build()
    from collections import Counter
    cnt = Counter(p for pg in pages.values()
                  for p in L.printed(pg["pd"]))
    pid = [p for p, n in cnt.most_common(2)][1]
    docs, walk, search, _ = G.erasure_reach(pid)
    hold = {e for e in walk if G.holds(st, pages, e, pid)}
    print(f"subject {pid}: {len(docs)} pages, walk {len(walk)}, "
          f"hold {len(hold)}, search {len(search & hold)}")


def ex6():
    print("== Exercise 18.6: content ids for short values")
    phones = sorted({p.phone for p in L.PE.PEOPLE})
    space = RT.phone_space()

    def cid(x, key=None):
        return V.content_id(RT.normal_phone(x), "value", key)
    plain = {cid(x) for x in phones}
    keyed = {cid(x, V.KEY) for x in phones}
    table = {cid(c): c for c in space}
    print(f"plain ids of {len(phones)} phones reversed by "
          f"{len(space)} guesses: {sum(h in table for h in plain)}")
    print(f"keyed ids reversed without the key: "
          f"{sum(h in table for h in keyed)}")


def main():
    for f in (ex1, ex2, ex3, ex4, ex5, ex6):
        f()


if __name__ == "__main__":
    main()
