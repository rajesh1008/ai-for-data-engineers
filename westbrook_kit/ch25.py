"""Chapter 25 lab: embeddings, vector indexes and search, from first
principles.

Run: python -m westbrook_kit.ch25
Sections: 1 the fixtures; 2 what an embedding is; 3 distances in many
dimensions; 4 exact search and what it costs; 5 three approximate
indexes against the exact answer; 6 recall against what the task
needs; 7 when the model changes; 8 chunking; 9 the vector table, its
versions and its lineage; 10 a release gate. No model is called: the
embeddings are hashed-n-gram stand-ins and every record is invented.
Assumptions: configs/ch25.yaml.
"""
import textwrap
from functools import lru_cache

import numpy as np

from . import vectors as V


def rule(t):
    print(f"\n{'=' * 8} {t}")


def out(s):
    print(textwrap.fill(s, 72, subsequent_indent="    ",
                        break_on_hyphens=False))


@lru_cache(maxsize=None)
def notes():
    return V.make_notes()


@lru_cache(maxsize=None)
def labels():
    return [(n["topic"], n["wh"]) for n in notes()]


@lru_cache(maxsize=None)
def matrix(model="ngram-v1"):
    return V.embed([n["text"] for n in notes()], model)


@lru_cache(maxsize=None)
def judged(model="ngram-v1"):
    qs = V.make_queries()
    return qs, V.embed([q["text"] for q in qs], model)


@lru_cache(maxsize=None)
def indexes(model="ngram-v1"):
    X = matrix(model)
    return dict(ivf=V.IVF(X, 32), hnsw=V.HNSW(X), pq=V.PQ(X))


def by_kind(ids, qs, kind):
    sel = [i for i, q in enumerate(qs) if q["kind"] == kind]
    return V.precision_at_k([ids[i] for i in sel],
                            [qs[i] for i in sel], labels())


def judged_ids(model, how="exact", param=None, k=10):
    qs, Qe = judged(model)
    X = matrix(model)
    if how == "exact":
        return V.exact(Qe, X, k)[0]
    ix = indexes(model)[how]
    if how == "hnsw":
        return V.HNSW.search_all(ix, Qe, k, param)[0]
    return V.IVF.search_all(ix, Qe, k, param)[0]


def note_recall(model, how, param):
    """Recall@10 of an index on query-by-example, against exact."""
    X = matrix(model)
    idx = V.similar_queries(len(X))
    Q = X[idx]
    truth = V.drop_self(V.exact(Q, X, 11)[0], idx)
    ix = indexes(model)[how]
    if how == "hnsw":
        f, cost = ix.search_all(Q, 11, param)
    else:
        f, cost = ix.search_all(Q, 11, nprobe=param)
    return V.recall_at_k(V.drop_self(f, idx), truth), cost


def query_recall(model, how, param):
    """Recall@10 of an index on the judged queries (short phrases, not
    notes), against the exact top ten for the same queries."""
    truth = judged_ids(model)
    return V.recall_at_k(judged_ids(model, how, param), truth)


def evaluate(model, how, param):
    qs, _ = judged(model)
    p10 = V.precision_at_k(judged_ids(model, how, param), qs, labels())
    rec, cost = note_recall(model, how, param)
    return dict(p10=p10, recall=rec, cost=cost,
                qrecall=query_recall(model, how, param))


def cos(a, b, model):
    return float(V.embed_one(a, model) @ V.embed_one(b, model))


def per_query(model):
    """Per judged query: precision@10 and R-precision (exact search)."""
    qs, Q = judged(model)
    X = matrix(model)
    ids = V.exact(Q, X, 10)[0]
    full = V.exact(Q, X, 60)[0]
    lab = labels()
    p, r = [], []
    for row, rf, q in zip(ids, full, qs):
        cell = (q["topic"], q["wh"])
        p.append(np.mean([lab[j] == cell for j in row]))
        r.append(np.mean([lab[j] == cell for j in rf]))
    return np.array(p), np.array(r)


def s1():
    rule("1 the fixtures")
    N = notes()
    qs, _ = judged()
    reps = V.make_reports()
    print(f"notes {len(N)}; topics {len(V.TOPIC_KEYS)}; warehouses "
          f"{len(V.WAREHOUSES)}; cells {len(set(labels()))}")
    print(f"judged queries {len(qs)} (plain "
          f"{sum(q['kind'] == 'plain' for q in qs)}, alt "
          f"{sum(q['kind'] == 'alt' for q in qs)}); notes per cell "
          f"{V.PER_CELL}")
    print(f"query-by-example queries {len(V.similar_queries(len(N)))}"
          f"; reports {len(reps)} of four sentences")
    out("note  : " + N[0]["text"])
    print("query :", qs[0]["text"], "|", qs[1]["text"])


