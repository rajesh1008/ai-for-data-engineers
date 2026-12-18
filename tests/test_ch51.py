"""Pins the mechanisms behind every Chapter 51 number. Nothing is
called; every firm, person, posting text and figure about Westbrook is
synthetic and assumed (configs/ch51.yaml). The four saved postings
and the market page were read on 2026-12-11."""

import contextlib
import io
import pathlib
import subprocess
import sys

from westbrook_kit import ch51, ch51_exercises as E
from westbrook_kit import gates37 as P
from westbrook_kit import sector49 as Z
from westbrook_kit import team51 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_fixtures_are_reused_not_copied():
    assert T.Z is Z and T.P is P
    es = Z.register49()
    assert len(es) == 59 and es[-1]["chain"] == "61a440092d70"
    assert Z.next_retest() == "2029-04-22"


def test_ledger_has_eighteen_duties_and_prices_the_queue():
    assert len(T.DUTIES) == 18 and len(T.DUTY) == 18
    assert T.duty_minutes(T.DUTY["D10"]) == T.queue("triage")["minutes"]
    assert T.total_minutes() == 3808
    assert sum(d.indep for d in T.DUTIES) == 9
    assert all(d.skill in T.SKILLS for d in T.DUTIES)


def test_proposals_are_deterministic_hashes():
    a, b = T.proposals(), T.proposals()
    assert a == b and len(a) == 240
    assert sum(not r["ok"] for r in a) == 14
    assert all(0.4 <= r["conf"] <= 1.0 for r in a)
    assert T.proposals(10) == a[:10]


def test_three_queue_policies_trade_minutes_for_errors():
    a, r, t = (
        T.queue(p) for p in ("accept_all", "review_all", "triage")
    )
    assert (a["minutes"], a["reaches_production"]) == (0, 14)
    assert (r["minutes"], r["reaches_production"]) == (612, 2)
    assert (t["minutes"], t["reaches_production"]) == (428, 4)
    assert r["reviewed"] == 240 and t["reviewed"] == 167
    assert r["caught"] == 12 and t["caught"] == 10


def test_the_sample_is_the_chapter_49_sample_and_fits_the_pool():
    assert (
        T.queue("triage")["sampled"] == Z.sample_needed(T.FAULT) == 59
    )
    small = T.queue("triage", 100)
    pool = small["auto"]
    assert small["sampled"] == min(pool, 59)


def test_allotment_breaks_even_later_under_triage():
    assert T.break_even(1500, "review_all") == 585
    assert T.break_even(1500, "triage") == 1153
    assert T.queue("review_all", 585)["minutes"] <= 1500
    assert T.queue("review_all", 586)["minutes"] > 1500


def test_the_shape_as_is_has_the_failures_the_chapter_names():
    assert T.overloaded("asis") == ["Kasia", "Ray"]
    assert round(T.percent("asis", "Ray")) == 114
    assert round(T.percent("asis", "Kasia")) == 120
    assert T.after_luc("asis") == ["D5", "D6"]
    assert T.unowned("asis") == ["D10"]
    assert T.self_accepted("asis") == ["D2", "D3", "D4", "D8", "D13"]
    assert len(T.single_points("asis")) == 12


def test_three_shapes_against_the_same_duties():
    rows = {k: T.shape_row(k) for k in T.SHAPES}
    assert rows["central"]["unskilled"] == 5
    assert rows["central"]["handoffs"] == 10
    assert rows["embedded"]["minutes"] == 5756
    assert rows["embedded"]["self_accepted"] == 7
    assert rows["hub"]["handoffs"] == 15
    for k in ("central", "hub"):
        assert rows[k]["minutes"] == 3808
        assert rows[k]["overloaded"] == rows[k]["single"] == 0


