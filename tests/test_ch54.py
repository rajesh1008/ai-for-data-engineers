"""Pins the mechanisms behind every Chapter 54 number. Nothing is
called, no platform is run and no export was taken; every item, hour,
rate, cap and date about Westbrook is synthetic and assumed
(configs/ch54.yaml). Export behaviours are as the pages read on
2026-12-11."""

import contextlib
import io
import pathlib

from westbrook_kit import ch54, ch54_exercises as XE
from westbrook_kit import exit54 as E
from westbrook_kit import gates37 as P
from westbrook_kit import slice53 as X

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_chapter_53_is_reused_not_copied():
    assert E.X is X and E.P is P
    es = X.register53()
    assert len(es) == 69 and es[-1]["chain"] == "61adc7343c86"
    assert E.BUILDS == X.PLATFORMS


def test_every_item_has_exactly_one_class():
    for b in E.BUILDS:
        its = E.items(b)
        assert all(c in (E.CARRIES, E.READS, E.STAYS) for _a, c in its)
        assert len(its) == len({a for a, _c in its})
    assert E.classes("postgres")[E.STAYS] == 0
    assert E.classes("snowflake") == {
        "carries": 4,
        "reads": 6,
        "stays": 3,
    }


def test_generations_follow_the_documented_skip_rule():
    assert E.generations() == [1, 8, 15, 22, 29]
    assert E.generations(31, 20, 115)[-1] == 31
    assert E.generations(3, 10, 1) == [1, 2, 3]


def test_a_stale_snapshot_fails_the_reference_test():
    t = E.table_check(False)
    assert (t["version"], t["rows"], t["missing"]) == (29, 4508, 292)
    assert not t["passed"]
    s = E.table_check(True)
    assert s["passed"] and s["rows"] == X.N and s["on_time"] == 4315


def test_the_ossie_document_is_portable_and_reproduces_the_reference():
    doc = E.ossie()
    assert (
        doc["version"] == "0.3.0.dev0" and "semantic_model" not in doc
    )
    assert E.portable_count(doc) == (6, 1)
    assert E.validate_03(doc) == []
    assert E.ossie_eval(doc) == X.reference()


def test_the_standards_rule_in_minutes_is_snowflakes_answer():
    got = E.ossie_eval(E.ossie(X.first_draft()))
    sf = X.evaluate("snowflake", X.render("snowflake", X.first_draft()))
    assert got == sf and X.total(got)[0] == 4324


def test_the_platform_export_keeps_names_and_loses_portability():
    doc, led = E.export_ossie()
    assert doc["version"] == "0.1.1" and "semantic_model" in doc
    assert len(E.validate_03(doc)) == 2
    assert E.portable_count(E.migrate(doc)) == (0, 0)
    where = dict(led)
    assert where["metric on_time_rate"] == "SNOWFLAKE extension"
    assert sum(1 for v in where.values() if v == "not included") == 3


def test_drift_lists_what_was_added_on_the_platform():
    assert len(E.drift()) == E.VQ_ADDED + 1 == 7
    assert "custom instructions" in E.drift()


def test_agent_configurations_are_sorted_into_three_classes():
    assert E.config_classes("snowflake") == {
        "carries": 1,
        "reads": 3,
        "stays": 3,
    }
    assert E.config_classes("postgres")[E.STAYS] == 0
    for b in E.BUILDS:
        assert sum(E.config_classes(b).values()) == len(E.CONFIGS[b])


def test_exit_hours_add_up_from_the_inventory():
    got = {b: E.exit_hours(b)["total"] for b in E.BUILDS}
    assert got == {
        "snowflake": 18,
        "databricks": 22,
        "bigquery": 23,
        "postgres": 5,
    }
    for b in E.BUILDS:
        assert all(v for _k, v in E.exit_test(b))


def test_copy_back_holds_the_price_and_none_lets_it_grow():
    assert E.hours_at(12, "snowflake") == 19.5
    assert E.hours_at(12, "snowflake", None) == 90.0
    assert E.crossing("bigquery", E.CAP_YEAR, None) == 10
    assert E.crossing("postgres", E.CAP_YEAR, None) is None


def test_the_choosing_rule_depends_on_the_habit():
    yes = E.choose()
    no = E.choose(None)
    assert sum(v["shortlisted"] for v in yes.values()) == 4
    assert [b for b in E.BUILDS if no[b]["shortlisted"]] == ["postgres"]


def test_register_lines_70_to_72_and_the_retest_date():
    es = E.register54()
    assert len(es) == 72 and P.verify_chain(es) is None
    assert [e["recorded"] for e in es[69:]] == [
        "2029-04-20",
        "2029-05-01",
        "2029-05-03",
    ]
    assert es[-1]["chain"] == "e214e2498e4b"
    assert E.next_retest() == "2029-10-17"


def test_exercises_compute_what_the_text_says():
    r = XE.harrow_export()
    assert (r["core_metrics"], r["extension_metrics"]) == (14, 26)
    assert r["console_only"] == 10 and r["rebuild_hours"] == 15
    assert XE.brindley(18, None) == 174.0
    assert XE.lowther_scores(XE.WEIGHTS["cost first"])["C"] == 4.05


def test_pinned_outputs_reproduce_at_72_columns():
    lab = run(ch54)
    ex = run(XE)
    assert lab == (QA / "ch54_lab_output.txt").read_text()
    assert ex == (QA / "ch54_exercises_output.txt").read_text()
    assert max(len(x) for x in (lab + ex).splitlines()) <= 72