def s2():
    rule("2 what an embedding is")
    t = notes()[0]["text"]
    for m in ("ngram-v1", "ngram-v2"):
        v = V.embed_one(t, m)
        print(f"{m}: {len(v)} numbers, length {np.linalg.norm(v):.4f}")
        print("  first five:", np.round(v[:5], 3).tolist())
    pair = dict(
        same_wording=("CHI-04, Prairie Haul, PO-11111: damaged pallet "
                      "on tyres, door 3; photos attached.",
                      "CHI-04, Prairie Haul, PO-22222: damaged pallet "
                      "on tyres, door 9; photos attached."),
        other_wording=("CHI-04, Prairie Haul, PO-11111: damaged pallet "
                       "on tyres, door 3; photos attached.",
                       "CHI-04, Prairie Haul, PO-22222: crushed "
                       "cartons on tyres, door 9; photos attached."),
        other_topic=("CHI-04, Prairie Haul, PO-11111: damaged pallet "
                     "on tyres, door 3; photos attached.",
                     "CHI-04, Prairie Haul, PO-22222: customs hold "
                     "on tyres, door 9; photos attached."))
    print(f"{'pair of notes':16}{'v1 cosine':>11}{'v2 cosine':>11}")
    for k, (a, b) in pair.items():
        print(f"{k:16}{cos(a, b, 'ngram-v1'):>11.3f}"
              f"{cos(a, b, 'ngram-v2'):>11.3f}")


def s3():
    rule("3 distances in many dimensions")
    print(f"{'dimensions':>10}{'nearest / farthest distance':>30}")
    for d, r in V.concentration():
        print(f"{d:>10}{r:>30.3f}")
    X = matrix()
    idx = V.similar_queries(len(X))
    S = X[idx] @ X.T
    S[np.arange(len(idx)), idx] = -2
    srt = np.sort(S, axis=1)
    near, med = srt[:, -1].mean(), np.median(srt, axis=1).mean()
    print(f"notes, v1: mean cosine to nearest note {near:.3f}, "
          f"to the median note {med:.3f}")


def s4():
    rule("4 exact search and what it costs")
    X = matrix()
    n, d = X.shape
    print(f"every query compares {n} vectors of {d} numbers: "
          f"{n * d:,} multiply-adds")
    print(f"vectors as 4-byte floats: {n * d * 4:,} bytes; "
          f"one vector {d * 4:,} bytes")
    print(f"{'model':10}{'dim':>5}{'p@10 all':>10}{'plain':>8}"
          f"{'alt':>8}{'R-prec':>9}")
    qs, Qe = judged("ngram-v1")
    for m in ("ngram-v1", "ngram-v2"):
        qs, Qe = judged(m)
        ids, _ = V.exact(Qe, matrix(m), 10)
        full, _ = V.exact(Qe, matrix(m), 60)
        print(f"{m:10}{matrix(m).shape[1]:>5}"
              f"{V.precision_at_k(ids, qs, labels()):>10.3f}"
              f"{by_kind(ids, qs, 'plain'):>8.3f}"
              f"{by_kind(ids, qs, 'alt'):>8.3f}"
              f"{V.r_precision(full, qs, labels()):>9.3f}")


