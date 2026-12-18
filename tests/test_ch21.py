"""Pins the mechanisms behind every Chapter 21 number. No model is
called; every explanation, candidate, test and review attributed to
an assistant is a fixture written for the book."""
import pathlib

from westbrook_kit import assist as A
from westbrook_kit import ch21_exercises as X


def _rows():
    return {r["cid"]: r for r in A.ladder()}


def test_the_14_december_rule_removes_the_keys_it_was_not_asked_about():
    b = A.behaviour()
    assert b["tax damaged"] == b["order ref"] == "removed"
    assert b["purchase order"] == b["seal number"] == "removed"
    assert b["order ref split"] == b["date"] == "kept"


def test_explanations_are_checked_by_running_their_claims():
    res = {e: [ok for _, ok, _, _ in A.check_claims(c)]
           for e, (_, c) in A.EXPLANATIONS.items()}
    assert res == {"E1": [True, True, False],
                   "E2": [True, False, True, True],
                   "E3": [True] * 6}
    said, unsaid = A.coverage(A.EXPLANATIONS["E3"][1])
    assert unsaid == [] and "order ref" in said


def test_an_explanation_describes_one_version():
    e1 = A.EXPLANATIONS["E1"][1]
    e3 = A.EXPLANATIONS["E3"][1]
    assert all(ok for _, ok, _, _ in A.check_claims(e1, A.t1_anchored))
    assert sum(ok for _, ok, _, _ in
               A.check_claims(e3, A.t1_anchored)) == 4


def test_the_assistants_own_evidence_passes_eight_of_nine_defects():
    rows = _rows()
    bad = [r for r in rows.values() if r["defect"]]
    assert sum(r["runs"] for r in bad) == 8
    assert sum(r["own"] for r in bad) == 8
    assert not rows["T2D"]["runs"]


def test_controls_pass_every_check():
    for r in _rows().values():
        if r["defect"] is None:
            assert all(r[c] is not False for c in A.CHECKS), r["cid"]


def test_data_tests_pass_an_empty_table():
    rows = _rows()
    assert rows["T3A"]["data"] is True
    assert A.magnitudes()["T3A"]["rows"] == 0


def test_equivalence_on_a_one_clock_sample_misses_the_clock_defect():
    rows = _rows()
    assert rows["T2A"]["equiv"] is True
    assert rows["T2A"]["Q4"] is False
    assert sum(r["equiv"] is False for r in rows.values()) == 8


def test_review_questions_catch_every_planted_defect():
    rows = A.ladder()
    fc = A.first_catch(rows)
    assert fc == {"T1A": "Q1", "T1B": "Q1", "T2A": "Q4", "T2B": "Q4",
                  "T2D": "runs", "T3A": "Q1", "T3B": "Q2",
                  "T4A": "Q1", "T4B": "Q2"}


def test_magnitudes():
    m = A.magnitudes()
    assert (m["T1A"]["tax_removed"], m["T1A"]["keys_kept"]) == (300, 14)
    assert (m["T1B"]["tax_removed"],
            m["T1B"]["keys_kept"]) == (258, 295)
    assert (m["T2A"]["wrong"], m["T2A"]["ridgeway"]) == (210, 210)
    assert m["T2B"]["wrong"] == 87
    assert m["T3B"]["total"] == 32272600
    assert m["T3B"]["true_total"] == 10572600
    assert m["T4A"]["returned"] == 3815
    assert m["T4B"]["other_order"] == 66


def test_own_tests_kill_few_defects():
    k = {n: [x for _, x in ks] for n, ks in A.kill_matrix()}
    assert k["own T1 (300 entries)"] == [False, True]
    assert k["own T2"] == [False, False, True]
    assert not any(k["own T3"]) and not any(k["own T4"])


def test_reviews_scored_and_their_claims_run():
    p = A.score_review(A.REVIEWS["plain"][1])
    c = A.score_review(A.REVIEWS["contract"][1])
    assert not p["key_found"] and c["key_found"]
    assert (p["style"], c["real"]) == (2, 3)
    b = A.behaviour()
    assert b["date"] == "kept"           # the contract review's slip


def test_detection_grows_with_share_and_size():
    res, n = A.detection()
    assert n == 20
    assert all(res[(0.0, s)] == 0 for s in (50, 200, 1000))
    assert res[(0.01, 50)] == 5 and res[(0.01, 1000)] == 20


def test_outputs_match_pinned():
    import contextlib
    import io
    from westbrook_kit import ch21
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    for name, mod in (("lab", ch21), ("exercises", X)):
        pin = qa / f"ch21_{name}_output.txt"
        if not pin.exists():
            continue
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.main()
        assert buf.getvalue() == pin.read_text()
