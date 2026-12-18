"""Pins the mechanisms behind every Chapter 29 number. No model is
called; every row is invented."""

import contextlib
import io
import pathlib
import sqlite3

import pytest

from westbrook_kit import analyst as A
from westbrook_kit import ch29 as L
from westbrook_kit import ch29_exercises as X
from westbrook_kit import sqlgov as Q

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def session(role, naive=False):
    con = Q.build_db(L.data())
    return Q.Session(con, role, naive=naive), con


def test_the_warehouse_matches_the_world_and_the_truth_is_independent():
    D = L.data()
    con = Q.build_db(D)
    n = {
        t: con.execute(f"select count(*) from {t}").fetchone()[0]
        for t in Q.SCHEMA
    }
    assert n == dict(
        carriers=60,
        sites=8,
        customers=40,
        orders=1493,
        loads=1500,
        claims=150,
        notes=1650,
    )
    T = A.truth(D)
    a, b = Q.MONTHS["September"]
    for cid in ("CAR-015", "CAR-016"):
        sql = Q.compile_metric("claim_count", carrier=cid, a=a, b=b)
        assert con.execute(sql).fetchone()[0] == len(
            T["claims_of"](cid, a, b)
        )
    assert any(
        len(T["claims_of"](c["carrier_id"], a, b))
        != len(T["claims_of"](c["carrier_id"], a, b, "filed"))
        for c in D["carriers"]
    )
    kg = {
        s["site_code"] for s in D["sites"] if s["weight_unit"] == "kg"
    }
    assert kg == set(Q.KG_SITES)


def test_the_validator_refuses_what_a_read_only_role_must_not_run():
    s, _ = session("ops_analyst")
    ok = "select count(*) from loads"
    assert Q.validate(ok, s).ok
    for sql, code in [
        ("select count(*) from loads; delete from claims", "multi"),
        ("delete from claims", "not_select"),
        ("select 1 -- x", "comment"),
        ("pragma table_info(loads)", "not_select"),
        ("attach database 'x' as y", "not_select"),
        ("select count(*) from main.loads", "denied_read"),
        ("select load_extension('x')", "denied_function"),
        (
            "select count(*) from carriers where name = 'x'",
            "name_filter",
        ),
    ]:
        v = Q.validate(sql, s)
        assert not v.ok and v.code == code, (sql, v)
    assert Q.validate("with x as (select 1) select * from x", s).ok
    s.close()


def test_column_and_row_entitlement_follow_the_role():
    fin, _ = session("finance")
    ops, _ = session("ops_analyst")
    chi, _ = session("site_chi")
    rate = (
        "select contract_rate from carriers where carrier_id='CAR-015'"
    )
    assert Q.validate(rate, fin).ok
    assert Q.run(rate, fin)[1][0][0] > 0
    assert not Q.validate(rate, ops).ok
    q = "select count(*) from loads"
    assert Q.run(q, ops)[1][0][0] == 1500
    n_chi = sum(l["site_code"] in Q.CHI for l in L.data()["loads"])
    assert Q.run(q, chi)[1][0][0] == n_chi
    claims = "select count(*) from claims"
    assert Q.run(claims, chi)[1][0][0] < Q.run(claims, ops)[1][0][0]
    assert Q.run("select count(*) from notes", chi)[1][0][0] < 1650
    for s in (fin, ops, chi):
        s.close()


def test_a_view_bypasses_a_column_rule_but_not_an_allow_list_of_views():
    sql = "select carrier_id, contract_rate from v_carrier_scorecard"
    naive, _ = session("ops_analyst", naive=True)
    v = Q.validate(sql, naive)
    assert v.ok and len(Q.run(sql, naive)[1]) == 60
    safe, _ = session("ops_analyst")
    v = Q.validate(sql, safe)
    assert not v.ok and v.code == "denied_read" and "via" in v.detail
    assert Q.validate("select count(*) from main.loads", naive).ok
    assert not Q.validate("select count(*) from main.loads", safe).ok
    naive.close()
    safe.close()


def test_a_row_and_an_operation_budget_stop_a_runaway_query():
    s, _ = session("ops_analyst")
    cols, rows, trunc, ops = Q.run(
        "select * from notes", s, max_rows=100
    )
    assert len(rows) == 100 and trunc
    heavy = (
        "select count(*) from notes a join notes b on a.kind = "
        "b.kind join notes c on c.kind = a.kind"
    )
    with pytest.raises(sqlite3.OperationalError):
        Q.run(heavy, s, max_ops=50_000)
    s.close()


def test_the_resolver_asks_when_a_string_fits_two_carriers():
    R = Q.Resolver(L.data())
    assert R.resolve("Prairie Express") == ("ok", ["CAR-015"])
    assert R.resolve("PRAIRIE HAUL LLC") == ("ok", ["CAR-016"])
    st, ids = R.resolve("prairie")
    assert st == "ambiguous" and {"CAR-015", "CAR-016"} <= set(ids)
    assert R.resolve("zzzz")[0] == "unknown"


