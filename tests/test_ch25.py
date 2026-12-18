"""Pins the mechanisms behind every Chapter 25 number. No model is
called; the embeddings are hashed-n-gram stand-ins and every record
is invented."""
import contextlib
import io
import pathlib

import numpy as np
import pytest

from westbrook_kit import ch25 as C
from westbrook_kit import ch25_exercises as X
from westbrook_kit import vectors as V

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def test_the_fixtures():
    N = C.notes()
    assert len(N) == 3000 and len(set(C.labels())) == 50
    assert V.make_notes()[17] == N[17]
    qs = V.make_queries()
    assert len(qs) == 100 and sum(q["kind"] == "alt" for q in qs) == 50
    reps = V.make_reports()
    assert len(reps) == 600
    assert all(len({s["topic"] for s in r["sents"]}) == 4 for r in reps)


def test_an_embedding_is_a_unit_vector_from_a_model():
    t = C.notes()[0]["text"]
    a, b = V.embed_one(t, "ngram-v1"), V.embed_one(t, "ngram-v1")
    assert a.shape == (256,) and np.array_equal(a, b)
    assert abs(np.linalg.norm(a) - 1) < 1e-9
    assert V.embed_one(t, "ngram-v2").shape == (384,)
    x, y = "damaged pallet on tyres", "customs hold on tyres"
    assert C.cos(x, x, "ngram-v1") > C.cos(x, y, "ngram-v1")
    assert C.cos(x, y, "ngram-v2") < C.cos(x, y, "ngram-v1")


def test_distances_concentrate_as_dimension_grows():
    r = [x for _, x in V.concentration()]
    assert r == sorted(r) and r[0] < 0.05 and r[-1] > 0.8


def test_exact_search_is_the_full_sort():
    X1 = C.matrix()
    q = X1[5:8]
    ids, n = V.exact(q, X1, 10)
    assert n == 3000
    for row, v in zip(ids, q):
        s = X1 @ v
        assert list(row) == list(np.argsort(-s, kind="stable")[:10])


def test_ivf_probing_every_list_is_exact_and_recall_climbs():
    X1 = C.matrix()
    ix = V.IVF(X1, 32)
    q = X1[:50]
    truth = V.exact(q, X1, 10)[0]
    f, cost = ix.search_all(q, 10, 32)
    assert V.recall_at_k(f, truth) == 1.0 and cost > 3000
    rec = [V.recall_at_k(ix.search_all(q, 10, p)[0], truth)
           for p in (1, 4, 16)]
    assert rec == sorted(rec) and rec[0] < rec[-1]
    assert sorted(np.concatenate(ix.lists)) == list(range(3000))


def test_hnsw_is_a_bounded_degree_graph_that_skips_most_of_the_table():
    ix = C.indexes()["hnsw"]
    for lv in ix.links:
        for layer, lk in enumerate(lv):
            assert len(lk) <= (24 if layer == 0 else 12)
            assert len(set(lk)) == len(lk)
    X1 = C.matrix()
    idx = V.similar_queries(3000)[:60]
    truth = V.drop_self(V.exact(X1[idx], X1, 11)[0], idx)
    f, cost = ix.search_all(X1[idx], 11, 40)
    assert V.recall_at_k(V.drop_self(f, idx), truth) > 0.95
    assert cost < 0.2 * 3000


def test_pq_stores_sixteen_bytes_and_a_rerank_repairs_it():
    pq, X1 = C.indexes()["pq"], C.matrix()
    assert pq.codes.shape == (3000, 16) and pq.codes.dtype == np.uint8
    idx = V.similar_queries(3000)[:60]
    truth = V.drop_self(V.exact(X1[idx], X1, 11)[0], idx)
    plain = [pq.search(X1[i], 11) for i in idx]
    rer = [pq.search(X1[i], 11, 50, X1) for i in idx]
    r0 = V.recall_at_k(V.drop_self(plain, idx), truth)
    r1 = V.recall_at_k(V.drop_self(rer, idx), truth)
    assert r0 < 0.8 < 0.95 < r1


def test_recall_on_notes_overstates_recall_on_real_queries():
    n = C.note_recall("ngram-v1", "ivf", 1)[0]
    q = C.query_recall("ngram-v1", "ivf", 1)
    assert n > 0.7 and q < 0.2
    assert C.evaluate("ngram-v1", "ivf", 1)["p10"] < 0.3


def test_a_changed_model_changes_neighbours_and_keys():
    X1, X2 = C.matrix("ngram-v1"), C.matrix("ngram-v2")
    assert X1.shape[1] != X2.shape[1]
    with pytest.raises(ValueError):
        X1 @ V.embed_one("damaged pallet", "ngram-v2")
    qs, _ = C.judged()
    Qb = V.embed([q["text"] for q in qs], "ngram-v1b")
    ids = V.exact(Qb, X1, 10)[0]
    assert V.precision_at_k(ids, qs, C.labels()) < 0.06


def test_chunk_grain_trades_precision_for_vectors():
    reps = V.make_reports()
    qs = [q for q in V.make_queries() if q["kind"] == "plain"]
    e = {g: C.chunk_eval(g, reps, qs)
         for g in ("report", "pair", "sentence")}
    assert [e[g]["chunks"] for g in e] == [600, 1200, 2400]
    assert e["report"]["p5"] < e["pair"]["p5"] < e["sentence"]["p5"]
    assert e["sentence"]["share"] == 1.0 and e["report"]["share"] < 0.3


def test_the_vector_table_reuses_unchanged_rows_and_has_lineage():
    base, new = C.night()
    t = V.VectorTable("ngram-v1", "one note per row")
    assert t.refresh(base) == dict(embedded=3000, reused=0, deleted=0)
    v0 = t.version()
    ib = V.IndexBuild(t, "ivf", nlist=16)
    assert not ib.stale(t)
    assert t.refresh(base)["embedded"] == 0 and t.version() == v0
    assert t.refresh(new) == dict(embedded=150, reused=2880, deleted=30)
    assert ib.stale(t) and t.version() != v0
    assert t.lineage("N0001") == ["N0001"]
    assert t.erase("N0200") == ["N0200"] and "N0200" in ib.ids
    t2 = V.VectorTable("ngram-v2", "one note per row")
    assert t2.refresh(new)["embedded"] == 3030
    t3 = V.VectorTable("ngram-v1", "one note per row")
    t3.refresh(new)
    assert t2.version() != t3.version()


def test_the_gate_passes_a_better_model_and_refuses_two_bad_ones():
    base = C.evaluate("ngram-v1", "hnsw", 40)
    b = dict(p10=base["p10"], recall=base["qrecall"])

    def run(m, how, par):
        e = C.evaluate(m, how, par)
        return V.gate(b, dict(p10=e["p10"], recall=e["qrecall"]))
    assert run("ngram-v2", "hnsw", 40)[0]
    ok, why = run("ngram-v1-d32", "hnsw", 40)
    assert not ok and len(why) == 1
    ok, why = run("ngram-v2", "ivf", 1)
    assert not ok and len(why) == 2


def test_a_judged_set_of_25_cannot_see_what_100_can():
    p1, r1 = X.per_query("ngram-v1")
    p2, r2 = X.per_query("ngram-v2")
    m, lo, hi = X.boot(p1, p2)
    assert lo < 0 < hi
    m, lo, hi = X.boot(r1[:100], r2[:100])
    assert lo > 0.02


def test_pinned_outputs():
    for mod, name in ((C, "lab"), (X, "exercises")):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.main()
        pinned = (QA / f"ch25_{name}_output.txt").read_text()
        assert buf.getvalue() == pinned
