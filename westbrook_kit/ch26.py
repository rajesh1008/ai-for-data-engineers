"""Chapter 26 lab: finding what an assistant should read, and building
the context from it.

Run: python -m westbrook_kit.ch26
Sections: 1 the fixtures and three judged slices; 2 a lexical scorer;
3 four finders on the same queries; 4 three kinds of query, three
winners; 5 what each finder misses; 6 fusing ranked lists; 7 where a
filter runs; 8 how much context; 9 order and provenance; 10 a gate for
a retrieval change. No model and no search engine is called: the
vectors are the Chapter 25 stand-ins and every record is invented.
Assumptions: configs/ch26.yaml.
"""
import textwrap
from functools import lru_cache

import numpy as np

from . import ch25 as C
from . import retrieval as R
from . import vectors as V

K = 100          # candidates each finder hands to a fusion step


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


@lru_cache(maxsize=None)
def notes():
    return C.notes()


@lru_cache(maxsize=None)
def texts():
    return [n["text"] for n in notes()]


@lru_cache(maxsize=None)
def lines():
    return R.make_claim_lines(notes())


@lru_cache(maxsize=None)
def bm25(k1=1.2, b=0.75):
    return R.BM25(texts(), k1, b)


@lru_cache(maxsize=None)
def slices():
    qa, _ = C.judged("ngram-v1")
    return dict(A=qa, B=R.topic_queries(), C=R.id_queries(notes()))


@lru_cache(maxsize=None)
def qvec(slice_, model):
    qs = slices()[slice_]
    return V.embed([q["text"] for q in qs], model)


@lru_cache(maxsize=None)
def finder(name, slice_, k=K):
    """Ranked note indices, best first, one list per query."""
    qs = slices()[slice_]
    if name == "bm25":
        return [bm25().search(q["text"], k) for q in qs]
    if name in ("v1", "v2"):
        m = "ngram-" + name
        return V.exact(qvec(slice_, m), C.matrix(m), k)[0].tolist()
    if name == "struct":
        return [R.structured(q["text"], lines())[:k] for q in qs]
    if name == "rrf":
        a, b = finder("bm25", slice_), finder("v2", slice_)
        return [R.rrf([x, y]) for x, y in zip(a, b)]
    if name == "rrf3":
        a, b, c = (finder(f, slice_) for f in ("bm25", "v2", "struct"))
        return [R.rrf([x, y, z]) for x, y, z in zip(a, b, c)]
    if name == "route":
        r3, st = finder("rrf", slice_), finder("struct", slice_)
        return [s if q["text"].upper().startswith("PO-") else r
                for q, r, s in zip(qs, r3, st)]
    raise ValueError(name)


def rel_set(q):
    """Indices of the notes judged relevant to a query."""
    if "rel" in q:
        return q["rel"]
    lab = C.labels()
    if "wh" in q:
        cell = (q["topic"], q["wh"])
        return {j for j, x in enumerate(lab) if x == cell}
    topic = q["topic"]
    return {j for j, n in enumerate(notes()) if n["topic"] == topic}


def measure(slice_, rank, kind=None):
    """The slice's headline number, and R-precision for slice A.
    A: precision@10 and precision at R=60. B: precision@100 over the
    300 relevant notes (a finder that returns fewer scores the empty
    places as misses). C: share of queries whose first result is
    relevant, and whose first ten hold one."""
    qs = slices()[slice_]
    sel = [i for i, q in enumerate(qs) if kind in (None, q["kind"])]
    a, b = [], []
    for i in sel:
        rel, row = rel_set(qs[i]), rank[i]
        if slice_ == "A":
            a.append(sum(j in rel for j in row[:10]) / 10)
            b.append(sum(j in rel for j in row[:60]) / 60)
        elif slice_ == "B":
            a.append(sum(j in rel for j in row[:100]) / 100)
            b.append(len(row[:100]))
        else:
            a.append(float(bool(row[:1]) and row[0] in rel))
            b.append(float(any(j in rel for j in row[:10])))
    return float(np.mean(a)), float(np.mean(b))


