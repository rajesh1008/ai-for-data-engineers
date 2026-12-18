"""Pins the mechanisms behind every Chapter 26 number. No model and no
search engine is called; the vectors are the Chapter 25 stand-ins and
every record is invented."""
import math
import pathlib

import numpy as np
import pytest

from westbrook_kit import ch26 as L
from westbrook_kit import ch26_exercises as X
from westbrook_kit import retrieval as R

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def test_the_fixtures_and_slices():
    S = L.slices()
    assert len(L.notes()) == 3000 and len(S["A"]) == 100
    assert len(S["B"]) == 40 and len(S["C"]) == 100
    ln = L.lines()
    coded = [x for x in ln if x["reason"]]
    assert 0.40 < len(coded) / 3000 < 0.50
    right = sum(x["reason"] == L.notes()[i]["topic"]
                for i, x in enumerate(ln) if x["reason"])
    assert 0.90 < right / len(coded) < 0.95
    assert all(len(L.rel_set(q)) >= 1 for q in S["C"])
    assert all(len(L.rel_set(q)) == 300 for q in S["B"])


def test_bm25_follows_the_published_formula():
    docs = ["alpha beta beta", "alpha gamma", "delta"]
    ix = R.BM25(docs, k1=1.2, b=0.75)
    n, df = 3, 2
    idf = math.log(1 + (n - df + 0.5) / (df + 0.5))
    avdl = 2.0
    tf, dl = 2, 3
    norm = 1.2 * (1 - 0.75 + 0.75 * dl / avdl)
    want = idf * tf * 2.2 / (tf + norm)
    assert ix.scores("beta")[0] == pytest.approx(
        math.log(1 + 2.5 / 1.5) * 2 * 2.2 / (2 + norm))
    assert want > 0 and ix.idf("alpha") == pytest.approx(idf)
    assert ix.search("delta", 5) == [2]
    assert ix.search("zzz", 5) == []


def test_bm25_saturates_term_frequency_and_normalises_length():
    docs = ["x " * n + "y" for n in (1, 2, 4, 8, 16, 32)] + ["z"] * 5
    ix = R.BM25(docs, k1=1.2, b=0.0)
    s = ix.scores("x")[:6]
    assert list(s) == sorted(s) and s[-1] < ix.idf("x") * 2.2
    gain = np.diff(s)
    assert gain[-1] < gain[0]
    flat = R.BM25(docs, k1=1.2, b=0.75).scores("x")[:6]
    assert flat[0] > ix.scores("x")[0]


def test_the_lexical_scorer_finds_wording_and_misses_other_wording():
    qs = L.slices()["A"]
    plain = L.measure("A", L.finder("bm25", "A"), "plain")[0]
    alt = L.measure("A", L.finder("bm25", "A"), "alt")[0]
    assert plain == 1.0 and alt < plain - 0.1
    b_alt = L.measure("B", L.finder("bm25", "B"), "alt")[0]
    v_alt = L.measure("B", L.finder("v2", "B"), "alt")[0]
    assert b_alt < 0.6 < 0.85 < v_alt and len(qs) == 100


def test_three_slices_have_three_different_winners():
    h = {f: {s: L.headline(f, s) for s in "ABC"}
         for f in ("bm25", "v2", "struct")}
    assert h["bm25"]["A"] > h["v2"]["A"] > h["struct"]["A"]
    assert h["v2"]["B"] > h["bm25"]["B"] > h["struct"]["B"]
    assert h["bm25"]["C"] == h["struct"]["C"] == 1.0 > h["v2"]["C"]


def test_the_structured_path_states_its_filter_or_returns_nothing():
    ln, g = L.lines(), R.glossary()
    assert R.parse_query("damaged pallet at STL-07", g) == (
        "STL-07", "damage")
    assert R.parse_query("something odd at STL-07", g) == (
        "STL-07", None)
    assert R.structured("something odd at STL-07", ln) == []
    hit = R.structured("damaged pallet at STL-07", ln)
    assert hit and all(ln[i]["wh"] == "STL-07" and
                       ln[i]["reason"] == "damage" for i in hit)
    days = [ln[i]["day"] for i in hit]
    assert days == sorted(days, reverse=True)
    po = ln[17]["po"]
    assert 17 in R.structured(po, ln)


