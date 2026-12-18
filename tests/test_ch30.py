"""Pins the mechanisms behind every Chapter 30 number. No model is
called; every feed, batch and incident is invented."""

import contextlib
import datetime as dt
import io
import pathlib
from dataclasses import replace

from westbrook_kit import ch30 as L
from westbrook_kit import ch30_exercises as X
from westbrook_kit import fresh30 as F
from westbrook_kit import sqlgov as Q

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
STALL = dt.datetime(2027, 10, 19, 3, 0)


def boards_by_monitor(h):
    return {m: L.monitor_board(h, m) for m in F.MONITORS}


def test_history_is_fixed_and_the_breaches_are_planted_exactly():
    h, inc, hc, incc = L.world()
    assert {f: len(b) for f, b in h.items()} == dict(
        orders=91, loads=91, claims=91, notes=91
    )
    assert len(inc) == 12 and len(incc) == 12
    x = next(i for i in inc if i.feed == "loads" and i.kind == "stall")
    assert x.start == STALL
    assert (
        dt.datetime(2027, 10, 23, 2, 0)
        < x.end
        < dt.datetime(2027, 10, 23, 3, 0)
    )
    stalled = [b for b in h["loads"] if b.kind == "stall"]
    assert len({b.wm for b in stalled}) == 1
    assert all(b.status == "success" for b in stalled)
    assert F.make_history()[0]["loads"][10].arrival == (
        h["loads"][10].arrival
    )


def test_a_clean_history_raises_no_flag_under_any_monitor():
    h, inc = F.make_history(slow_p=0, incidents=[], calendar=F.HOLIDAY)
    cs = {
        f: replace(c, band=0.4)
        for f, c in F.default_contracts(grace=45).items()
    }
    b = F.Board(h, cs)
    for f in F.FEEDS:
        assert b.runs(f) == []


def test_the_silent_stall_is_seen_by_the_watermark_and_nothing_else():
    h, inc, _, _ = L.world()
    x = next(i for i in inc if i.feed == "loads" and i.kind == "stall")
    seen = {}
    for m, b in boards_by_monitor(h).items():
        seen[m] = [
            t
            for t, (lvl, _) in zip(b.t, b.state["loads"])
            if x.start <= t < x.end and lvl
        ]
    assert seen["status"] == seen["arrival"] == []
    assert seen["volume"] == seen["nulls"] == []
    assert seen["watermark"][0] - x.start == dt.timedelta(hours=3.5)


def test_the_replay_chooses_the_thresholds_the_chapter_quotes():
    h, inc, _, _ = L.world()
    assert F.choose(F.sweep_grace(h, inc)) == 45
    assert F.choose(F.sweep_wm(h, inc)) == 30.0
    cs = L.contracts()
    assert {f: c.band for f, c in cs.items()} == dict(
        orders=0.15, loads=0.15, claims=0.4, notes=0.2
    )
    b = F.Board(h, cs)
    train = F.score(b, inc, day_lo=0, day_hi=61)
    assert (train["false"], train["missed"], train["hit"]) == (0, 0, 8)


def test_a_calendar_removes_thanksgiving_but_not_a_slow_batch():
    h, inc, hc, incc = L.world()
    cs = L.contracts()
    plain = F.false_episodes(F.Board(h, cs), inc, 61, 91)
    cal = F.false_episodes(F.Board(hc, cs), incc, 61, 91)
    assert len(plain) == 5 and len(cal) == 1
    assert cal[0][0] == "notes" and cal[0][3] == ["late"]
    assert sum(1 for e in plain if e[3] == ["volume"]) == 4


def test_a_four_batch_null_baseline_adapts_to_the_fault():
    asks = F.make_asks()
    got = {}
    for nw in (4, 14):
        h, inc = F.make_history(calendar=F.HOLIDAY, null_window=nw)
        cs = F.chosen_contracts(*F.make_history(null_window=nw)[:2])
        r = F.run_asks(h, inc, asks, "contract", board=F.Board(h, cs))
        got[nw] = r["served"]
    assert got == {4: 5, 14: 0}


def test_job_dashboards_serve_figures_during_a_breach_the_contract_does_not():
    _, _, hc, incc = L.world()
    asks = F.make_asks()
    r = {}
    for arm in F.ARMS:
        b = L.board_cal() if arm == "contract" else F.arm_board(hc, arm)
        r[arm] = F.run_asks(hc, incc, asks, arm, board=b)
    assert [r[a]["in_breach"] for a in F.ARMS] == [47] * 4
    assert [r[a]["served"] for a in F.ARMS] == [47, 45, 41, 0]
    assert r["contract"]["labelled"] == 4
    assert r["contract"]["blocked"] == 43
    assert r["contract"]["false_block"] == 0
    assert r["ungated"]["blocked"] == 0


