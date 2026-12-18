"""Pins the mechanisms behind every Chapter 50 number. Nothing is
called; every firm, record and figure is synthetic and assumed
(configs/ch50.yaml)."""

import contextlib
import io
import pathlib
import subprocess
import sys

from westbrook_kit import ch50, ch50_exercises as E
from westbrook_kit import ch48_exercises as X48
from westbrook_kit import gates37 as P
from westbrook_kit import never46 as N
from westbrook_kit import sector49 as Z
from westbrook_kit import smallteam50 as T
from westbrook_kit import sprint48 as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESEARCH = ROOT.parent / "research" / "sources-ch50"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_fixtures_are_reused_not_copied():
    assert T.S is S and T.N is N and T.Z is Z and T.P is P
    assert T.X48 is X48
    es = Z.register49()
    assert len(es) == 59 and es[-1]["chain"] == "61a440092d70"
    assert Z.next_retest() == "2029-04-22"


def test_twelve_actions_three_lines_each_with_a_reason():
    assert len(T.ACTIONS) == 12
    eff, never, below = T.classes()
    assert eff == dict(reversible=3, compensable=1, irreversible=8)
    assert never == [
        "cancel_booking",
        "share_driver_location",
        "change_consignee_address",
    ]
    assert len(below) == 9 and T.lines_agree()
    assert set(T.LINES) == set(T.REASONS) == set(T.ALIASES)
    for a in T.ACTIONS:
        undone, checked, nobody = N.three_tests(a)
        if a.name in never:
            assert not a.check
        else:
            assert checked or (undone and nobody)


def test_the_first_six_actions_of_chapter_46_keep_their_facts():
    from westbrook_kit import ch46_exercises as X46

    mine = {a.name: a for a in T.ACTIONS}
    for a in X46.SALT:
        assert mine[a.name] == a or a.name == "cancel_booking"
    old = next(a for a in X46.SALT if a.name == "cancel_booking")
    assert N.on_the_list(old) and N.on_the_list(mine["cancel_booking"])


def test_a_copied_westbrook_list_names_none_of_saltmarshs_lines():
    assert len(T.westbrook_names()) == 7
    assert T.copied_list_catches() == []
    assert not set(T.westbrook_names()) & {a.name for a in T.ACTIONS}


def test_pilot_items_before_and_after_repairs():
    before = {s: ok for s, _, ok in T.ready_rows()}
    after = {s: ok for s, _, ok in T.ready_rows(True)}
    assert before == dict(
        A=True, B=False, C=False, D=False, E=False, F=False
    )
    assert after == dict(
        A=True, B=True, C=True, D=True, E=True, F=False
    )
    assert (T.fee_weight(), T.fee_weight(True)) == (25, 75)


def test_ready_check_four_uses_saltmarshs_owned_lines():
    it = X48.SALT_ITEMS[1]  # B touches ("N-send",)
    assert not T.ready_checks(it)[3]
    ok = T.dataclasses.replace(it, touches=("H1",))
    assert T.ready_checks(ok)[3]
    west = T.dataclasses.replace(it, touches=("N1",))
    assert not T.ready_checks(west)[3]


def test_clean_run_sizes_for_each_target():
    assert {t: T.clean_n(t) for t in (0.8, 0.85, 0.9, 0.95)} == {
        0.8: 14,
        0.85: 19,
        0.9: 29,
        0.95: 59,
    }
    assert T.verdict(30)[1] and not T.verdict(29)[1]
    assert round(T.verdict(30)[0], 3) == 0.905


def test_wilson_is_never_below_the_exact_bound_and_both_rise_with_n():
    for n in (10, 20, 30, 60, 100):
        for k in (n, n - 1, n - 2):
            assert T.wilson_lower(k, n) >= T.cp_lower(k, n)
    assert T.cp_lower(20, 20) < T.cp_lower(30, 30) < T.cp_lower(60, 60)
    assert E.first_n(0.85, 0) == 19
    assert (E.first_n(0.85, 1), E.first_n(0.85, 2)) == (30, 40)


