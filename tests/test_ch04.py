"""Pins every Chapter 4 number quoted in the book. Every model answer comes from the deterministic
stand-ins in phase2.py; the field checker, the deterministic checks and the harness are real code."""
from westbrook_kit import phase2 as P


def test_field_checker_separates_wrong_from_invented():
    assert P.field_check(34.0, 34.0) == P.RIGHT
    assert P.field_check(38.0, 34.0) == P.WRONG
    assert P.field_check(35.0, None) == P.INVENTED            # the input does not contain the answer
    assert P.field_check(None, None) == P.DECLINED_OK
    assert P.field_check(None, 80.0) == P.MISSED


def test_the_five_against_brightlines_claims():
    t = {k: P.tally(v) for k, v in P.run_all().items()}
    assert [(t[k]["right"], t[k]["n"]) for k in t] == [(12, 20), (9, 20), (38, 40), (9, 20), (64, 80)]
    assert sum(x["right"] for x in t.values()) == 132 and sum(x["n"] for x in t.values()) == 180
    assert [t[k]["accepted_wrong"] for k in t] == [2, 0, 2, 6, 1]


def test_contract_configurations():
    got = [P.tally(P.run_contracts(c)) for c in P.CONTRACT_CONFIGS.values()]
    assert [(g["right"], g["invented"], g["accepted"], g["accepted_wrong"]) for g in got] == [(12, 3, 4, 2), (12, 3, 16, 4), (18, 0, 15, 0)]
    assert P.contract_truth("Kettering Linehaul", "fuel_surcharge_cap_pct") == 34.0     # Amendment 1 wins
    assert P.contract_truth("Tamarack Haulage", "liability_usd_per_lb") is None          # the contract is silent


def test_logs_summariser_names_symptoms_and_checks_name_causes():
    t = P.tally(P.run_logs())
    assert (t["right"], t["routed"], t["accepted_wrong"]) == (9, 11, 0)
    assert P.deterministic_log_share() == (18, 20)
    assert P.tally(P.run_logs(window_lines=10_000))["right"] == 9        # a bigger window does not help
    runs = {r.run_id: r for r in P.build_runs()}
    assert P.log_summariser(runs["RUN-13"]) == "database connection timeout" and P.log_checks(runs["RUN-13"]) == "killed by scheduler"


def test_photos_expected_count_hides_short_loads():
    blind, anchored = P.tally(P.run_photos(False)), P.tally(P.run_photos(True))
    assert (blind["right"], blind["routed"], blind["accepted_wrong"]) == (31, 12, 0)
    assert (anchored["right"], anchored["routed"], anchored["accepted_wrong"]) == (38, 3, 2)


def test_query_log_baseline_and_floor():
    t0, t3 = P.tally(P.run_query_log(0.0)), P.tally(P.run_query_log(0.30))
    assert (t0["right"], t0["accepted_wrong"], t0["routed"]) == (9, 6, 7)
    assert (t3["right"], t3["accepted_wrong"], t3["routed"]) == (10, 4, 8)
    db = P.build_warehouse()
    assert db.execute("SELECT MAX(ship_date) FROM legacy_shipments_v1").fetchone()[0] == "2026-04-08"
    assert P.sql_checks("SELECT COUNT(*) FROM legacy_shipments_v1", "x").startswith("catalogue check")


def test_emails_fields_and_the_injected_instruction():
    em = P.run_emails()
    amt = P.tally([a for a in em if a.field == "amount"])
    assert (amt["right"], amt["wrong"], amt["invented"], amt["accepted_wrong"]) == (14, 3, 3, 1)
    verdict = [a for a in em if a.field == "customer right"]
    assert all(a.route == "AR analyst" for a in verdict) and sum(a.verdict == P.WRONG for a in verdict) == 8
    assert [a.item for a in em if a.note] == ["EM-18"]


def test_ch04_exercise_output(capsys):
    from westbrook_kit import ch04_exercises as e
    e.ex1_contract_checker(); e.ex2_logs_window(); e.ex3_query_floor(); e.ex4_photos(); e.ex5_queue()
    out = capsys.readouterr().out
    assert "invented  3: Prairie/payment_terms_days; Tamarack/fuel_surcharge_cap_pct; Tamarack/liability_usd_per_lb" in out
    assert "register check routes 16 of 20 answers, 10 of them right" in out
    assert "window  10000 lines: summariser right  9 of 20" in out
    assert "3 no similar question" in out and "floor 0.70: answered  4  right  2  accepted wrong 1  declined 16" in out
    assert "blind     counts right by layout: spaced 11/11  adjacent 0/5  double 0/4; sent to a person 9" in out
    assert "PH-JOL-005 door D03: WMS 14, in the photo 13 (adjacent); blind read 10, with expected 14" in out
