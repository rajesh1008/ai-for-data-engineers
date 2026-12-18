"""Pins every Chapter 14 number quoted in the book. No model is called:
the bridge, query history, row counts, store feeds and sheets are
seeded fixtures (quality.py, lineage.py, watch.py); the tests, the
publish step, the lineage walks, the monitors, the false-alarm
arithmetic, the alert grouping and the authority check are real code."""
from westbrook_kit import lineage as L
from westbrook_kit import quality as Q
from westbrook_kit import watch as W

ROWS, LOADS, POS = Q.clean_rows()
MATRIX = Q.fault_matrix()


def test_clean_build_is_published_with_no_findings():
    assert len(ROWS) == 1272
    assert MATRIX["clean"] == (True, {})


def test_each_fault_is_refused_by_the_tests_that_should_see_it():
    expected = {
        "partial": {"bridge_rows_match_plan": 460,
                    "bridge_equals_plan": 460},
        "doubled": {"bridge_rows_match_plan": 812,
                    "bridge_pair_unique": 812},
        "stale": {"bridge_fresh": 1},
        "renamed": {"bridge_columns": 2},
        "orphans": {"bridge_loads_exist": 40, "bridge_equals_plan": 80},
        "nulls": {"bridge_no_nulls": 60, "bridge_equals_plan": 120},
        "swapped": {"bridge_equals_plan": 100},
    }
    for fault, want in expected.items():
        ok, res = MATRIX[fault]
        assert not ok
        assert {k: n for k, (n, _) in res.items()} == want


def test_units_fault_errors_on_reconcile_and_warns_on_distribution():
    ok, res = MATRIX["units"]
    assert not ok
    assert res["bridge_equals_plan"] == (2544, "error")
    assert res["bridge_cases_typical"] == (1, "warn")


def test_swapped_links_pass_every_cheaper_test():
    """Valid load refs, the right count, unique pairs: only the
    reconciliation with the plan sees them."""
    ok, res = MATRIX["swapped"]
    assert list(res) == ["bridge_equals_plan"]


def test_warn_and_error_thresholds():
    c = [x for x in Q.CHECKS if x.kind == "completeness"][0]
    assert [Q.status(c, n) for n in (0, 1, 5, 6, 60)] == [
        "pass", "warn", "warn", "error", "error"]


def test_unit_test_of_build_logic_sums_split_lines_and_drops_zeros():
    lines = [("H-58101", "PF-745", 261), ("H-58101", "PF-451", 200),
             ("H-58101", "PF-366", 217), ("H-58101", "PF-745", 0),
             ("H-58101", "PF-451", 50)]
    assert Q.bridge_from_plan_lines(lines) == [
        ("H-58101", "PF-366", 217), ("H-58101", "PF-451", 250),
        ("H-58101", "PF-745", 261)]


def test_lineage_walks():
    d = L.downstream(L.EDGES, "po_load_links")
    assert len(d) == 6 and d["order_answers"] == 2
    assert L.downstream(L.EDGES, "po_load_links", depth=1).get(
        "order_answers") is None
    assert len(L.upstream(L.EDGES, "order_answers")) == 5
    assert L.column_sources("order_answers.text") == [
        ("tms_plan.cases", "root")]
    assert len(L.column_impact("tms_plan.cases")) == 6


def test_who_read_the_bridge_on_14_october():
    h = L.query_history()
    tab = L.reads_by_version(h)
    assert sum(tab.values()) == 3722
    assert sum(n for (_, s), n in tab.items() if s != "complete") == 2430
    assert tab[("svc-portal", "partial")] == 1608
    assert L.dark_readers(h) == {"svc-legacy-score": 6,
                                 "svc-tmp-export": 54, "svc-ml-eta": 120}
    ev = L.run_events(h)
    hit, jobs, taint = L.impact(ev)
    assert (len(ev), len(hit)) == (605, 397)
    assert jobs == {"order_composition": 53, "customer_portal": 318,
                    "carrier_recon": 15, "dock_board": 11}
    assert "freight_accruals" in taint and len(taint) == 6


def test_monitors_on_october():
    got = {m: {k: v for k, v in W.score(m).items() if k != "days"}
           for m in W.MONITORS}
    assert got["fixed"] == dict(alerts=13, caught=3, false=10, missed=0)
    assert got["rolling"] == dict(alerts=1, caught=1, false=0, missed=2)
    assert got["weekday"] == dict(alerts=4, caught=3, false=1, missed=0)
    assert str(W.score("weekday")["days"][0]) == "2026-10-12"


def test_false_alarm_arithmetic_and_simulation():
    e, p = W.false_alarm_load(300, 0.01)
    assert e == 3.0 and round(p, 3) == 0.951
    assert round(W.false_alarm_load(300, 0.001)[1], 3) == 0.259
    assert W.simulated_days() == (92, 8, 28)


def test_alert_storm_collapses_to_incidents():
    a = W.storm(["po_load_links"])
    assert sum(a.values()) == 15 and len(a) == 7
    assert W.incidents(a) == ["po_load_links"]
    b = W.storm(["po_load_links", "carrier_estimates"])
    assert sum(b.values()) == 28
    assert W.incidents(b) == ["carrier_estimates", "po_load_links"]


def test_harrow_feeds_and_saltmarsh_sheet():
    f = W.harrow_feeds()
    assert W.harrow_monitor(f, "flat") == dict(checks=900, caught=3,
                                               false=118)
    assert W.harrow_monitor(f, "weekday") == dict(checks=900, caught=3,
                                                  false=5)
    s = W.saltmarsh_sheet()
    assert (s["stale"], s["doubled"], s["date"], s["both"]) == (4, 2, 4, 6)


def test_triage_authority_extends_chapter_13_rule():
    assert W.authorise("draft_incident_note") == "run"
    assert W.authorise("propose_rerun") == "queued"
    assert W.authorise("propose_threshold_change", "Kasia Dziedzic") \
        == "run as Kasia Dziedzic"
    for a in ("mute_alert", "edit_threshold", "disable_check",
              "mark_success", "not_a_real_action"):
        assert W.authorise(a) == "refused"


def test_ch14_outputs_match_pinned(capsys):
    import pathlib
    from westbrook_kit import ch14, ch14_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch14.main()
    lab = capsys.readouterr().out
    ch14_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch14_{name}_output.txt"
        if pinned.exists():
            assert out == pinned.read_text()
    assert "swapped  refused   equals_plan 100 error" in lab
    assert "date check holds 4" in ex
