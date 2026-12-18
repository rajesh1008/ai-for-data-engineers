"""Pins the mechanisms behind every Chapter 31 number. No model is
called; every feed, batch, load and incident is invented."""

import contextlib
import datetime as dt
import io
import pathlib

from westbrook_kit import autopsy31 as A
from westbrook_kit import ch31, ch31_exercises
from westbrook_kit import fresh30 as F0
from westbrook_kit import shipment_answer as S
from westbrook_kit import sqlgov as Q

F = A.F
QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
T0 = dt.datetime(2028, 1, 3, 3, 0)


def test_chapter_30_is_untouched_and_the_window_is_a_copy():
    assert F0.D0 == dt.date(2027, 9, 1) and F0.DAYS == 91
    assert F.D0 == dt.date(2027, 12, 1) and F.DAYS == 62
    assert len(F0.make_history()[1]) == 12
    assert F.make_asks is not F0.make_asks


def test_the_nine_day_stall_is_planted_exactly():
    h, inc = A.history()
    x = A.stall()
    assert len(inc) == 2 and x.start == T0
    assert (
        dt.datetime(2028, 1, 12, 2, 0)
        < x.end
        < dt.datetime(2028, 1, 12, 3, 0)
    )
    bs = [b for b in h["loads"] if b.kind == "stall"]
    assert len(bs) == 13 and len({b.wm for b in bs[4:]}) == 1
    assert all(b.status == "success" for b in bs)
    assert all(abs(b.ratio - 1) < 0.2 for b in bs[4:] if b.ratio)
    assert A.cause(x) == "checkpoint"
    assert A.cause(A.ch30_stall()) == "replica"


def test_only_event_time_lag_and_extract_lag_see_the_stall():
    x = A.stall()
    seen = {c: A.first_flag(c, x) for c in A.CONTROLS}
    for c in (
        "job status",
        "arrival",
        "volume",
        "nulls",
        "replica lag",
    ):
        assert seen[c] is None, c
    assert seen["event-time lag"] == 210
    assert seen["extract lag to source"] == 0
    assert seen["scorecard lag"] == 390


def test_a_replica_monitor_sees_chapter_30s_stall_not_this_one():
    y = A.ch30_stall()
    assert A.first_flag("replica lag", y) == -120
    assert A.first_flag("extract lag to source", y) is None
    assert A.first_flag("event-time lag", y) == 210


def test_the_board_dates_the_breach_from_the_first_flag():
    b = A.board()
    br = b.breach("loads", dt.datetime(2028, 1, 11, 9, 0))
    assert br["since"] == dt.datetime(2028, 1, 3, 6, 30)
    assert br["last_good"] == dt.datetime(2028, 1, 2)
    assert br["level"] == 2 and br["owner"] == "Ray Marchant"
    assert b.at("loads", dt.datetime(2028, 1, 3, 9, 0))[0] == 1
    assert b.at("loads", dt.datetime(2028, 1, 3, 13, 0))[0] == 2
    assert b.at("loads", dt.datetime(2028, 1, 12, 9, 0))[0] == 0


def test_a_stale_table_only_hides_events_and_never_improves_a_figure():
    rows = A.shipments()
    v = A.warehouse_view(rows, dt.datetime(2028, 1, 2))
    assert all(r["ship_date"] < dt.date(2028, 1, 2) for r in v)
    assert all(
        r["delivered_date"] is None
        or r["delivered_date"] < dt.date(2028, 1, 2)
        for r in v
    )
    full = A.warehouse_view(rows, dt.datetime(2028, 2, 1))
    assert len(full) == len(rows)
    for n in range(1, 10):
        t = A.at(A.day_n(n), 10)
        for c in A.carriers():
            (rs, _, _), (rt, _, _) = A.figure(c["carrier_id"], t)
            assert rs <= rt + 1e-9
    d = dt.date(2028, 1, 11)
    ref = S.on_time_figures(
        A.warehouse_view(rows, dt.datetime(2028, 1, 11)), "CAR-001", d
    )
    assert (
        A.figure("CAR-001", A.at(d, 10), wm=dt.datetime(2028, 1, 11))[0]
        == ref
    )


