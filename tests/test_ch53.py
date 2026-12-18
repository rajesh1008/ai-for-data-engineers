"""Pins the mechanisms behind every Chapter 53 number. Nothing is
called and no platform is run; every delivery, verdict, inventory
line and date about Westbrook is synthetic and assumed
(configs/ch53.yaml). Platform rules are as their pages read on
2026-12-11."""

import contextlib
import io
import pathlib

from westbrook_kit import adopt52 as A
from westbrook_kit import ch53, ch53_exercises as E
from westbrook_kit import gates37 as P
from westbrook_kit import semantic23 as S
from westbrook_kit import slice53 as X

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_fixtures_are_reused_not_copied():
    assert X.A is A and X.S is S and X.P is P
    es = A.register52()
    assert len(es) == 66 and es[-1]["chain"] == "e70bb11f4785"
    assert X.next_retest() == "2029-04-22"


def test_deliveries_are_deterministic():
    rows = X.deliveries()
    assert len(rows) == X.N == 4800
    assert rows == X.deliveries()
    assert all(r.promised.month == 3 for r in rows)
    assert any(r.promised.second for r in rows)


def test_reference_answer_is_sql_run_on_the_box():
    res = X.reference()
    assert X.total(res) == (4315, 4800)
    assert res["MKE-01"] == (827, 987) and res["IND-02"] == (935, 977)


def test_every_seconds_rendering_matches_the_reference():
    ref = X.reference()
    for p in X.PLATFORMS:
        assert X.evaluate(p, X.render(p)) == ref
    assert set(X.disagreements().values()) == {0}


def test_counting_minutes_gives_three_answers():
    first = X.first_draft()
    got = {
        p: X.total(X.evaluate(p, X.render(p, first)))[0]
        for p in X.PLATFORMS
    }
    assert got == dict(
        snowflake=4324, databricks=4334, bigquery=4334, postgres=4315
    )
    assert X.disagreements(first) == dict(
        snowflake=9, databricks=19, bigquery=19, postgres=0
    )


def test_parser_reads_argument_order_from_the_text():
    for p in X.PLATFORMS:
        later, earlier, unit, limit = X.parse(p, X.render(p))
        assert (later, earlier) == ("delivered_at", "promised_at")
        assert unit == "second" and limit == 1800
    assert "TIMESTAMP_DIFF(delivered_at, promised_at" in "\n".join(
        X.render("bigquery")
    )


def test_renderings_share_no_line_and_stay_narrow():
    assert X.shared_lines() == 0
    for p in X.PLATFORMS:
        assert max(len(x) for x in X.render(p)) <= 72


def test_homes_per_platform():
    assert {p: len(h) for p, h in X.HOMES.items()} == dict(
        snowflake=2, databricks=3, bigquery=3, postgres=2
    )


def test_ai_function_same_verdicts_different_contracts():
    ns = X.notes()
    first = {p: X.ai_outcomes(p, False, ns) for p in X.PLATFORMS[:3]}
    assert {o["yes"] for o in first.values()} == {13183}
    assert {o["dropped"] for o in first.values()} == {698}
    conf = X.ai_outcomes("bigquery", True, ns)
    assert conf["routed"] == 698 and not conf["failed"]
    pg = X.ai_outcomes("postgres", True, ns)
    assert (pg["yes"], pg["routed"], pg["calls"]) == (12518, 18, 7572)
    assert X.truth_damage(ns) == 13346
    assert X.golden_check(ns) == (564, 11, 600)


def test_error_stop_fails_closed():
    ns = X.notes()
    old = X.ERROR_STOP
    try:
        X.ERROR_STOP = 0.01
        o = X.ai_outcomes("snowflake", True, ns)
        assert o["failed"] and o["yes"] == 0 and o["routed"] == 0
    finally:
        X.ERROR_STOP = old


def test_schema_changes_loud_and_silent():
    rows = X.change_table()
    assert rows[1][1] is None and rows[1][2].startswith("error")
    assert rows[2][1] == (1962, 4800) and rows[2][3]["not_null"] == 2623
    assert rows[3][1] == (4315, 4800) and rows[3][3]["accepted"] == 510
    assert X.stl(X.new_code()) == (410, 442)


def test_leaks_counted_from_the_inventory():
    assert {p: len(X.leaks(p)) for p in X.PLATFORMS} == dict(
        snowflake=2, databricks=3, bigquery=4, postgres=0
    )


def test_register_lines_67_to_69():
    es = X.register53()
    assert len(es) == 69 and P.verify_chain(es) is None
    assert es[65]["chain"] == "e70bb11f4785"
    assert [e["recorded"] for e in es[66:]] == [
        "2029-04-10",
        "2029-04-17",
        "2029-04-19",
    ]
    assert es[-1]["chain"] == "61adc7343c86"


def test_exercises():
    qs = E.harrow_questions()
    assert len(qs) == 120 and sum(q[2] for q in qs) == 46
    assert sum(E.harrow_answer(*q, False) for q in qs) == 85
    assert sum(E.harrow_answer(*q, True) for q in qs) == 109
    b, a = E.weighted(1), E.weighted(2)
    assert max(b, key=b.get) == "Q" and max(a, key=a.get) == "S"
    assert sum(1 for r in E.lowther() if r[1]) == 446


def test_pinned_outputs_unchanged():
    assert run(ch53) == (QA / "ch53_lab_output.txt").read_text()
    assert run(E) == (QA / "ch53_exercises_output.txt").read_text()
