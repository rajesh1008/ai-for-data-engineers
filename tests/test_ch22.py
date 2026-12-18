"""Pins the mechanisms behind every Chapter 22 number. No model is
called; every translation is SQL written for the book, the legacy jobs
stand in for the legacy tool's engine and SQLite stands in for the
lakehouse."""
import functools

from westbrook_kit import ch22
from westbrook_kit import ch22_exercises as X
from westbrook_kit import migrate as M


@functools.lru_cache(maxsize=None)
def _data():
    return ch22.data()


@functools.lru_cache(maxsize=None)
def _ladder():
    d, p, db, dbp = _data()
    return {j: M.ladder(j, d, p, db, dbp) for j in M.JOBS}


def test_the_estate_triage_and_the_forty_one():
    jobs = M.make_estate()
    tri, old = ch22.estate_summary(jobs)
    assert len(jobs) == 2100 and len(old) == 41
    assert dict(tri) == {"retire": 382, "rules": 669, "translate": 809,
                         "rewrite": 240}
    live = [j for j in old if j["readers"]]
    assert len(live) == 12
    assert {M.triage(j) for j in live} == {"translate"}


def test_the_month_fixture():
    d, p, _, _ = _data()
    assert len(d["nights"]) == 31 and len(d["moves"]) == 18600
    assert len(d["credits"]) == 6
    assert {c["night"] for c in d["credits"]} == {"2027-03-31"}
    assert len(p["moves"]) == 9 and len(p["nights"]) == 4


def test_what_each_capture_holds():
    d, p, _, _ = _data()
    got = {k: M.conditions_in(d, v) for k, v in M.CAPTURES.items()}
    assert len(got["last night"]) == 4
    assert "empty-string PO" not in got["last night"]
    assert set(M.CONDITIONS) - got["seven nights"] == {"null scan time"}
    assert len(got["the month"]) == len(M.conditions_in(
        p, p["nights"])) == 8


def test_legacy_semantics_are_written_down():
    assert M.cents(123425) == 12342 and M.cents(123435) == 12344
    assert M.missing("") and M.missing(None) and not M.missing("PO1")
    rows = [dict(night="n", depot="GRY  ", pallets=5)]
    assert M.L03(rows, [], "n") == {("n", "Indiana"): (5,)}


def test_controls_match_on_every_check():
    res = _ladder()
    for j, (_, _, planted) in M.JOBS.items():
        if not planted:
            assert all(res[j].values()), j


def test_how_many_defects_each_check_finds():
    res = _ladder()
    found = [sum(1 for j in M.JOBS if M.JOBS[j][2] and j != "J09"
                 and not res[j][c]) for c in M.CHECKS]
    assert found == [0, 2, 3, 5, 7, 7]
    assert not res["J09"]["counts and sums, last night"]


def test_counts_and_sums_miss_the_padded_codes():
    d, _, db, _ = _data()
    old, new = M.run_capture("J03", d, "the month", db)
    assert M.aggregates(old, new)
    dd = M.diff(old, new)
    assert len(dd["only_old"]) == len(dd["only_new"]) == 31


def test_the_lookback_needs_a_monday_in_the_replay():
    res = _ladder()
    assert res["J07"]["rows, last night"]
    assert not res["J07"]["rows, seven nights"]


def test_probes_find_what_seven_nights_did_not_hold():
    res = _ladder()
    for j in ("J02", "J08"):
        assert res[j]["rows, seven nights"]
        assert not res[j]["rows, seven nights and probes"]


def test_a_tolerance_of_one_cent_hides_the_rounding_mode():
    d, _, db, _ = _data()
    old, new = M.run_capture("J06", d, "the month", db)
    assert len(M.diff(old, new)["changed"]) == 134
    assert M.diff(old, new, tol=1)["changed"] == []


def test_sign_off_records():
    d, p, db, dbp = _data()
    probs = [r.problems() for r in X.records(d, p, db, dbp)]
    assert probs[0] == []
    assert probs[1] == ["not covered: month end with credits"]
    assert probs[2] == ["not covered: empty-string PO"]
    assert probs[3] == ["waiver without a name: null scan time"]
    assert probs[4] == ["35 differences unexplained"]


def test_magnitudes():
    d, _, db, _ = _data()
    g = ch22.magnitudes(d, db)
    assert g["J03"] == 56412 and g["J07"] == 2204
    assert g["J06"] == (134, 134)
    assert g["J08"] == [("C02", 1187900)]
    assert g["J09"] == (16154, 15793, 18353)


def test_j09_translated_bug_for_bug_matches_everywhere():
    d, p, db, dbp = _data()
    for name in M.CAPTURES:
        old, new = M.run_capture("J09", d, name, db, M.J09_BUG_FOR_BUG)
        assert not M.differs(M.diff(old, new)), name
    old, new = M.replay("J09", p, p["nights"], None, dbp,
                        M.J09_BUG_FOR_BUG)
    assert not M.differs(M.diff(old, new))