def test_the_hub_has_a_deputy_and_an_independent_acceptor_everywhere():
    for d, (doer, dep, acc, c) in T.HUB.items():
        assert doer and dep and acc and c == 1
        assert dep != doer
        assert "Luc" not in (doer, dep, acc)
        if T.DUTY[d].indep:
            assert acc != doer
    assert T.overloaded("hub") == []
    assert T.unskilled("hub") == []
    assert set(T.HUB) == set(T.DUTY) == set(T.ASIS)
    who, n, pc, lost = T.worst_departure("hub")
    assert (who, n, round(pc), lost) == ("Erik", "Ray", 103, 0)
    who, n, pc, lost = T.worst_departure("asis")
    assert (who, n, round(pc), lost) == ("Kasia", "Ray", 170, 3)
    ld, lost = T.departure("hub", "Noor")
    assert (
        lost == [] and ld["Noor"] == 0 and ld["Ray"] == 240 + 120 + 90
    )


def test_skill_holders_and_sole_holders():
    assert T.sole_holders() == dict(
        eval="Jonas", gov="Carmen", sec="Carmen"
    )
    assert len(T.skill_holders(2)["sec"]) == 3
    assert "Luc" not in sum(T.skill_holders(2).values(), [])
    cards = {t: (w, m, n) for t, w, m, n in T.role_cards()}
    assert cards["domain steward"][1] == ["D3", "D9", "D10"]
    assert cards["domain steward"][2] == 1148


def test_postings_phrases_are_in_the_saved_texts():
    for label, f, ph in T.POSTINGS:
        for phrase, d in ph:
            assert T.phrase_in_text(f, phrase), (label, phrase)
    assert T.duties_named() == ["D4", "D8", "D9"]
    assert T.duties_left_out() == [
        "D1",
        "D2",
        "D3",
        "D5",
        "D6",
        "D7",
        "D10",
    ]
    assert not T.phrase_in_text("post_cloaked_ae.txt", "held-out")
    assert T.tag("Report on shipments in Excel.") == []
    assert T.tag("Run evals; own the glossary") == ["D4", "D9"]
    assert T.tag("GOLDEN SET and an Exit Plan") == ["D3", "D6"]


def test_market_arithmetic_agrees_except_where_the_source_rounds():
    c = T.market_checks()
    assert c["ratio"] == 4.64 and c["ratio_ok"]
    assert c["meta_pct"] == 26.3
    assert c["fde"] == 7.98 and not c["fde_ok"]
    assert c["de_change"] == -5.0 and c["de_ok"]
    assert c["fde_share_of_de"] == 19


def test_survey_interval_and_the_derived_share():
    k, lo, hi = T.survey(0.73, 201)
    assert k == 147 and round(lo, 3) == 0.666 and round(hi, 3) == 0.788
    widths = [
        (lambda t: t[2] - t[1])(T.survey(0.73, n))
        for n in (40, 100, 201, 1000)
    ]
    assert widths == sorted(widths, reverse=True)
    assert round(T.hiring_share(), 4) == 0.0891


def test_register_adds_four_lines_and_keeps_the_exit_date():
    es = T.register51()
    assert len(es) == 63 and P.verify_chain(es) is None
    assert es[58]["chain"] == "61a440092d70"
    assert es[-1]["chain"] == "6f43bdf6987e"
    bad = [dict(e) for e in es]
    bad[60]["digest"] = "x"
    assert P.verify_chain(bad) == 60
    assert T.next_retest() == "2029-04-22"


def test_exercises_rebalance_and_read():
    new, moves = E.rebalance(E.HART_DUTIES)
    assert moves == [("held-out refresh", "Beth", "Cal")]
    assert all(
        E.loads(new)[p] <= a for p, (a, _s) in E.HART_PEOPLE.items()
    )
    assert all(w != a for _n, _m, _s, w, a in new)
    tags = [T.tag(t) for _n, t in E.PINE]
    assert tags == [["D8", "D9", "D10"], ["D4", "D5", "D6"], []]
    q = T.queue("triage", 1200)
    assert q["minutes"] == 1541 and q["reaches_production"] == 33


def test_pinned_outputs_match_and_hold_across_hash_seeds():
    assert run(ch51) == (QA / "ch51_lab_output.txt").read_text()
    assert run(E) == (QA / "ch51_exercises_output.txt").read_text()
    for f in ("ch51_lab_output.txt", "ch51_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72
    for seed in ("1", "7", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch51"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": ""},
        )
        assert r.stdout == (QA / "ch51_lab_output.txt").read_text()