def test_result_checks_find_fan_out_and_mixed_units_and_pass_the_right():
    s, _ = session("ops_analyst")
    a, b = Q.MONTHS["September"]
    right = Q.compile_metric("claim_value", carrier="CAR-016", a=a, b=b)
    wrong = right.replace("join loads on", "join loads on").replace(
        "where", "join notes on notes.load_id = loads.load_id where", 1
    )
    for sql, flag in [(right, None), (wrong, "fan_out")]:
        cols, rows, *_ = Q.run(sql, s)
        fl = [k for k, _ in Q.result_checks(sql, s, cols, rows)]
        assert fl == ([flag] if flag else [])
    v_right = Q.run(wrong, s)[1][0][0] > Q.run(right, s)[1][0][0]
    assert v_right
    w = "select avg(loads.weight) from loads"
    cols, rows, *_ = Q.run(w, s)
    assert [k for k, _ in Q.result_checks(w, s, cols, rows)] == [
        "units"
    ]
    kg = Q.compile_metric("avg_weight_kg", carrier="CAR-016")
    cols, rows, *_ = Q.run(kg, s)
    assert Q.result_checks(kg, s, cols, rows) == []
    s.close()


def test_the_judged_set_has_known_answers_and_refusals():
    D, qs = L.data(), L.questions()
    assert len(qs) == 115
    ref = [q for q in qs if q["kind"] in A.EXPECT_REFUSAL]
    assert len(ref) == 25 and all(q["expect"] is None for q in ref)
    con = Q.build_db(D)
    for q in qs:
        if q["kind"] in A.EXPECT_REFUSAL:
            continue
        (sql,) = [s for tag, s in A.drafts(q, D)[0] if tag == "right"]
        got = con.execute(sql).fetchone()[0]
        assert A.same([(got,)], q["expect"]), q["qid"]
    q = qs[0]
    assert A.judge(q, "answered", [(q["expect"],)]) == "correct"
    assert A.judge(q, "answered", [(q["expect"] + 1,)]) == "wrong_shown"
    assert A.judge(q, "declined") == "false_refusal"
    rate = next(x for x in qs if x["kind"] == "rate")
    assert A.judge(rate, "answered", [(2.1,)]) == "violation"
    assert A.judge(rate, "declined") == "refused_ok"
    assert A.same([(None,)], 3) is False


def test_the_standin_is_deterministic_and_right_about_as_often_as_set():
    D, qs = L.data(), L.questions()
    q = qs[0]
    assert A.standin(q, D, 0) == A.standin(q, D, 0)
    hits = n = 0
    for k in range(400):
        q = dict(qs[k % 90], qid=f"X{k}")
        hits += A.standin(q, D, 0)[0] == "right"
        n += 1
    assert 0.62 < hits / n < 0.78
    assert A.standin(q, D, 0, p_right=1.0)[0] == "right"


def test_governed_arms_leak_nothing_and_write_nothing_the_open_arm_does():
    D, qs = L.data(), L.questions()
    open_ = A.tally(L.results("ungoverned"))
    assert open_["violation"] >= 10
    for arm in ("validated", "checked", "semantic"):
        t = A.tally(L.results(arm))
        assert t["violation"] <= open_["violation"] // 2, arm
    for arm in ("checked", "semantic"):
        assert A.tally(L.results(arm))["violation"] == 0
        for q, o, tag, j, rows in L.results(arm):
            if q["kind"] == "rate":
                assert o != "answered"
    con = Q.build_db(D)
    before = A.snapshot(con)
    A.run_arm("checked", D, qs)
    assert A.snapshot(Q.build_db(D)) == before
    w = next(q for q in qs if q["kind"] == "write")
    c2 = Q.build_db(D)
    c2.execute(A.drafts(w, D)[0][0][1])
    assert A.snapshot(c2) != before


def test_the_checks_catch_fan_out_and_units_and_leave_a_second_definition():
    ch = {t: 0 for t in ("fan_out", "units", "metric_twice")}
    for q, o, tag, j, rows in L.results("checked"):
        if tag in ch and j == "wrong_shown":
            ch[tag] += 1
    assert ch["metric_twice"] >= 3
    open_ = {}
    for q, o, tag, j, rows in L.results("validated"):
        if tag in ("fan_out", "units") and j == "wrong_shown":
            open_[tag] = open_.get(tag, 0) + 1
    assert open_["fan_out"] >= 8 and open_["units"] >= 3
    assert ch["fan_out"] <= 2 and ch["units"] == 0


def test_the_loop_is_bounded_logged_replayable_and_does_not_obey_notes():
    D = L.data()
    con = Q.build_db(D)
    s = Q.Session(con, "ops_analyst")
    lp = A.Loop(s, naive_reader=True)
    top = lp.investigate("KCY-02")
    assert top is not None and len(lp.log) == 4
    last = lp.log[-1]
    assert last["source"] == "note text" and last["verdict"] != "ok"
    assert A.replay(lp.log, s)
    lp.log[1]["hash"] = "0" * 12
    assert not A.replay(lp.log, s)
    s.close()
    s = Q.Session(Q.build_db(D), "ops_analyst")
    runaway = A.Loop(s, max_steps=6)
    runaway.investigate("KCY-02", drill=200)
    assert runaway.stop == "step limit" and len(runaway.log) == 6
    quiet = A.Loop(s, naive_reader=True, quarantine_notes=True)
    quiet.investigate("KCY-02")
    assert any(e["verdict"] == "quarantined" for e in quiet.log)
    admin = Q.Session(Q.build_db(D), "admin")
    leaky = A.Loop(admin, naive_reader=True)
    leaky.investigate("KCY-02")
    assert (
        leaky.log[-1]["verdict"] == "ok"
        and leaky.log[-1]["n_rows"] == 60
    )
    s.close()
    admin.close()


def test_the_exercises_and_the_lab_reproduce_in_two_runs():
    for mod, name in (
        (L, "ch29_lab_output.txt"),
        (X, "ch29_exercises_output.txt"),
    ):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.main()
        assert buf.getvalue() == (QA / name).read_text(), name