def s5():
    rule("5 three approximate indexes against the exact answer")
    n = matrix().shape[0]
    ix = indexes()
    print(f"{'index':16}{'setting':>9}{'recall@10':>11}"
          f"{'distances':>11}{'% of n':>8}")
    print(f"{'exact':16}{'':>9}{1.0:>11.3f}{n:>11,}{100.0:>8.1f}")
    for p in (1, 2, 4, 8, 16):
        r, c = note_recall("ngram-v1", "ivf", p)
        print(f"{'ivf, 32 lists':16}{'probe ' + str(p):>9}{r:>11.3f}"
              f"{c:>11,.0f}{100 * c / n:>8.1f}")
    for ef in (12, 20, 40, 80):
        r, c = note_recall("ngram-v1", "hnsw", ef)
        print(f"{'hnsw, M=12':16}{'ef ' + str(ef):>9}{r:>11.3f}"
              f"{c:>11,.0f}{100 * c / n:>8.1f}")
    X = matrix()
    idx = V.similar_queries(n)
    truth = V.drop_self(V.exact(X[idx], X, 11)[0], idx)
    pq = ix["pq"]
    plain = [pq.search(q, 11) for q in X[idx]]
    rer = [pq.search(q, 11, 50, X) for q in X[idx]]
    print(f"{'pq, 16 bytes':16}{'codes':>9}"
          f"{V.recall_at_k(V.drop_self(plain, idx), truth):>11.3f}"
          f"{n:>11,}{100.0:>8.1f}")
    print(f"{'pq + rerank 50':16}{'exact 50':>9}"
          f"{V.recall_at_k(V.drop_self(rer, idx), truth):>11.3f}"
          f"{n + 50:>11,}{100 * (n + 50) / n:>8.1f}")
    print(f"stored per vector: exact {X.shape[1] * 4:,} bytes; "
          f"pq {pq.bytes_per_vector} bytes")
    print(f"hnsw build: {ix['hnsw'].build_dist:,} distances, "
          f"{ix['hnsw'].build_dist / n:,.0f} per vector inserted; "
          f"layers {ix['hnsw'].top + 1}")


def s6():
    rule("6 recall against what the task needs")
    print(f"{'search':14}{'recall, notes':>14}{'recall, queries':>16}"
          f"{'judged p@10':>13}")
    exact_p = V.precision_at_k(judged_ids("ngram-v1"), judged()[0],
                               labels())
    print(f"{'exact':14}{1.0:>14.3f}{1.0:>16.3f}{exact_p:>13.3f}")
    for how, par, name in (("ivf", 1, "ivf, probe 1"),
                           ("ivf", 4, "ivf, probe 4"),
                           ("hnsw", 12, "hnsw, ef 12"),
                           ("hnsw", 40, "hnsw, ef 40")):
        e = evaluate("ngram-v1", how, par)
        print(f"{name:14}{e['recall']:>14.3f}{e['qrecall']:>16.3f}"
              f"{e['p10']:>13.3f}")


def s7():
    rule("7 when the model changes")
    X1, X2 = matrix("ngram-v1"), matrix("ngram-v2")
    idx = V.similar_queries(len(X1))
    a = V.exact(X1[idx], X1, 11)[0]
    b = V.exact(X2[idx], X2, 11)[0]
    a, b = V.drop_self(a, idx), V.drop_self(b, idx)
    ov = np.mean([len(set(x) & set(y)) / 10 for x, y in zip(a, b)])
    print(f"neighbour overlap@10, v1 against v2 index: {ov:.3f}")
    q2 = V.embed_one("damaged pallet", "ngram-v2")
    try:
        X1 @ q2
        msg = "no error"
    except ValueError:
        msg = f"ValueError, shapes {X1.shape} and {q2.shape}"
    print("v2 query against v1 vectors:", msg)
    qs, _ = judged()
    Qb = V.embed([q["text"] for q in qs], "ngram-v1b")
    ids = V.exact(Qb, X1, 10)[0]
    out(f"same size, other hashing (v1b query on v1 vectors): "
        f"p@10 {V.precision_at_k(ids, qs, labels()):.3f}; "
        f"chance {1 / len(set(labels())):.3f}")
    print("no error was raised: the vectors were the same size")


def chunk_eval(grain, reps, queries, model="ngram-v1", k=5):
    ch = [c for r in reps for c in V.chunk_report(r, grain)]
    X = V.embed([c["text"] for c in ch], model)
    by_src = {r["id"]: r for r in reps}
    P, share, words = [], [], []
    for q in queries:
        qv = V.embed_one(q["text"], model)
        order = np.argsort(-(X @ qv), kind="stable")
        got, seen = [], set()
        for j in order:
            if ch[j]["src"] not in seen:
                seen.add(ch[j]["src"])
                got.append(j)
            if len(got) == k:
                break
        ok = [q["topic"] in {s["topic"] for s in by_src[ch[j]["src"]]["sents"]}
              and by_src[ch[j]["src"]]["wh"] == q["wh"] for j in got]
        P.append(np.mean(ok))
        w = [len(ch[j]["text"].split()) for j in got]
        on = [len(ch[j]["text"].split()) * (ch[j]["topics"].count(q["topic"])
              / len(ch[j]["topics"])) for j in got]
        words.append(np.mean(w))
        share.append(sum(on) / sum(w))
    return dict(chunks=len(ch), p5=float(np.mean(P)),
                words=float(np.mean(words)), share=float(np.mean(share)))


