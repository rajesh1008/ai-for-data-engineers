"""Pins the mechanisms behind every Chapter 58 number. Nothing is
called; no model, network or vendor. All synthetic."""

import contextlib
from dataclasses import replace
from decimal import Decimal
import io
import pathlib

from westbrook_kit import ch58, ch58_exercises as XE
from westbrook_kit import roadmap57 as R
from westbrook_kit import table58 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_reuses_roadmap57_register_without_editing():
    assert T.R is R
    assert len(R.register57()) == 77
    assert R.register57()[-1]["chain"] == "9044505ae81f"


def test_bakeoff_weights_sum_to_one():
    assert abs(sum(T.BAKEOFF_WEIGHTS.values()) - 1.0) < 1e-9


def test_public_benchmark_leader_vetoed_on_portability_and_provenance():
    rows = T.bakeoff_table(include_rework=True)
    northstar = next(r for r in rows if r["name"] == "Northstar Cloud")
    assert northstar["public_bench_pct"] == max(b.public_bench_pct for b in T.VENDOR_BIDS)
    assert northstar["eligible"] is False
    assert len(northstar["vetoes"]) == 2
    assert rows[0]["name"] == "Vellum AI"
    assert rows[0]["eligible"] is True


def test_all_in_unit_cost_includes_rework():
    for b in T.VENDOR_BIDS:
        assert T.all_in_unit_usd(b, include_rework=True) == b.api_unit_usd + b.rework_unit_usd
        assert T.all_in_unit_usd(b, include_rework=False) == b.api_unit_usd


def test_cfo_review_pack_matches_ch57_ledger():
    cfo = T.cfo_review_pack()
    rows = R.ledger()
    assert cfo["cum_tca_usd"] == rows[-1]["cum_tca"]
    assert cfo["cum_hard_usd"] == rows[-1]["cum_hard"]
    assert cfo["cum_net_hard_usd"] == rows[-1]["cum_net_hard"]
    assert cfo["hard_payback_quarter"] == "2029-Q1"
    assert cfo["passed"] is True
    lo, hi = cfo["unit_cost_range_l3"]
    assert lo < hi


def test_commitment_sensitivity_crosses_breakeven_on_demand_drop():
    rows = {r["demand_factor"]: r for r in T.commitment_sensitivity()}
    assert rows[1.0]["commit_wins"] is True
    assert rows[1.2]["commit_wins"] is True
    assert rows[0.65]["commit_wins"] is False
    assert rows[0.65]["savings_usd"] < Decimal("0.00")


def test_external_audit_qualified_due_to_black_box_stale_control():
    aud = T.evaluate_audit()
    assert aud["total"] == 6
    assert aud["opinion"] == "qualified"
    assert aud["score"] == 75
    assert aud["black_box_only"] == ["AUD-05"]
    assert aud["stale"] == ["AUD-05"]


def test_audit_opinion_becomes_unqualified_when_major_remediated():
    fixed = tuple(
        replace(c, access_tier="outside_the_box", tamper_evident=True,
                independent_verify=True, evidence_fresh_days=10, finding="pass")
        if c.control_id == "AUD-05" else c
        for c in T.AUDIT_CONTROLS
    )
    aud = T.evaluate_audit(fixed)
    assert aud["opinion"] == "unqualified"
    assert aud["score"] == 95
    assert aud["black_box_only"] == []
    assert aud["stale"] == []


def test_audit_opinion_adverse_on_critical_finding():
    crit = tuple(
        replace(c, finding="critical") if c.control_id == "AUD-01" else c
        for c in T.AUDIT_CONTROLS
    )
    assert T.evaluate_audit(crit)["opinion"] == "adverse"


def test_cloud_sla_tiers_match_bedrock_schedule():
    assert T.cloud_sla_credit_pct(99.95) == Decimal("0.00")
    assert T.cloud_sla_credit_pct(99.50) == Decimal("0.10")
    assert T.cloud_sla_credit_pct(97.00) == Decimal("0.25")
    assert T.cloud_sla_credit_pct(94.99) == Decimal("1.00")


def test_customer_sla_detects_silent_breach_under_green_cloud_uptime():
    sla = T.evaluate_customer_sla()
    assert sla["uptime_pct"] >= 99.9
    assert sla["cloud_credit_usd"] == Decimal("0.00")
    assert sla["silent_breach"] is True
    assert len(sla["breaches"]) == 2
    assert sla["westbrook_credit_pct"] == Decimal("0.20")
    assert sla["westbrook_credit_usd"] == Decimal("3600.00")


def test_fde_station_weights_sum_to_one():
    assert abs(sum(w for _, w in T.FDE_STATIONS) - 1.0) < 1e-9


def test_hiring_panel_decisions_cover_hire_veto_and_recalibrate():
    out = {c.candidate_id: T.evaluate_candidate(c) for c in T.CANDIDATES}
    assert out["CAND-01"]["decision"] == "hire"
    assert out["CAND-02"]["decision"] == "no_hire"
    assert out["CAND-02"]["composite"] >= T.MIN_COMPOSITE
    assert len(out["CAND-02"]["floor_fails"]) == 1
    assert out["CAND-03"]["decision"] == "recalibrate"
    assert len(out["CAND-03"]["spread_flags"]) == 1


def test_hiring_panel_recalibrated_candidate_moves_to_hire():
    cand3 = next(c for c in T.CANDIDATES if c.candidate_id == "CAND-03")
    recal = replace(
        cand3,
        scores={**cand3.scores, "live_data_debugging": (3, 3, 3)},
    )
    res = T.evaluate_candidate(recal)
    assert res["decision"] == "hire"
    assert res["spread_flags"] == []


def test_register58_appends_line_78_chained_from_line_77():
    es = T.register58()
    assert len(es) == 78
    assert es[-2]["chain"] == "9044505ae81f"
    assert es[-1]["gate"] == 58
    assert es[-1]["recorded"] == "2029-08-23"
    assert es[-1]["digest"] == T.table58_digest()
    assert es[-1]["chain"] == T.P.entry_hash(
        es[-2]["chain"], {k: v for k, v in es[-1].items() if k != "chain"}
    )


def test_deterministic_digest_and_chain():
    assert T.table58_digest() == T.table58_digest()
    assert T.register58()[-1]["chain"] == T.register58()[-1]["chain"]


def test_ch58_lab_output_matches_pin():
    expected = (QA / "ch58_lab_output.txt").read_text()
    assert run(ch58) == expected


def test_ch58_exercises_output_matches_pin():
    expected = (QA / "ch58_exercises_output.txt").read_text()
    assert run(XE) == expected
