"""Unit tests for Chapter 59 (patterns59, ch59, ch59_exercises)."""

import io
from contextlib import redirect_stdout
from decimal import Decimal

from westbrook_kit import ch59, ch59_exercises, patterns59 as P59, table58 as T58


def test_catalogue_counts():
    assert len(P59.PATTERNS) == 12
    assert len(P59.ANTIPATTERNS) == 12
    assert len({p.code for p in P59.PATTERNS}) == 12
    assert len({a.code for a in P59.ANTIPATTERNS}) == 12


def test_antipatterns_map_to_valid_patterns():
    valid = {p.code for p in P59.PATTERNS}
    for a in P59.ANTIPATTERNS:
        assert a.paired_pattern in valid


def test_westbrook_estate_clean():
    res = P59.audit_estate_full(P59.WESTBROOK_ESTATE)
    assert res["static_pass"] is True
    assert res["passed_rules"] == 12
    assert res["two_revenues_detected"] is False
    assert res["revenue_delta_usd"] == Decimal("0.00")
    assert res["overall_clean"] is True


def test_harrow_pike_audit_three_findings():
    res = P59.audit_estate_full(P59.HARROW_PIKE_ESTATE)
    assert res["static_pass"] is False
    assert res["passed_rules"] == 9
    assert [f["code"] for f in res["findings"]] == ["P02", "P06", "P12"]
    assert res["two_revenues_detected"] is True
    assert res["revenue_delta_usd"] == Decimal("142400.00")
    assert res["overall_clean"] is False


def test_failure_injection_passes_linter_still_two_revenues():
    res = P59.audit_estate_full(P59.SHADOW_TWO_REVENUES_ESTATE)
    assert res["static_pass"] is True
    assert res["passed_rules"] == 12
    assert res["two_revenues_detected"] is True
    assert res["revenue_delta_usd"] == Decimal("129250.00")
    assert res["revenue_delta_pct"] == 2.68
    assert res["overall_clean"] is False


def test_golden_60_migration_aggregate_up_items_regressed():
    m = P59.evaluate_migration()
    assert m["total_items"] == 60
    assert m["gen_n_pass"] == 51
    assert m["gen_n2_strict_pass"] == 55
    assert m["aggregate_delta_pp"] == 6.7
    assert m["improved_count"] == 8
    assert m["regressed_count"] == 4
    assert m["gate_passed"] is False


def test_migration_contract_caught_vs_silent_drift():
    m = P59.evaluate_migration()
    assert m["caught_by_contract_ids"] == ["G09", "G10"]
    assert m["missed_by_contract_ids"] == ["G11", "G12"]
    assert m["silent_revenue_shift_usd"] == Decimal("41800.00")
    assert m["gen_n2_loose_pass"] == 57
    assert m["loose_delta_pp"] == 10.0


def test_migration_gate_with_nonzero_ceiling():
    m = P59.evaluate_migration(max_regressed_items=4)
    assert m["gate_passed"] is True


def test_renaming_cycle_classifier():
    verdicts = {p.label: P59.evaluate_layer_pitch(p)["verdict"] for p in P59.RENAMING_PITCHES}
    assert verdicts["Enterprise Data Dictionary"] == "relabel_only"
    assert verdicts["Semantic Layer (governed metrics)"] == "partial"
    assert verdicts["Context Layer / Enterprise Ontology"] == "durable"
    assert verdicts["Agent Data API (untested pitch)"] == "relabel_only"


def test_register59_chains_from_register58():
    r58 = T58.register58()
    r59 = P59.register59()
    assert len(r58) == 78
    assert len(r59) == 79
    assert r59[:-1] == r58
    assert r59[-2]["chain"].startswith("43416c24974b")
    assert r59[-1]["gate"] == 59
    assert r59[-1]["recorded"] == "2029-09-14"


def test_digest_deterministic():
    assert P59.patterns59_digest() == P59.patterns59_digest()
    assert len(P59.patterns59_digest()) == 12


def test_summary_fields():
    s = P59.chapter59_summary()
    assert s["patterns_count"] == 12
    assert s["antipatterns_count"] == 12
    assert s["westbrook_clean"] is True
    assert s["shadow_static_pass"] is True
    assert s["shadow_two_revenues"] is True
    assert s["migration_gate_passed"] is False


def test_ch59_lab_cli_runs():
    buf = io.StringIO()
    with redirect_stdout(buf):
        ch59.main()
    out = buf.getvalue()
    assert "======== 1. twelve patterns that held" in out
    assert "======== 7. register line 79" in out
    assert "43416c24974b" in out


def test_ch59_exercises_cli_runs():
    buf = io.StringIO()
    with redirect_stdout(buf):
        ch59_exercises.main()
    out = buf.getvalue()
    assert "======== 59.1 Alder & Finch" in out
    assert "======== 59.4 Dunmore Logistics" in out


def test_reconcile_tolerance_edge():
    est = P59.EstateConfig("Edge", {}, P59.money("100.00"), P59.money("100.01"), "penny")
    r = P59.reconcile_revenue_views(est, tolerance_usd=Decimal("0.01"))
    assert r["two_revenues_detected"] is False
    r2 = P59.reconcile_revenue_views(est, tolerance_usd=Decimal("0.00"))
    assert r2["two_revenues_detected"] is True


def test_custom_pitch_scores():
    p = P59.LayerPitch("Custom", "2028", True, True, False, False)
    r = P59.evaluate_layer_pitch(p)
    assert r["score"] == 2
    assert r["verdict"] == "partial"


def test_all_patterns_have_unique_check_keys():
    keys = [p.check_key for p in P59.PATTERNS]
    assert len(keys) == len(set(keys)) == 12


def test_harrow_pike_revenue_delta_pct():
    r = P59.reconcile_revenue_views(P59.HARROW_PIKE_ESTATE)
    assert r["delta_pct"] == 2.25