def test_a_derived_table_succeeds_while_inheriting_the_stall():
    h, inc, _, _ = L.world()
    sc = F.scorecard_batches(h)
    assert len(sc) == 91 and all(b.status == "success" for b in sc)
    assert F.scorecard_stale_ticks(sc) / 2 == 112.0
    assert (
        F.scorecard_stale_ticks(F.scorecard_batches(h, hour=0, every=1))
        / 2
        == 72.5
    )
    cs = dict(L.contracts())
    for m, expect in (("status", 0), ("arrival", 0)):
        cs["scorecard"] = replace(F.scorecard_contract(), monitors=(m,))
        b = F.Board(h, cs, extra={"scorecard": sc})
        assert (
            sum(1 for lvl, _ in b.state["scorecard"] if lvl) == expect
        )
    cs["scorecard"] = replace(
        F.scorecard_contract(), monitors=("watermark",)
    )
    b = F.Board(h, cs, extra={"scorecard": sc})
    assert sum(1 for lvl, _ in b.state["scorecard"] if lvl) == 354


def test_the_gate_serves_labels_and_blocks_with_the_breach_on_the_page():
    D = L.data()
    b = L.board_cal()
    sql = Q.compile_metric(
        "claim_count", carrier="CAR-001", **Q.window("September")
    )
    got = []
    for t in (
        dt.datetime(2027, 10, 18, 9, 0),
        dt.datetime(2027, 10, 19, 9, 8),
        dt.datetime(2027, 10, 21, 9, 0),
    ):
        s = Q.Session(Q.build_db(D), "ops_analyst")
        got.append(F.answer(sql, s, b, t))
        s.close()
    assert [a["action"] for a in got] == ["serve", "label", "block"]
    assert got[0]["rows"] == [(1,)] and got[1]["rows"] == [(1,)]
    assert got[2]["rows"] is None
    txt = F.label_text(got[2]["gate"])
    assert "since 2027-10-19 06:30" in txt
    assert "complete through 2027-10-18 00:00" in txt
    assert got[2]["gate"]["tables"] == ["claims", "loads"]


def test_the_validator_still_runs_first_and_a_write_never_reaches_the_gate():
    D = L.data()
    s = Q.Session(Q.build_db(D), "ops_analyst")
    a = F.answer(
        "delete from loads",
        s,
        L.board_cal(),
        dt.datetime(2027, 10, 18, 9),
    )
    assert a["action"] == "refused"
    s.close()


def test_a_stalled_table_gives_smaller_figures_and_no_check_fires():
    D = L.data()
    full = F.figures(Q.build_db(D), D)
    assert sum(full[0].values()) == 52 and full[2] == 11
    got = {}
    for day in ("2027-09-27", "2027-09-20", "2027-09-10"):
        con = F.stale_db(D, day)
        cnt, val, late = F.figures(con, D)
        got[day] = (sum(cnt.values()), late)
        s = Q.Session(con, "ops_analyst")
        sql = Q.compile_metric(
            "claim_count", carrier="CAR-015", **Q.window("September")
        )
        cols, rows, _, _ = Q.run(sql, s)
        assert Q.result_checks(sql, s, cols, rows) == []
        s.close()
    assert got == {
        "2027-09-27": (45, 9),
        "2027-09-20": (35, 6),
        "2027-09-10": (10, 2),
    }


def test_the_gate_reads_the_tables_the_engine_reports_not_the_text():
    D = L.data()
    for role in ("ops_analyst", "admin"):
        s = Q.Session(Q.build_db(D), role)
        got = [
            F.tables_read(q, s)
            for q in (
                "select count(*) from claims join loads using (load_id)",
                "select 1 from claims, loads",
                'select count(*) from "loads"',
                "select 'from notes' as x",
                "with t as (select load_id from loads) "
                "select count(*) from t",
                "select (select count(*) from claims) from sites",
            )
        ]
        assert got == [
            ["claims", "loads"],
            ["claims", "loads"],
            ["loads"],
            [],
            ["loads"],
            ["claims", "sites"],
        ], role
        if role == "ops_analyst":
            assert s.denials == []
        s.close()


def test_the_exercises_and_the_lab_reproduce_in_two_runs():
    for mod, name in (
        (L, "ch30_lab_output.txt"),
        (X, "ch30_exercises_output.txt"),
    ):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.main()
        assert buf.getvalue() == (QA / name).read_text(), name