def headline(name, slice_):
    return measure(slice_, finder(name, slice_))[0]


def s1():
    rule("1. fixtures: the notes, the claim lines and three slices")
    N, L, S = notes(), lines(), slices()
    coded = [l for l in L if l["reason"]]
    right = sum(l["reason"] == N[i]["topic"] for i, l in enumerate(L)
                if l["reason"])
    out(f"notes {len(N)}; claim lines {len(L)}; reason code filled "
        f"{len(coded)} ({len(coded) / len(L):.1%}), of those "
        f"correct {right} ({right / len(coded):.1%})")
    out(f"slice A: {len(S['A'])} queries naming a kind of event and a "
        f"site (Chapter 25's judged set)")
    out(f"slice B: {len(S['B'])} queries naming a kind of event only; "
        f"each topic has 300 relevant notes")
    out(f"slice C: {len(S['C'])} purchase-order numbers; relevant = "
        f"the notes that carry the number")
    dup = sum(len(rel_set(q)) > 1 for q in S["C"])
    print(f"slice C numbers carried by more than one note: {dup}")
    print("a query as each finder reads it:")
    q = S["A"][1]
    print(f"  query {q['text']!r}")
    print(f"  tokens {R.tokens(q['text'])}")
    print(f"  structured parse {R.parse_query(q['text'])}")


def s2():
    rule("2. a lexical scorer: BM25 on the notes")
    B = bm25()
    print(f"documents {B.n}, average length {B.avdl:.2f} tokens, "
          f"terms {len(B.post)}")
    print(f"{'term':>12}{'df':>7}{'idf':>8}")
    for w in ("stl-07", "pallet", "damaged", "crushed", "on", "the"):
        print(f"{w:>12}{len(B.post.get(w, ())):>7}{B.idf(w):>8.3f}")
    q = "crushed cartons at STL-07"
    s = B.scores(q)
    top = B.search(q, 5)
    print(f"query {q!r}: scores of the top five")
    for j in top:
        print(f"  {notes()[j]['id']} {s[j]:6.3f} "
              f"{notes()[j]['text'][:52]}")
    print("sweep of k1 and b, slice A precision@10 / precision at R:")
    print(f"{'k1':>6}{'b':>6}{'p@10':>8}{'P@R':>8}")
    qs = slices()["A"]
    for k1, b in ((0.0, 0.75), (1.2, 0.0), (1.2, 0.75), (1.2, 1.0),
                  (2.0, 0.75)):
        ix = bm25(k1, b)
        rk = [ix.search(q["text"], K) for q in qs]
        p, r = measure("A", rk)
        print(f"{k1:>6.1f}{b:>6.2f}{p:>8.3f}{r:>8.3f}")


def s3():
    rule("3. four finders, the same 100 judged queries (slice A)")
    print(f"{'finder':<22}{'p@10':>7}{'plain':>7}{'alt':>7}{'P@R':>7}")
    names = [("bm25", "lexical (BM25)"), ("v1", "vector, model v1"),
             ("v2", "vector, model v2"), ("struct", "structured query")]
    for f, label in names:
        rk = finder(f, "A")
        p, r = measure("A", rk)
        pl = measure("A", rk, "plain")[0]
        al = measure("A", rk, "alt")[0]
        print(f"{label:<22}{p:>7.3f}{pl:>7.3f}{al:>7.3f}{r:>7.3f}")
    st = finder("struct", "A")
    ans = sum(1 for r in st if r)
    print(f"structured query answered {ans} of 100; mean rows when "
          f"answered {np.mean([len(r) for r in st if r]):.1f}")
    qs = slices()["A"]
    for kind in ("plain", "alt"):
        n = sum(1 for q, r in zip(qs, st) if q["kind"] == kind and r)
        print(f"  answered, {kind} wording: {n} of 50")
    own = [sum(1 for j in rel_set(q) if q["text"].split(" at ")[0]
               in notes()[j]["text"]) for q in qs if q["kind"] == "alt"]
    out(f"alt queries: relevant notes (of 60) that use the query's own "
        f"words: mean {np.mean(own):.1f}, least {min(own)}, most "
        f"{max(own)}")


