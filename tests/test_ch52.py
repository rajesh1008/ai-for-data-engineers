"""Pins the mechanisms behind every Chapter 52 number. Nothing is
called; every team, seat, rate, reason and date about Westbrook is
synthetic and assumed (configs/ch52.yaml)."""

import contextlib
import io
import pathlib
import subprocess
import sys

from westbrook_kit import adopt52 as A
from westbrook_kit import ch52, ch52_exercises as E
from westbrook_kit import gates37 as P
from westbrook_kit import team51 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_fixtures_are_reused_not_copied():
    assert A.T is T and A.P is P
    es = T.register51()
    assert len(es) == 63 and es[-1]["chain"] == "6f43bdf6987e"
    assert A.next_retest() == "2029-04-22"


def test_log_is_deterministic_and_covers_twelve_months():
    assert A.MONTHS[0] == "2028-04" and A.MONTHS[-1] == "2029-03"
    assert A.SEATS == 164 and len(A.log()) == 164 * 12
    assert A.log("2028-09") == A.log("2028-09")
    assert sum(r.requests for r in A.log()) == 69312
    assert all(0 <= r.days <= A.WORKING_DAYS for r in A.log())


def test_one_month_gives_four_different_numbers():
    m = A.measures(A.log("2029-03"))
    assert (m["seats"], m["active"], m["regular"], m["kept"]) == (
        164,
        143,
        107,
        84,
    )
    assert m["requests"] == 6099 and m["overrides"] == 620


def test_definitions_are_the_ones_in_the_register():
    assert A.REGULAR_DAYS == 4 and A.KEEP_AT == 0.85
    d = A.definitions()
    assert set(d) == {"active", "regular", "kept", "script"}
    assert A.register52()[63]["digest"] == P.digest(d)


def test_the_script_is_found_and_left_out():
    rows = A.log("2029-03")
    assert A.ranking("2029-03", False)[0] == "dsp"
    assert A.ranking("2029-03", True)[0] == "cs"
    assert A.scripted(A.log()) == {
        ("dsp-17", m) for m in ("2029-01", "2029-02", "2029-03")
    }
    raw, cln = (A.measures(rows, "dsp", clean=c) for c in (False, True))
    assert (raw["requests"], cln["requests"]) == (6955, 655)
    assert (raw["regular"], cln["regular"]) == (15, 14)


def test_regular_use_by_team_matches_the_figure():
    assert A.series("wh")[-1] == 0.8333 and A.series("cs")[-1] == 0.75
    assert A.series("wh")[9] == 0.0833
    assert A.series()[0] == 0.25 and A.series()[-1] == 0.6524
    assert A.series(None, "kept")[-1] == 0.5122
    best = max(A.TEAMS, key=lambda t: A.series(t)[-1])
    worst = min(A.TEAMS, key=lambda t: A.series(t)[9])
    assert best == worst == "wh"


def test_announcements_do_not_move_use_and_changes_do():
    for e in A.EVENTS:
        if e.kind == "announce":
            assert A.moved(e) is False, e.what
        elif e.kind == "change":
            assert A.moved(e) is True, e.what
        else:
            assert A.effect(e) is None
    assert A.yardstick() == 0.017


def test_judged_teams_leave_out_teams_another_change_touched():
    by = {e.what: e for e in A.EVENTS}
    assert "cs" not in A.judged_teams(by["training week (slides)"])
    assert "fin" not in A.judged_teams(by["wait cut from 11 s to 4 s"])
    assert "wh" not in A.judged_teams(by["all-hands message"])
    assert A.effect(by["dock events every 15 minutes"]) == (
        0.083,
        0.833,
        0.75,
    )


def test_pulse_is_flat_while_use_moves():
    scores = [s for _q, s, _n in A.PULSE]
    assert round(max(scores) - min(scores), 1) == 0.1
    assert round(A.share("2029-03") - A.share("2028-06"), 2) == 0.40
    assert [n for _q, _s, n in A.PULSE] == [61, 58, 49, 44]


def test_overrides_fall_where_a_change_removed_their_cause():
    assert round(A.kept_rate("2028-11", "wh"), 2) == 0.52
    assert round(A.kept_rate("2029-03", "wh"), 2) == 0.92
    assert round(A.kept_rate("2028-11", "fin"), 2) == 0.74
    assert round(A.kept_rate("2029-03", "fin"), 2) == 0.92


def test_resistance_log_is_classified_and_never_guessed():
    c = A.causes()
    assert sum(c.values()) == len(A.RESIST) == 33
    assert c["readiness"] == 9 and c[A.UNREAD] == 2
    assert A.causes(team="wh")["readiness"] == 9
    assert A.classify("the moon is blue") == A.UNREAD
    assert A.classify("slow because the data is stale") == "readiness"
    assert A.never_used("wh") == 27


def test_small_teams_get_wide_intervals():
    k, n, lo, hi = A.interval("2029-03", "am")
    assert (k, n, lo, hi) == (8, 12, 0.391, 0.862)
    assert A.interval("2029-03", "wh")[2:] == (0.681, 0.921)


def test_register_adds_three_lines_and_keeps_the_exit_test():
    es = A.register52()
    assert len(es) == 66 and P.verify_chain(es) is None
    assert es[62]["chain"] == "6f43bdf6987e"
    assert [e["recorded"] for e in es[63:]] == [
        "2029-02-06",
        "2029-02-13",
        "2029-04-03",
    ]
    assert "107 of 164 regular, 84" in es[65]["kind"]
    assert es[-1]["chain"] == "e70bb11f4785"


def test_exercises_compute_what_the_chapter_says():
    m = A.measures(E.fernhill())
    assert (m["active"], m["regular"], m["kept"]) == (34, 24, 18)
    labels = [A.classify(t) for t in E.BRACK]
    assert labels.count(A.UNREAD) == 2 and labels[1] == "readiness"
    assert {u for u, _m in A.scripted(E.hollin())} == {"yard-11"}


def test_pinned_outputs_match_and_hold_across_hash_seeds():
    assert run(ch52) == (QA / "ch52_lab_output.txt").read_text()
    assert run(E) == (QA / "ch52_exercises_output.txt").read_text()
    for f in ("ch52_lab_output.txt", "ch52_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72
    for seed in ("1", "7", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch52"],
            capture_output=True,
            text=True,
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": ""},
        )
        assert r.stdout == (QA / "ch52_lab_output.txt").read_text()