def test_rrf_is_the_published_sum_and_ignores_scores():
    out = R.rrf([[1, 2, 3], [3, 2, 9]], k=60, window=3)
    want = {1: 1 / 61, 2: 1 / 62 + 1 / 62, 3: 1 / 63 + 1 / 61,
            9: 1 / 63}
    assert out == sorted(want, key=lambda d: (-want[d], d))
    assert R.rrf([[1, 2, 3, 4]], k=60, window=2) == [1, 2]
    assert R.rrf([[5], [5]], top=1) == [5]


def test_hybrid_is_never_the_worst_and_a_third_list_helps():
    for s in "ABC":
        lex, vec = L.headline("bm25", s), L.headline("v2", s)
        hy = L.headline("rrf", s)
        assert hy >= min(lex, vec) - 1e-9
    assert L.headline("rrf", "B") > L.headline("bm25", "B") + 0.1
    assert L.headline("rrf3", "B") > L.headline("rrf", "B")
    assert L.headline("rrf", "C") == 1.0


def test_a_fusion_window_below_the_reading_depth_costs_recall():
    a, b = L.finder("bm25", "A", 10), L.finder("v2", "A", 10)
    rk = [R.rrf([x, y], 60, 10) for x, y in zip(a, b)]
    p, r = L.measure("A", rk)
    full = L.measure("A", L.finder("rrf", "A"))
    assert r < 0.6 * full[1] and p > 0.9


def test_a_filter_after_the_top_ten_returns_a_fraction_of_ten():
    import io
    import contextlib
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        L.s7()
    txt = buf.getvalue()
    assert "STL-07   after     1.55" in txt
    assert "STL-07  before    10.00" in txt


def test_the_context_respects_the_budget_dedupes_and_orders():
    ps, man = L.pack(3, "rrf", 300)
    assert man["used"] <= 300 and man["used"] == sum(
        p["tokens"] for p in ps)
    sigs = [R.signature(p["text"]) for p in ps]
    assert len(set(sigs)) == len(sigs)
    big, _ = L.pack(3, "rrf", 2400)
    assert len(big) > len(ps)
    ends = R.order_passages(list(range(7)), "ends")
    assert ends == [0, 2, 4, 6, 5, 3, 1]
    assert R.order_passages([4, 9], "rank") == [4, 9]
    with pytest.raises(ValueError):
        R.order_passages([1], "nope")


def test_every_passage_carries_provenance_and_citations_are_checked():
    ps, _ = L.pack(7, "rrf", 400)
    for p in ps:
        n = L.notes()[p["idx"]]
        assert p["id"] == n["id"] and p["table"] == L.table_version()
        assert p["hash"] == R.V.text_hash(n["text"])
        assert p["finder"] == "rrf"
    assert R.check_citations([1, len(ps)], ps) == []
    assert R.check_citations([0, len(ps) + 2], ps) == [0, len(ps) + 2]
    txt = R.render_context(ps)
    assert f"[{len(ps)}] note {ps[-1]['id']}" in txt


def test_the_retrieval_gate_names_the_slice_that_fell():
    base = {"A": 0.93, "B": 0.84, "C": 1.0}
    ok, why = R.retrieval_gate(base, dict(base, B=0.82))
    assert ok and not why
    ok, why = R.retrieval_gate(base, dict(base, B=0.80, C=0.9))
    assert not ok and len(why) == 2 and "slice B" in why[0]


def test_exercise_and_lab_outputs_match_the_pins(capsys):
    L.main()
    assert capsys.readouterr().out == (
        QA / "ch26_lab_output.txt").read_text()
    X.main()
    assert capsys.readouterr().out == (
        QA / "ch26_exercises_output.txt").read_text()