def s4():
    rule("4. three kinds of query, three winners")
    print(f"{'finder':<20}{'A p@10':>8}{'B p@100':>9}{'C hit@1':>9}")
    for f, label in (("bm25", "lexical"), ("v1", "vector v1"),
                     ("v2", "vector v2"), ("struct", "structured")):
        print(f"{label:<20}{headline(f, 'A'):>8.3f}"
              f"{headline(f, 'B'):>9.3f}{headline(f, 'C'):>9.3f}")
    print("slice B by wording (precision@100), and results returned:")
    print(f"{'finder':<14}{'plain':>8}{'alt':>8}{'returned':>10}")
    for f in ("bm25", "v1", "v2", "struct"):
        rk = finder(f, "B")
        pl = measure("B", rk, "plain")[0]
        al, ret = measure("B", rk, "alt")
        print(f"{f:<14}{pl:>8.3f}{al:>8.3f}{ret:>10.1f}")
    print("slice C, first ten hold a relevant note:")
    for f in ("bm25", "v1", "v2", "struct"):
        print(f"  {f:<8}{measure('C', finder(f, 'C'))[1]:.3f}")


def failed(slice_, name, kind, cut=0.5):
    """Indices of the queries of one kind on which a finder's first
    ten hold at most `cut` relevant notes (slice A)."""
    qs, rk = slices()[slice_], finder(name, slice_)
    return {i for i, q in enumerate(qs) if q["kind"] == kind and
            sum(j in rel_set(q) for j in rk[i][:10]) / 10 <= cut}


def s5():
    rule("5. what each finder misses")
    print("slice A: queries whose first ten hold half or fewer "
          "relevant notes:")
    print(f"{'finder':<10}{'plain':>7}{'alt':>6}")
    miss = {}
    for f in ("bm25", "v2", "struct", "rrf", "rrf3"):
        miss[f] = {k: failed("A", f, k) for k in ("plain", "alt")}
        print(f"{f:<10}{len(miss[f]['plain']):>7}"
              f"{len(miss[f]['alt']):>6}")
    lex, vec, st = (miss[f]["alt"] for f in ("bm25", "v2", "struct"))
    print(f"alt queries: lexical misses {len(lex)}, vector misses "
          f"{len(vec)}, both {len(lex & vec)}, all three "
          f"{len(lex & vec & st)}")
    out("slice B: alt-wording queries (30) whose first hundred hold "
        "half or fewer relevant notes:")
    qb = slices()["B"]
    for f in ("bm25", "v2", "rrf", "rrf3"):
        rk = finder(f, "B")
        n = sum(1 for i, q in enumerate(qb) if q["kind"] == "alt" and
                sum(j in rel_set(q) for j in rk[i][:100]) <= 50)
        print(f"  {f:<8}{n:>3}")
    L, N = lines(), notes()
    blank = sum(1 for ln in L if ln["reason"] is None)
    wrong = sum(1 for i, ln in enumerate(L)
                if ln["reason"] and ln["reason"] != N[i]["topic"])
    print(f"structured path: reason blank on {blank} of {len(L)} "
          f"lines, wrong on {wrong}")
    qs = slices()["A"]
    st_rk = finder("struct", "A")
    res = [i for i, r in enumerate(st_rk) if r]
    prec = np.mean([sum(j in rel_set(qs[i]) for j in st_rk[i][:10]) / 10
                    for i in res])
    cov = np.mean([sum(j in rel_set(qs[i]) for j in st_rk[i])
                   for i in res]) / 60
    out(f"  queries answered {len(res)}; precision of the first ten "
        f"{prec:.3f}; share of the cell's 60 notes returned {cov:.3f}")
    q = next(x for x in qs if x["kind"] == "alt")
    site = R.tokens(q["text"])[-1]
    bare = " ".join(w for w in R.tokens(q["text"]) if w != site)
    sc = bm25().scores(bare)
    hit = sum(sc[j] > 0 for j in rel_set(q))
    out(f"lexical, {q['text']!r}: without the site code the query "
        f"matches {hit} of the cell's 60 notes, and "
        f"{int((sc > 0).sum())} notes in all")


