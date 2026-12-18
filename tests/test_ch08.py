"""Pins every Chapter 8 number quoted in the book. No model is called:
stores, copies, lags and the 10 June answers are synthetic fixtures; the
evaluation of copies and plans is real code on the Chapter 7 register."""
from westbrook_kit import readiness as D
from westbrook_kit import stores as S


def test_inventory():
    cs = S.copies()
    assert len(cs) == 28 and len({c.table for c in cs}) == 14
    assert sum(c.store == "Lakehouse" for c in cs) == 8
    assert S.not_in_lake() == {"exceptions_open", "halvorsen_receiving_advice",
                               "invoice_lines", "po_load_links",
                               "pod_image_archive"}


def test_replay_of_10_june():
    assert [sum(r[4] for r in S.replay(c)) for c in
            ("Lakehouse", "EDW", "TMS replica")] == [4, 3, 0]
    worst = max(S.replay(), key=lambda r: r[3])
    assert worst[:2] == ("07:12", "WB-272301") and worst[3] == 1472


def test_serving_plan_matches_the_chapter_7_projection():
    assert S.summary(S.evaluate("2026-06-11 09:00")) == (4, 20, 66)
    cells = S.evaluate()
    assert S.summary(cells) == (8, 20, 175)
    ready = {(c.qid, c.customer.split()[0]) for c in cells
             if c.status == "READY"}
    assert ready == {("Q01", "Pellham"), ("Q01", "Halvorsen"),
                     ("Q03", "Halvorsen"), ("Q04", "Pellham"),
                     ("Q04", "Halvorsen"), ("Q05", "Halvorsen"),
                     ("Q08", "Pellham"), ("Q08", "Halvorsen")}
    q01 = next(c for c in cells if (c.qid, c.customer) ==
               ("Q01", "Halvorsen Home"))
    assert q01.choices[0].store == "TMS replica"


def test_alternative_plans():
    for plan, filt in (("lake", False), ("federation", False),
                       ("federation", True)):
        assert S.summary(S.evaluate(S.AS_OF, plan, filt))[0] == 0
    lake = S.failing_props(S.evaluate(S.AS_OF, "lake"))
    assert lake["entitlement"] == lake["freshness"] == 20
    filt = S.failing_props(S.evaluate(S.AS_OF, "federation", True))
    assert "entitlement" not in filt and filt["contract"] == 20


def test_question_sets_freshness_not_definition():
    edw = next(c for c in S.copies() if c.table == "shipment_status"
               and c.store == "EDW")
    assert S.fails(edw, "Q01", 12) == ["freshness"]
    assert S.fails(edw, "Q03", 8) == []


def test_owner_bypasses_row_security():
    old = S.AGENT_ROLE_IS_OWNER
    S.AGENT_ROLE_IS_OWNER = True
    try:
        assert S.summary(S.evaluate()) == (6, 20, 92)
    finally:
        S.AGENT_ROLE_IS_OWNER = old
    assert S.summary(S.evaluate())[2] == 175


def test_cost_and_quota():
    costs = {o: round(u, 4) for o, _, u in S.q15_costs()}
    assert costs["lakehouse, full scan"] == 0.6548
    assert costs["lakehouse, clustered by customer"] == 0.0203
    # the full scan is over the per-answer budget; clustering is within it
    assert (costs["lakehouse, full scan"] > S.COST_BUDGET
            >= costs["lakehouse, clustered by customer"])
    assert S.failing_props(S.evaluate(S.AS_OF, "lake"))["cost"] == 2
    calls = S.eta_calls()
    assert calls["on demand"] == 266
    assert calls["poll every load every 15 min"] == 3_648_000


def test_harrow_and_saltmarsh():
    hf = S.harrow_freshness()
    assert sum(x[1] for x in hf) == 4 and sum(x[2] for x in hf) == 3
    assert [x[0] for x in hf if not x[2]] == ["rev_marketing_cube"]
    assert set(S.saltmarsh_choice().values()) == {
        "read replica with row security"}


def test_chapter_7_tables_unchanged():
    t = D.tables()
    assert len(t) == 14 and t["po_load_links"].fix_date == "2026-06-19"


def test_ch08_exercise_output(capsys):
    from westbrook_kit import ch08_exercises as e
    e.main()
    out = capsys.readouterr().out
    assert "lake plan: 0 of 20 cells ready, 0 contacts" in out
    assert "fresh by commit 4 of 4; fresh by content 3 of 4" in out
