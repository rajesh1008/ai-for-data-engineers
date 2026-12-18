"""Pins every Chapter 2 number quoted in the book."""
from westbrook_kit import money as m
from westbrook_kit import value_map as v


def test_keying_baseline_and_capacity():
    rows, hours, cost = v.keying_baseline()
    assert (hours, cost) == (20_428, 641_439)
    assert v.capacity_hours() == 20_240
    assert sum(d.per_month for d in m.DOC_TYPES) == 120_000


def test_rekey_audit():
    per, overall, fields, wrong = v.rekey_error_rates()
    assert (wrong, fields) == (46, 3_350) and round(overall, 4) == 0.0137
    assert max(per, key=per.get) == "customs_entry"


def test_keying_value_net_of_review_and_model_calls():
    assert v.keying_value() == (15_388, 483_187, 43_200, 439_987)


def test_credits_apportioned_against_recorded():
    raw, total = v.credits_by_cause(apportioned=False)
    app, _ = v.credits_by_cause(apportioned=True)
    assert total == 1_211_750 == sum(raw.values()) == sum(app.values())
    assert raw == {"keying": 214_250, "stale": 623_500, "none": 374_000}
    assert app == {"keying": 181_050, "stale": 418_500, "none": 612_200}
    assert v.credits_value() == {"keying": 108_630, "stale": 334_800}


def test_only_named_and_evidenced_decisions_count():
    total, counted, unq = v.decisions_value()
    assert total == 216_100 and len(counted) == 3 and len(unq) == 2


def test_agent_cannot_start():
    ready, rows, blockers = v.agent_readiness()
    assert len(ready) == 3 and len(rows) == 11 and len(blockers) == 20
    assert v.agent_value(0.90) == 1_512_900


def test_break_even_is_one_minus_cost_ratio():
    assert v.break_even(1, 5) == 0.8          # the (0, 1, 5) cost model in the cost-aware abstention study
    p = {f: round(t, 4) for f, _, _, t in v.thresholds()}
    assert p["pod_delivery_date"] == 0.9991 and p["customs_hs_code"] == 0.9998


def test_value_map_totals():
    lines = v.value_map()
    g = v.totals_by_grade(lines)
    assert round(g["A"]) == 1_180_000 and round(g["B"]) == 1_937_617 and g["D"] == 0
    assert round(sum(x for _, _, x in m.VENDOR_LINES)) == 13_746_500


def test_ch02_exercises_numbers(capsys):
    from westbrook_kit import ch02_exercises as e
    e.ex1_apportion(); e.ex2_tornado(); e.ex3_thresholds(); e.ex4_harrow()
    out = capsys.readouterr().out
    assert "C-2025-14 data share 1.00: stale credits $ 623,500  prevented $ 498,800" in out
    assert "hours per change after migration   -50%: $  3,339,467  +50%: $  2,895,767  swing $  443,700" in out
    assert "threshold break-even (0.9991): auto    7/2000, wrong among auto   1" in out
    assert "validated against the TMS delivery event: 1819/2000 confirmed without a person" in out
    assert "rev_finance_mart     days within $25,000: 10/14" in out
    assert "after revenue reconciles: 60.0%, $699,840" in out