def s6():
    rule("6. fusing ranked lists")
    print("reciprocal rank fusion of lexical and vector v2, k = 60:")
    print(f"{'finder':<14}{'A p@10':>8}{'B p@100':>9}{'C hit@1':>9}")
    for f in ("bm25", "v2", "rrf", "rrf3"):
        print(f"{f:<14}{headline(f, 'A'):>8.3f}"
              f"{headline(f, 'B'):>9.3f}{headline(f, 'C'):>9.3f}")
    print("effect of the constant k and the window on slice B and A:")
    print(f"{'k':>5}{'window':>8}{'B p@100':>9}{'A p@10':>8}")
    for k, w in ((1, 100), (10, 100), (60, 100), (600, 100),
                 (60, 20), (60, 300)):
        row = []
        for sl in ("B", "A"):
            a = finder("bm25", sl, w)
            b = finder("v2", sl, w)
            rk = [R.rrf([x, y], k, w) for x, y in zip(a, b)]
            row.append(measure(sl, rk)[0])
        print(f"{k:>5}{w:>8}{row[0]:>9.3f}{row[1]:>8.3f}")
    bm, v2, hy = (finder(f, "A") for f in ("bm25", "v2", "rrf"))
    qs = slices()["A"]
    d = []
    for i, q in enumerate(qs):
        rel = rel_set(q)
        p = [np.mean([j in rel for j in r[i][:10]])
             for r in (bm, v2, hy)]
        d.append((p[2] - max(p[0], p[1]), q["text"]))
    d.sort()
    print("slice A, hybrid against the better single finder, per "
          "query:")
    print(f"  worse {sum(x < 0 for x, _ in d)}, same "
          f"{sum(x == 0 for x, _ in d)}, better "
          f"{sum(x > 0 for x, _ in d)}")
    x, t = d[0]
    print(f"  largest loss {x:+.1f}: {t!r}")


def s7():
    rule("7. where a filter runs")
    N = notes()
    qs = [q for q in slices()["B"]]
    rows = []
    for wh in ("STL-07", "CHI-04"):
        for stage in ("after", "before"):
            got, hit = [], []
            for q in qs:
                v = V.embed_one(q["text"], "ngram-v2")
                X = C.matrix("ngram-v2")
                if stage == "after":
                    ids = V.exact(v[None, :], X, 10)[0][0]
                    ids = [j for j in ids if N[j]["wh"] == wh]
                else:
                    ok = np.array([n["wh"] == wh for n in N])
                    s = np.where(ok, X @ v, -9)
                    ids = list(np.argsort(-s, kind="stable")[:10])
                got.append(len(ids))
                hit.append(sum(N[j]["topic"] == q["topic"]
                               for j in ids) / 10)
            rows.append((wh, stage, np.mean(got), np.mean(hit)))
    print(f"{'site':>8}{'filter':>8}{'results':>9}{'p@10':>8}")
    for wh, stage, g, h in rows:
        print(f"{wh:>8}{stage:>8}{g:>9.2f}{h:>8.3f}")
    out("a filter applied after the top ten leaves "
        f"{rows[0][2]:.1f} to {rows[2][2]:.1f} results of the ten "
        "asked for; applied before, all ten.")


def pack(q_i, finder_name, budget, order="rank", slice_="A",
         dedupe=True):
    ranked = finder(finder_name, slice_)[q_i]
    vers = table_version()
    return R.build_context(ranked, notes(), budget, order, lines(),
                           vers, finder_name, dedupe)