def test_the_log_shows_the_gate_working_and_the_reports_outside_it():
    log = A.figure_log()
    assert len(log) == 74
    desk = [s for s in log if s.audience == A.AUDIENCES[0]]
    assert len(desk) == 62
    assert [s.action for s in desk].count("serve") == 0
    assert [s.action for s in desk].count("label") == 3
    assert len(A.served_in_breach_unlabelled(log)) == 12
    g = A.figure_log(gate_reports=True)
    assert A.served_in_breach_unlabelled(g) == []
    assert all(s.in_breach for s in log)


def test_a_gate_on_the_scorecards_own_flag_misses_the_first_figure():
    miss = A.unlabelled_if_scorecard_only()
    assert [s.t for s in miss] == [dt.datetime(2028, 1, 3, 7, 0)]
    assert A.board().at("loads", miss[0].t)[0] == 1


def test_the_recall_list_is_the_unlabelled_figures_with_their_age():
    rl = A.recall_list()
    assert len(rl) == 12 and sum(s.acted_on for s in rl) == 2
    assert [s.age_h for s in rl][0] == 31 and max(
        s.age_h for s in rl
    ) == 226
    assert {s.audience for s in rl} == set(A.AUDIENCES[1:])
    assert len(A.desk_list()) == 27


def test_five_notices_went_and_four_were_not_owed():
    rep = A.notices(A.REPORT_DAYS[1])
    assert sum(r["sent"] for r in rep) == 5
    assert sum(r["owed"] for r in rep) == 1
    assert [r["carrier"] for r in rep if r["owed"]] == ["CAR-012"]
    assert round(A.holdback(rep)) == 8327
    assert not any(r["sent"] for r in A.notices(A.REPORT_DAYS[0]))
    for r in rep:
        if r["sent"]:
            assert r["low_shown"] and r["shown"] < A.SERVICE_LEVEL


def test_the_response_route_sets_the_count_of_figures_served():
    x = A.stall()
    a = A.route_outcome(A.at(A.day_n(9), 15), x.end)
    assert (a["unlabelled"], a["notices"]) == (12, 5)
    b = A.route_outcome(A.at(A.day_n(1), 9))
    assert (b["unlabelled"], b["notices"]) == (1, 0)
    assert b["end"] == dt.datetime(2028, 1, 4, 3, 0)
    c = A.route_outcome(A.at(A.day_n(2), 9))
    assert c["unlabelled"] == 3
    assert (
        A.route_outcome(A.at(A.day_n(1), 9), None, True)["unlabelled"]
        == 0
    )


def test_the_review_is_generated_from_the_data_and_its_actions_are_fit():
    r = A.review()
    assert len(r.facts) == 6 and len(r.actions) == 7
    assert any("12 figures" in f for f in r.facts)
    assert not any(A.action_problems(a) for a in r.actions)
    bad = A.Action("improve monitoring", "", None, "")
    assert A.action_problems(bad) == [
        "no owner",
        "no date",
        "no measure",
        "a wish, not a change",
    ]


def test_the_gate_reads_tables_from_the_plan_on_the_stall_mornings():
    D = Q.make_data()
    sql = Q.compile_metric(
        "claim_count", carrier="CAR-001", **Q.window("September")
    )
    got = []
    for t in (
        dt.datetime(2028, 1, 2, 9, 0),
        dt.datetime(2028, 1, 3, 9, 8),
        dt.datetime(2028, 1, 11, 9, 0),
    ):
        s = Q.Session(Q.build_db(D), "ops_analyst")
        a = F.answer(sql, s, A.board(), t)
        s.close()
        assert a["gate"]["tables"] == ["claims", "loads"]
        got.append(a["action"])
        assert a.get("flags", []) == []
    assert got == ["serve", "label", "block"]


def test_the_lab_and_exercise_outputs_match_their_pins():
    for mod, name in (
        (ch31, "ch31_lab_output.txt"),
        (ch31_exercises, "ch31_exercises_output.txt"),
    ):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.main()
        assert buf.getvalue() == (QA / name).read_text(), name
        assert all(len(l) <= 72 for l in buf.getvalue().splitlines())
