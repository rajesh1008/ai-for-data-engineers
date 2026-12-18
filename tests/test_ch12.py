"""Pins every Chapter 12 number quoted in the book. No model is called:
the orders, loads, contacts, arrivals and the Harrow & Pike and
Saltmarsh rows are seeded fixtures (grain.py); the SQL, the
relationship tests, the compiler, the scoring and the arithmetic are
real code."""
import pytest

from westbrook_kit import grain as G

MSGS, LOADS = G.day()
POS, LINKS = G.orders(LOADS)


@pytest.fixture
def con():
    return G.database(LOADS, POS, LINKS)


def test_bridge_shape():
    b = G.bridge_summary(LOADS, POS, LINKS)
    assert (b["loads"], b["orders"], b["links"]) == (900, 811, 1272)
    assert (b["split"], b["shared"]) == (308, 301)
    assert (b["max_loads"], b["max_orders"]) == (4, 5)
    # every load carries at least one order
    assert {ld for _, ld, _ in LINKS} == set(LOADS)


def test_fan_out_doubles_the_value(con):
    (n1, v1), (n2, v2) = G.fan_out(con, G.PELLHAM)
    assert (n1, n2) == (698, 453)
    assert round(v1) == 20079812 and round(v2) == 10088217
    (n1, v1), (n2, v2) = G.fan_out(con, G.HALVORSEN)
    assert (n1, n2) == (574, 358) and round(v1 / v2 - 1, 3) == 1.103


def test_allocation_preserves_the_total(con):
    a, w = G.by_hour(con), G.by_hour(con, allocate=False)
    assert abs(sum(a.values()) - G.fan_out(con)[1][1]) < 0.01
    assert all(w[h] >= a[h] for h in a) and len(a) == 13


def test_q02_outcomes_by_grain():
    sc = G.q02_scores(MSGS, LOADS, LINKS,
                      G.contacts(LOADS, POS, LINKS))
    p = sc[(G.PELLHAM, "order")]
    assert (p["n"], p["split"]) == (22, 7)
    assert p["load"] == dict(right=14, wrong=3, window=4, declined=1)
    assert p["order"] == dict(right=15, wrong=0, window=4, declined=3)
    tot = {g: sum(r[g]["wrong"] for r in sc.values())
           for g in ("load", "order")}
    assert tot == {"load": 5, "order": 2}
    assert sum(r["n"] for r in sc.values()) == 50


def test_relationships_measured(con):
    assert G.relationship(con, "purchase_orders", "po_load_links",
                          "po_number") == "one_to_many"
    assert G.relationship(con, "po_load_links", "carrier_eta",
                          "load_ref") == "many_to_one"
    assert G.rows_per_key(con, "carrier_eta", "load_ref") == 1


def test_compiler_refuses_fan_out_and_allocates(con):
    with pytest.raises(G.FanOut, match="allocated_order_value"):
        G.compile_metric("order_value", "eta_hour")
    with pytest.raises(G.FanOut):
        G.compile_metric("orders", "carrier")
    sql = G.compile_metric("allocated_order_value", "eta_hour",
                           "purchase_orders.customer = 'Pellham Foods'")
    got = sum(v for _, v in con.execute(sql).fetchall())
    assert abs(got - G.fan_out(con)[1][1]) < 0.01
    rows = con.execute(G.compile_metric(
        "orders", "order_complete_hour",
        "customer = 'Halvorsen Home'")).fetchall()
    assert sum(n for _, n in rows) == 358


def test_bank_check():
    res = [r[3] for r in G.bank_check()]
    assert res[0] == "answers: order_complete_hour"
    assert res[3] == "declines: no metric on_time_share"
    assert res[4].startswith("refused") and res[5].startswith("answers")
    assert len(res) == 7


def test_october_validation_and_cards():
    val = G.october_validation()
    share = {c: round(v[2] * 100, 1) for c, v in val.items()}
    assert share == {"Lakeshore Line": 89.8, "Ridgeway Haulage": 91.1,
                     "Prairie Express": 71.6, "Kestrel Freight": 87.1}
    gaps = [sum(len(c.gaps()) for c in G.metric_cards(s))
            for s in ("25 September", "16 October")]
    assert gaps == [16, 1]
    assert G.metric_cards("16 October")[1].gaps() == ["freshness"]


def test_one_order_two_grains():
    t, load = G.order_answer(MSGS, LOADS, LINKS, "PO 4472189", "load")
    _, order = G.order_answer(MSGS, LOADS, LINKS, "PO 4472189", "order")
    assert t == 589 and load == ["PO 4472189: estimated arrival 11:46"]
    assert order[0] == "PO 4472189: 3 loads" and len(order) == 4
    assert max(LOADS[x]["arrived"] for x in ("PF-021", "PF-142",
                                             "PF-484")) == 977


def test_drafted_model_and_definitions(con):
    rels, sums = G.draft_model(con)
    tested, right, bad = G.grade_model(con, rels, sums)
    assert right == 0 and len(tested) == 2 and len(bad) == 3
    n, score = G.definitions(MSGS, LOADS, LINKS, POS)
    assert n == 155
    assert score == {"first load": [129, 16], "last load": [12, 103],
                     "cases-weighted": [33, 34]}
    assert len(G.status_rows(LOADS)) == 2492


def test_harrow_and_saltmarsh():
    gross, net, ex = G.revenue_three_ways()
    assert (round(gross), round(net), round(ex)) == (3825153, 3777547,
                                                     3534547)
    net, joined = G.harrow_promotions()
    assert round(joined - net) == 306783
    assert sum(G.PANTRY_60.values()) == 60
    assert G.saltmarsh_stops() == (1200, 1284, 1250, 1166, 4)


def test_ch12_outputs_match_pinned(capsys):
    import pathlib
    from westbrook_kit import ch12, ch12_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch12.main()
    lab = capsys.readouterr().out
    ch12_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch12_{name}_output.txt"
        if pinned.exists():
            assert out == pinned.read_text()
    assert "order grain: right 32, wrong 2, window 7, declined 9" in lab
    assert "gap $306,783" in ex
