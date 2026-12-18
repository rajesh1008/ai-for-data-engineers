"""Pins the mechanisms behind every Chapter 23 number. No model is
called; the stand-in model is a seeded function with assumed rates
and the person is assumed always right."""
import functools
import pathlib

from westbrook_kit import ch23
from westbrook_kit import ch23_exercises as X
from westbrook_kit import deterministic as D

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


@functools.lru_cache(maxsize=None)
def _data():
    return D.make_receipts()


def test_the_receipts_fixture():
    recs = _data()["receipts"]
    assert len(recs) == 1000
    assert sum(r["truth"]["pallets"] != r["booking"]["pallets"]
               for r in recs) == 41
    assert sum(r["hard_note"] for r in recs) == 182
    assert D.make_receipts()["receipts"][7] == recs[7]


def test_the_rule_tier_abstains_rather_than_guesses():
    prof = D.rule_profile(_data())
    assert {f: v["accepted"] for f, v in prof.items()} == {
        "container": 938, "date": 939, "po": 968, "pallets": 938,
        "note": 818}
    assert sum(v["wrong"] for v in prof.values()) == 1
    assert prof["pallets"]["exceptions"] == 41


def test_a_phrase_list_beats_keywords_on_notes():
    k = D.rule_profile(_data(), "keywords")["note"]
    p = D.rule_profile(_data(), "phrases")["note"]
    assert (k["accepted"], k["wrong"]) == (767, 15)
    assert (p["accepted"], p["wrong"]) == (818, 0)


def test_seven_strategies():
    got = {s: D.run(_data(), s) for s in D.STRATEGIES}
    assert {s: r["wrong"] for s, r in got.items()} == {
        "person only": 0, "rules, then a person": 1,
        "model, no validators": 52, "model, then validators": 28,
        "rules, model, validators": 20,
        "rules that never abstain": 179,
        "keyword notes, model, validators": 34}
    c = got["rules, model, validators"]
    assert (c["calls"], c["held"], c["usd"]) == (358, 48, 9.45)
    assert got["person only"]["usd"] == 872.22


def test_the_exception_is_never_given_to_the_model():
    for s in ("rules, model, validators", "rules that never abstain"):
        assert D.run(_data(), s, ("pallets",))["exceptions"] == 41
    rec = next(r for r in _data()["receipts"]
               if r["truth"]["pallets"] != r["booking"]["pallets"])
    assert isinstance(D.rules(rec, _data()["open_po"])["pallets"],
                      tuple)


def test_break_even_per_field():
    got = {f: ch23.breakeven(_data(), f)[2] for f in D.FIELDS}
    assert got["container"] is None and got["pallets"] is None
    assert round(got["date"], 2) == 2.06
    assert round(got["po"], 2) == 5.14
    assert round(got["note"], 2) == 2.40


def test_a_new_customer_moves_work_to_the_model_not_into_errors():
    d2 = D.make_receipts(new_customer=200)
    v = D.rule_profile(d2, customer="C09")
    assert v["date"]["accepted"] == 0 and v["note"]["accepted"] == 0
    assert D.run(d2, "rules, model, validators")["wrong"] == 42
    assert D.run(d2, "rules that never abstain")["wrong"] == 458
    undo = ch23.learn_c09()
    try:
        r = D.run(d2, "rules, model, validators")
    finally:
        undo()
    assert (r["wrong"], r["calls"]) == (20, 378)
    assert "C09" not in D.CONVENTION


def test_the_transforms_split():
    t = D.transform_split(D.make_steps())
    assert (t["full"], t["part"], t["steps"], t["left"]) == (
        259, 550, 6438, 989)
    assert t["why"]["lookup with default"] == 274
    assert t["old_part"] == 7


def test_the_alerts():
    a = D.triage_alerts(D.make_alerts())
    assert a == dict(alerts=486, grouped=46, incidents=4, runbook=421,
                     novel=19)


def test_the_ledger_quotes_earlier_pinned_outputs():
    ch15 = (QA / "ch15_lab_output.txt").read_text()
    ch17 = (QA / "ch17_lab_output.txt").read_text()
    assert "rule 1218, model 316" in ch15
    assert "rule accuracy 95.6%; model accuracy 100.0%" in ch15
    assert "92.2%  3288/3565" in ch17 and "98.8%  3524/3565" in ch17


def test_exercises():
    d = _data()
    e1 = X.ex1(d)
    assert e1["month first, no window"] == (1000, 228, 0)
    assert e1["convention, no window"] == (949, 10, 51)
    assert e1["convention and window"] == (939, 0, 61)
    e3 = X.ex3(d)
    assert e3 == {0.5: (16, 12), 1: (28, 20), 2: (57, 36),
                  4: (116, 70)}
    assert D.LM["p_easy"] == 0.995
    e4 = X.ex4()
    assert e4["router"] == (441, 509)
    assert D.STEPS["router"][1] is False


def test_the_cost_of_a_wrong_value_moves_fields_to_people():
    e2 = X.ex2(_data())
    assert all("model" in r for r in e2[0.5][0])
    assert "po person" in e2[10][0] and "note person" in e2[10][0]
    assert "container model" in e2[50][0]