@lru_cache(maxsize=None)
def table_version():
    t = V.VectorTable("ngram-v2", "one note per row")
    t.refresh({n["id"]: (n["id"], n["text"]) for n in notes()})
    return t.version()


def s8():
    rule("8. how much context")
    qs = slices()["A"]
    print("slice A, hybrid, passages kept for a token budget "
          "(mean of 100):")
    print(f"{'budget':>7}{'passages':>10}{'relevant':>10}"
          f"{'tokens':>8}{'dupes':>7}")
    for budget in (150, 300, 600, 1200, 2400):
        n = rel = tok = dup = 0
        for i, q in enumerate(qs):
            ps, man = pack(i, "rrf", budget)
            r = rel_set(q)
            n += len(ps)
            rel += sum(p["idx"] in r for p in ps)
            tok += man["used"]
            dup += sum(1 for _, why in man["left_out"]
                       if why == "duplicate")
        m = len(qs)
        print(f"{budget:>7}{n / m:>10.1f}{rel / max(n, 1):>10.3f}"
              f"{tok / m:>8.0f}{dup / m:>7.2f}")
    print("slice A, alt wording only, share relevant by depth k of "
          "the hybrid list:")
    rk = finder("rrf", "A")
    alt = [i for i, q in enumerate(qs) if q["kind"] == "alt"]
    print(f"{'k':>5}" + "".join(f"{k:>7}" for k in (5, 10, 20, 40, 60)))
    vals = [np.mean([np.mean([j in rel_set(qs[i]) for j in rk[i][:k]])
                     for i in alt]) for k in (5, 10, 20, 40, 60)]
    print(f"{'p@k':>5}" + "".join(f"{v:>7.3f}" for v in vals))


def s9():
    rule("9. order and provenance")
    qs = slices()["B"]
    i = 1
    ranked = finder("rrf", "B")[i]
    ps, man = R.build_context(ranked, notes(), 400, "rank", lines(),
                              table_version(), "rrf")
    print(f"query {qs[i]['text']!r}: {len(ps)} passages in a budget "
          f"of 400, {man['used']} tokens used")
    for how in ("rank", "ends", "date"):
        ps2, _ = R.build_context(ranked, notes(), 400, how, lines(),
                                 table_version(), "rrf")
        pos = [p["rank"] for p in ps2]
        out(f"  order {how:<5} ranks in reading order: {pos}")
    print("the context as read, first two passages:")
    for row in R.render_context(ps[:2]).splitlines():
        out(row)
    out("provenance fields on a passage: " + str(
        sorted(k for k in ps[0] if k not in ("text", "idx"))))
    N = notes()
    ok = all(V.text_hash(N[p["idx"]]["text"]) == p["hash"] for p in ps)
    print(f"every passage resolves to its source with the same hash: "
          f"{ok}")
    print(f"citations [1, 3, {len(ps) + 1}] outside the context: "
          f"{R.check_citations([1, 3, len(ps) + 1], ps)}")
    print(f"left out of the context: {man['left_out'][:3]}")


def s10():
    rule("10. a gate for a retrieval change")
    base = {s: headline("rrf", s) for s in "ABC"}
    rows = [("lexical only", "bm25"), ("vector v2 only", "v2"),
            ("hybrid + structured", "rrf3")]
    print(f"{'candidate':<22}{'A':>7}{'B':>7}{'C':>7}  verdict")
    print(f"{'current: hybrid':<22}" + "".join(f"{base[s]:>7.3f}"
                                              for s in "ABC"))
    for label, f in rows:
        cand = {s: headline(f, s) for s in "ABC"}
        ok, why = R.retrieval_gate(base, cand)
        print(f"{label:<22}" + "".join(f"{cand[s]:>7.3f}"
                                       for s in "ABC")
              + ("  pass" if ok else "  fail"))
        for w in why:
            out("    - " + w)


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
