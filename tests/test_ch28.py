"""Pins the mechanisms behind every Chapter 28 number. No model, graph
database or search engine is called; every record is invented."""
import pathlib
from collections import Counter

import pytest

from westbrook_kit import ch28 as L
from westbrook_kit import ch28_exercises as X
from westbrook_kit import entities as E
from westbrook_kit import graphqa as G

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def rec(system, name, truth, **kw):
    d = dict(rid=f"{system}{name}", system=system, name=name, mc=None,
             phone=None, city=None, code=None, truth=truth)
    d.update(kw)
    return d


def test_the_world_has_known_counts_and_truth_everywhere():
    S = L.setup()
    w = S.w
    assert len(w["carriers"]) == 60 and len(w["customers"]) == 40
    assert len(w["sites"]) == 8 and len(w["loads"]) == 1500
    assert len(w["claims"]) == 150 and len(w["notes"]) == 1650
    ids = [r["rid"] for r in w["records"]]
    assert len(set(ids)) == len(ids)
    assert all(r["truth"][:3] in ("CAR", "CUS") for r in w["records"])
    for ld in w["loads"]:
        assert S.by[ld["cref"]]["truth"] == ld["carrier_id"]
    owners = {}
    for r in S.car:
        if r["phone"]:
            owners.setdefault(r["phone"], set()).add(r["truth"])
    assert sum(len(v) > 1 for v in owners.values()) == 3
    other = E.make_world(281)
    assert [r["name"] for r in other["records"]] != \
        [r["name"] for r in w["records"]]


def test_jaro_winkler_matches_the_published_examples():
    assert round(E.jaro_winkler("martha", "marhta"), 3) == 0.961
    assert round(E.jaro_winkler("dixon", "dicksonx"), 3) == 0.813
    assert E.jaro_winkler("same", "same") == 1.0
    assert E.jaro_winkler("", "x") == 0.0
    assert E.norm("PRAIRIE EXPRESS, Inc.") == "prairie express"
    assert E.norm("Gateway Freight LLC") == E.norm("gateway freight")


def test_blocking_keeps_most_true_pairs_and_drops_most_pairs():
    S = L.setup()
    held = S.held
    cand = E.candidate_pairs(held)
    n = len(held)
    assert len(cand) < 0.1 * n * (n - 1) / 2
    by = {r["rid"]: r for r in held}
    tp = E.true_pairs(list(by), by)
    kept = sum(held[i]["truth"] == held[j]["truth"] for i, j in cand)
    assert kept / len(tp) >= 0.95
    one = E.candidate_pairs(held, lambda r: {("n", E.norm(r["name"])[:4])})
    assert set(one) <= set(cand)


def test_match_weights_add_and_have_the_expected_signs():
    S = L.setup()
    m = S.model
    for key in (("name", "exact"), ("mc", "same"), ("phone", "same")):
        assert m.w[key][2] > 5
    for key in (("name", "far"), ("mc", "differ"), ("phone", "differ")):
        assert m.w[key][2] < 0
    a = rec("tms", "PRAIRIE EXPRESS", "CAR-015", mc="MC-1", phone="p")
    b = rec("contract", "Prairie Express LLC", "CAR-015", mc="MC-1",
            phone="p", city="x")
    lv = E.compare(a, b)
    assert lv == dict(name="exact", mc="same", phone="same", city=None)
    want = m.prior + sum(m.w[(f, v)][2] for f, v in lv.items() if v)
    assert m.weight(a, b) == pytest.approx(want)
    assert E.FS.prob(0) == 0.5 and E.FS.prob(10) > E.FS.prob(1)
    train, held = E.split(S.car)
    assert not {r["truth"] for r in train} & {r["truth"] for r in held}
    assert {r["truth"] for r in held} >= {"CAR-003", "CAR-004", "CAR-015",
                                          "CAR-016", "CAR-059"}


def test_raising_the_threshold_trades_recall_for_precision():
    S = L.setup()
    prev = None
    for hi in (0.5, 0.9, 0.99):
        auto = E.resolve_records(S.held, S.model, hi, hi / 2, False)
        by = {r["rid"]: r for r in S.held}
        tp = E.true_pairs(list(by), by)
        p, r, _ = E.pair_scores(None, E.cluster_pairs(auto[0]), tp)
        if prev:
            assert len(auto[1]) <= prev[0] and p >= prev[1] - 1e-9
            assert r <= prev[2] + 1e-9
        prev = (len(auto[1]), p, r)
    a = E.resolve_records(S.held, S.model, 0.99, 0.5, False)
    b = E.resolve_records(S.held, S.model, 0.99, 0.5, True)
    assert b[3] > 0 and a[3] == 0
    assert len(b[0]) < len(a[0])


