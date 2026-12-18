"""Pins the mechanisms behind every Chapter 57 number. Nothing is
called; no model, network or vendor. All synthetic."""

import contextlib
from dataclasses import replace
from decimal import Decimal
import io
import pathlib

from westbrook_kit import ch57, ch57_exercises as XE
from westbrook_kit import roadmap57 as R
from westbrook_kit import system56 as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_reuses_system56_register_without_editing():
    assert R.S is S
    assert len(S.register56()) == 76
    assert S.register56()[-1]["chain"] == "368c242f30bb"


def test_six_autonomy_levels_l0_to_l5():
    assert [s.level for s in R.STAGES] == [
        "L0",
        "L1",
        "L2",
        "L3",
        "L4",
        "L5",
    ]


def test_six_quarters_match_westbrook_calendar():
    assert [q.quarter for q in R.QUARTERS] == [
        "2028-Q1",
        "2028-Q2",
        "2028-Q3",
        "2028-Q4",
        "2029-Q1",
        "2029-Q2",
    ]


def test_q1_2029_adoption_matches_chapter_52():
    q5 = R.QUARTERS[4]
    assert q5.quarter == "2029-Q1"
    assert q5.kept_users == 84
    assert R.TOTAL_SEATS == 164


def test_tca_includes_all_three_cost_pools():
    for q in R.QUARTERS:
        expected = (
            q.model_infra_usd
            + q.platform_build_usd
            + q.review_rework_usd
        )
        assert R.quarter_tca(q) == expected


def test_unit_cost_declines_monotonically_over_six_quarters():
    units = [R.unit_cost(q) for q in R.QUARTERS]
    assert all(units[i] > units[i + 1] for i in range(len(units) - 1))


def test_hard_and_full_payback_separated():
    rows = R.ledger()
    assert R.payback_quarter(rows, include_capacity=False) == "2029-Q1"
    assert R.payback_quarter(rows, include_capacity=True) == "2028-Q4"
    assert rows[-1]["cum_net_full"] > rows[-1]["cum_net_hard"]


def test_scenarios_ordered_downside_base_upside():
    scs = {s["name"]: s for s in R.scenario_table()}
    assert scs["downside"]["net_hard"] < scs["base"]["net_hard"]
    assert scs["base"]["net_hard"] < scs["upside"]["net_hard"]
    assert scs["downside"]["payback"] == "not reached"
    assert scs["upside"]["payback"] == "2028-Q4"


def test_cancelled_option_has_negative_hard_net():
    c = R.CANCELLED_OPTION
    assert c["projected_hard_benefit_usd"] < c["projected_tca_usd"]
    assert c["alternative_cost_usd"] < c["projected_tca_usd"]


def test_q2_2029_passes_l3_gate():
    ok, fails = R.evaluate_gate("L3", R.QUARTERS[-1])
    assert ok and fails == []


def test_q2_2029_refuses_premature_l4_promotion():
    ok, fails = R.evaluate_gate("L4", R.QUARTERS[-1])
    assert not ok
    assert len(fails) == 6
    assert any("observed" in f for f in fails)
    assert any("clean_q" in f for f in fails)


def test_l5_is_always_refused_out_of_scope():
    ok, fails = R.evaluate_gate("L5", R.QUARTERS[-1])
    assert not ok
    assert fails == ["L5 is out of scope by board policy"]


def test_refusal_rate_too_low_fails_gate():
    q_low = replace(R.QUARTERS[-1], refusal_rate=0.01)
    ok, fails = R.evaluate_gate("L3", q_low)
    assert not ok
    assert any("refusal" in f for f in fails)


def test_register_extends_56_by_one_line_chaining_head():
    es = R.register57()
    assert len(es) == 77
    assert es[-1]["gate"] == 57
    assert es[-1]["recorded"] == "2029-08-16"
    assert es[:76] == S.register56()
    assert es[-2]["chain"] == "368c242f30bb"


def test_pinned_outputs_fit_72_columns():
    for name in ("ch57_lab_output.txt", "ch57_exercises_output.txt"):
        lines = (QA / name).read_text().splitlines()
        assert all(len(l) <= 72 for l in lines)


def test_lab_and_exercises_match_pins():
    for mod, name in ((ch57, "ch57_lab"), (XE, "ch57_exercises")):
        assert run(mod) == (QA / f"{name}_output.txt").read_text()