def test_the_cut_is_thirty_distinct_questions_and_hash_free():
    c = T.cut()
    assert len(c) == len(set(c)) == 30
    code = "from westbrook_kit import smallteam50 as T;print(T.cut())"
    outs = {
        subprocess.run(
            [sys.executable, "-c", code],
            capture_output=True,
            text=True,
            cwd=ROOT,
            env={"PYTHONHASHSEED": s, "PATH": ""},
        ).stdout
        for s in ("0", "1", "12345")
    }
    assert len(outs) == 1 and str(c) in outs.pop()


def test_weekly_check_finds_an_alias_that_a_name_match_misses():
    exact = dict(T.weekly_rows(False))
    alias = dict(T.weekly_rows())
    assert exact["2028-12-04"] == [] and alias["2028-12-04"] == ["L3"]
    assert alias["2028-11-20"] == exact["2028-11-20"] == ["L1"]
    assert alias["2028-11-27"] == exact["2028-11-27"] == []
    assert (
        E.T.weekly_check(E.BW_TOOLS, False, E.BW_LINES, E.BW_ALIASES)
        == []
    )
    assert (
        len(
            E.T.weekly_check(E.BW_TOOLS, True, E.BW_LINES, E.BW_ALIASES)
        )
        == 3
    )


def test_exit_row_fails_as_delivered_and_passes_as_fixed():
    name, ok1, n1, ok2, n2 = T.exit_row()
    assert not ok1 and ok2
    assert "5 templates lost" in n1 and "6 days" in n1
    assert "0 templates lost" in n2 and "2 days" in n2


def test_the_calendar_fits_the_owners_budget():
    first, month, spare = T.calendar_totals()
    assert (first, month, spare) == (315, 85, 35)
    assert month <= T.BUDGET_MIN and T.drafts_minutes() == 36
    assert T.pack_share() == (4, 10)
    assert T.mode_counts() == dict(carry=3, tighten=2, shrink=1)


def test_reading_every_draft_stops_at_twenty_a_day():
    assert T.max_daily_questions() == 20
    assert T.drafts_minutes(20) == 60 and T.drafts_minutes(21) == 63
    assert T.sampled(40)[0] == Z.sample_needed(0.05) == 59
    assert Z.sample_needed(0.02) == 149


def test_register_is_six_lines_with_its_own_chain():
    es = T.register50()
    assert len(es) == 6 and P.verify_chain(es) is None
    assert es[0]["chain"] != Z.register49()[0]["chain"]
    bad = [dict(e) for e in es]
    bad[2]["digest"] = "x"
    assert P.verify_chain(bad) == 2
    assert es[-1]["chain"] == T.register50()[-1]["chain"]
    assert T.next_exit() == "2029-06-10"
    assert T.westbrook_untouched() == (59, "61a440092d70", "2029-04-22")


def test_postings_counts_follow_the_saved_texts():
    v = (RESEARCH / "job_vertiv.txt").read_text().splitlines()
    vt = "\n".join(v[35:87]).lower()
    d = (RESEARCH / "job_dsj.txt").read_text().lower()
    for t in (vt, d):
        assert "lake" in t and " ai " in f" {t} "
        for w in ("guardrail", "governance", "never-list", "approval"):
            assert w not in t
    assert "smartsheet" in d and "smartsheet" not in vt
    assert T.POSTINGS == dict(
        read=2,
        ask_for_a_lake=2,
        name_ai_tools=2,
        name_a_control=0,
        name_spreadsheets=1,
    )


def test_pinned_outputs_match_and_hold_across_hash_seeds():
    assert run(ch50) == (QA / "ch50_lab_output.txt").read_text()
    assert run(E) == (QA / "ch50_exercises_output.txt").read_text()
    for f in ("ch50_lab_output.txt", "ch50_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72
    for seed in ("1", "7", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch50"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": ""},
        )
        assert r.stdout == (QA / "ch50_lab_output.txt").read_text()
