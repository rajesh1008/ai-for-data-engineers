"""Pins every Chapter 7 number quoted in the book. No model is called: the contacts are a synthetic
record with planted counts; the bank, the readiness rules and the scores are real code."""
from westbrook_kit import question_bank as Q
from westbrook_kit import readiness as D
from westbrook_kit import register as R


def test_sample_and_allocation():
    assert sum(Q.POPULATION.values()) == 1262
    assert Q.allocate(Q.POPULATION, 400) == {"email": 196, "phone": 143, "portal chat": 61}
    s = Q.sample_contacts()
    assert len(s) == 400 and sum(x[2] == "Pellham Foods" for x in s) == 238


def test_kappa_and_merge():
    po, pe, k = Q.cohen_kappa(Q.double_coded())
    assert (round(po, 2), round(k, 2)) == (0.87, 0.85)
    from westbrook_kit.ch07_exercises import merged
    po2, _, k2 = Q.cohen_kappa(merged(Q.double_coded(), "Q01", "Q02"))
    assert (round(po2, 2), round(k2, 2)) == (0.92, 0.90)


def test_wilson_interval():
    lo, hi = Q.wilson(83, 400)
    assert (round(100 * lo, 1), round(100 * hi, 1)) == (17.1, 25.0)


def test_register_scores():
    sc = D.scores(D.build())
    assert sc == dict(cells=32, offered=20, ready=5, contacts=400, offered_contacts=320, ready_contacts=97,
                      not_offered_contacts=80)


def test_ready_cells_and_the_word_versus_the_field():
    rows = {(r.qid, r.customer): r for r in D.build()}
    assert sorted(k for k, r in rows.items() if r.status == "READY") == [
        ("Q01", "Halvorsen Home"), ("Q04", "Halvorsen Home"), ("Q04", "Pellham Foods"),
        ("Q08", "Halvorsen Home"), ("Q08", "Pellham Foods")]
    q3 = rows[("Q03", "Pellham Foods")]
    assert {b.prop for b in q3.blocks} == {"contract", "content freshness check", "validated source", "lineage"}
    assert not any(b.prop == "meaning" for b in q3.blocks)          # the word is ready; the field is not
    assert q3.ready_by == "2026-09-30"


def test_projection_and_holders():
    rows = D.build()
    assert [(d, n) for d, n, _ in D.projection(rows)] == [("2026-06-03", 97), ("2026-06-19", 175), ("2026-09-30", 214)]
    alone = {h[0]: h[4] for h in D.holders(rows)}
    assert (alone["po_load_links"], alone["proof_of_delivery_fields"], alone["halvorsen_receiving_advice"]) == (52, 39, 26)


def test_stale_green_is_refused_and_loads_are_restored():
    before = R.LAST_LOAD
    stalled = dict(D.LAST_LOAD_0603, **{"WMS inventory count": "2026-06-03 08:15"})
    r = {(x.qid, x.customer): x for x in D.build("2026-06-04 10:15", stalled)}[("Q08", "Pellham Foods")]
    assert r.status == "NOT READY" and r.blocks[0].why.startswith("S6 WMS inventory count last loaded 2026-06-03 08:15 (26 h")
    assert R.LAST_LOAD is before


def test_register_before_the_decisions():
    """Before 29 May, 'exception' was not yet withheld from customer answers; the checker blocks on the owner instead."""
    reg = D.register_as_of("2026-05-25 09:00")
    assert "exception" not in D.NOT_FOR_CUSTOMERS and "stock on hand" not in reg
    assert reg["exception"].steward == "Joe Kowalczyk"
    D.register_as_of()


def test_harrow_vacuous_tests():
    reg = D.harrow_register()
    assert sum(not b for *_, b in reg) == 6
    old = D.REQUIRE_TESTS_THAT_CAN_FAIL
    D.REQUIRE_TESTS_THAT_CAN_FAIL = False
    try:
        assert sum(not b for *_, b in D.harrow_register()) == 8
    finally:
        D.REQUIRE_TESTS_THAT_CAN_FAIL = old


def test_ch07_exercise_output(capsys):
    from westbrook_kit import ch07_exercises as e
    e.main()
    out = capsys.readouterr().out
    assert "Q02 50 ( 9.6-16.1) vs Q03 49 ( 9.4-15.8): overlap" in out
    assert "questions ready 6 of 60" in out and "questions ready 8 of 60" in out