def s8():
    rule("8 chunking")
    reps = V.make_reports()
    qs = [q for q in V.make_queries() if q["kind"] == "plain"]
    print(f"{'grain':10}{'vectors':>9}{'p@5':>7}{'words/hit':>11}"
          f"{'on-topic':>10}")
    for g in ("report", "pair", "sentence"):
        e = chunk_eval(g, reps, qs)
        print(f"{g:10}{e['chunks']:>9,}{e['p5']:>7.3f}"
              f"{e['words']:>11.1f}{100 * e['share']:>9.1f}%")


def night():
    """Notes as they stand after one night's changes."""
    base = {n["id"]: (n["id"], n["text"]) for n in notes()}
    new = dict(base)
    ids = sorted(base)
    for cid in ids[:90]:
        new[cid] = (cid, base[cid][1] + " Corrected after call.")
    for cid in ids[-30:]:
        del new[cid]
    for i in range(60):
        cid = f"N{3001 + i:04d}"
        new[cid] = (cid, f"CHI-04, Prairie Haul, PO-9{i:04d}: damaged "
                         f"pallet on tyres, door {i % 24 + 1}; "
                         f"photos attached.")
    return base, new


def s9():
    rule("9 the vector table, its versions and its lineage")
    base, new = night()
    t = V.VectorTable("ngram-v1", "one note per row")
    c0 = t.refresh(base)
    v0 = t.version()
    ib = V.IndexBuild(t, "hnsw")
    print(f"night 0: embedded {c0['embedded']:,}; table version {v0}")
    print(f"  index {ib.id} built from table version "
          f"{ib.table_version}")
    c1 = t.refresh(new)
    print(f"night 1: embedded {c1['embedded']}, reused "
          f"{c1['reused']:,}, deleted {c1['deleted']}; rows "
          f"{len(t.rows):,}")
    print(f"table version now {t.version()}; index stale: "
          f"{ib.stale(t)}")
    print(f"re-embedded {100 * c1['embedded'] / len(t.rows):.1f}% of "
          f"the table, not 100%")
    gone = t.erase("N0200")
    print(f"erase N0200: rows removed {gone}")
    print(f"  the index built on night 0 still holds it: "
          f"{'N0200' in ib.ids}")
    ib2 = V.IndexBuild(t, "hnsw")
    print(f"after rebuild: holds it {'N0200' in ib2.ids}; index "
          f"{ib2.id}")
    print(f"  built from table version {ib2.table_version}")
    t2 = V.VectorTable("ngram-v2", "one note per row")
    c2 = t2.refresh(new)
    print(f"model v2: embedded {c2['embedded']:,}, reused "
          f"{c2['reused']}; table version {t2.version()}")
    print(f"lineage of N0001 in the v1 table: {t.lineage('N0001')}")


def s10():
    rule("10 a release gate")
    base = evaluate("ngram-v1", "hnsw", 40)
    print(f"{'candidate':24}{'p@10':>7}{'recall':>8}  result")
    print(f"{'current: v1, hnsw ef 40':24}{base['p10']:>7.3f}"
          f"{base['qrecall']:>8.3f}  (baseline)")
    for name, m, how, par in (
            ("v2, hnsw ef 40", "ngram-v2", "hnsw", 40),
            ("v1 at 32 numbers", "ngram-v1-d32", "hnsw", 40),
            ("v2, ivf probe 1", "ngram-v2", "ivf", 1)):
        e = evaluate(m, how, par)
        ok, why = V.gate(base, dict(p10=e["p10"], recall=e["qrecall"]))
        print(f"{name:24}{e['p10']:>7.3f}{e['qrecall']:>8.3f}  "
              f"{'PASS' if ok else 'FAIL'}")
        for w in why:
            out("    - " + w)
    p1, _ = per_query("ngram-v1")
    p2, _ = per_query("ngram-v2")
    qs, _ = judged()
    print(f"v2 vs v1, exact, per query p@10: better {(p2 > p1).sum()}, "
          f"worse {(p2 < p1).sum()}, same {(p2 == p1).sum()}")
    worst = np.argsort(p2 - p1, kind="stable")[:2]
    for i in worst:
        print(f"  worse: {qs[i]['text']:30} {p1[i]:.1f} -> {p2[i]:.1f}")


def main():
    for s in (s1, s2, s3, s4, s5, s6, s7, s8, s9, s10):
        s()


if __name__ == "__main__":
    main()