def test_a_cannot_link_rule_refuses_a_merge_that_joins_two_tms_rows():
    rs = [rec("tms", "A", "CAR-001"), rec("tms", "B", "CAR-002"),
          rec("ratecon", "C", "CAR-001")]
    by = {r["rid"]: r for r in rs}
    ids = list(by)
    pairs = [(ids[0], ids[2]), (ids[1], ids[2])]
    assert len(E.cluster(ids, pairs)) == 1
    cl = E.cluster(ids, pairs, cannot=("tms",), by_rid=by)
    assert len(cl) == 2


def test_the_key_map_resolves_listed_strings_and_drops_the_rest():
    S = L.setup()
    for r in S.car:
        if r["system"] in ("tms", "contract"):
            assert S.km[E.norm(r["name"])] == r["truth"]
    miss = [r for r in S.car if E.norm(r["name"]) not in S.km]
    assert miss and all(S.carrier_node("keymap")(r["rid"]) is None
                        for r in miss)
    g = L.graphs()["keymap"]
    lone = [n for n, v in g.node.items() if v["label"] == "Load"
            and not any(r == "CARRIED_BY" for r, _ in g.out[n])]
    assert len(lone) == 174
    bad = E.validate(g)
    assert sum("CARRIED_BY" in m for _, m in bad) == 174


def test_a_graph_walk_follows_labels_direction_and_filters():
    g = E.Graph()
    for n, lab in (("c1", "Claim"), ("l1", "Load"), ("l2", "Load"),
                   ("s", "Site")):
        g.add_node(n, lab, day=1 if n == "l1" else 9)
    g.add_edge("c1", "ON_LOAD", "l1")
    g.add_edge("l1", "AT_SITE", "s")
    g.add_edge("l2", "AT_SITE", "s")
    assert g.walk("c1", [("ON_LOAD",), ("AT_SITE",)]) == {"s"}
    assert g.walk("s", [("AT_SITE", "in")]) == {"l1", "l2"}
    assert g.walk("s", [("AT_SITE", "in", lambda v: v["day"] > 5)]) \
        == {"l2"}
    assert g.walk(["c1"], [("AT_SITE",)]) == set()


def test_joins_and_the_graph_walk_agree_on_resolved_keys():
    S = L.setup()
    qs = L.questions()
    for arm in ("keymap", "er"):
        g = L.graphs()[arm]
        for k, item, _ in qs:
            assert G.graph_answer(g, S, k, item, arm) == \
                G.join_answer(S, k, item, arm), (arm, k, item)


def test_resolution_not_traversal_is_what_changes_the_answers():
    S = L.setup()
    qs = L.questions()
    raw = G.score_arm(S, qs, "graph:raw", L.graphs()["raw"])
    er = G.score_arm(S, qs, "graph:er", L.graphs()["er"])
    km = G.score_arm(S, qs, "keymap-join")
    assert er[1] > km[1] > raw[1]
    assert er[2] > raw[2] and er[0] == 1.0
    assert L.graphs()["raw"].counts()[0]["Carrier"] > \
        L.graphs()["er"].counts()[0]["Carrier"] > 60
    assert G.f1({1, 2}, {1, 2}) == 1 and G.f1({1}, {2}) == 0
    assert G.f1({1, 2}, {2, 3}) == pytest.approx(0.5)


def test_shape_checks_find_the_planted_defects_and_nothing_else():
    S = L.setup()
    g = S.graph("er")
    assert E.validate(g) == []
    planted = E.plant_defects(g)
    bad = E.validate(g)
    assert len(bad) == 15 and sum(planted.values()) == 12
    kinds = Counter(m.split(" ")[0] for _, m in bad)
    assert kinds["ON_LOAD"] == 4 and kinds["Load"] == 8
    assert any("ends in a Carrier" in m for _, m in bad)


def test_a_graph_in_front_of_the_search_beats_the_search_alone():
    S = L.setup()
    ps = L.pairs()
    gs = {a: L.graphs()[a] for a in ("keymap", "er")}
    base = G.retrieval_arm(S, ps, "hybrid", 3, gs)[0]
    topic = G.retrieval_arm(S, ps, "er", 3, gs)[0]
    full = G.retrieval_arm(S, ps, "er-full", 3, gs)[0]
    bare = G.retrieval_arm(S, ps, "er-only", 3, gs)[0]
    assert topic > full > base > bare
    assert topic - base > 0.3 and topic > 0.9


def test_the_setup_is_deterministic():
    a, b = G.Setup(), G.Setup()
    assert a.cl_er == b.cl_er and a.km == b.km
    assert E.make_world(280)["notes"][7] == E.make_world(280)["notes"][7]


def test_exercise_and_lab_outputs_match_the_pins(capsys):
    L.main()
    assert capsys.readouterr().out == (
        QA / "ch28_lab_output.txt").read_text()
    X.main()
    assert capsys.readouterr().out == (
        QA / "ch28_exercises_output.txt").read_text()
