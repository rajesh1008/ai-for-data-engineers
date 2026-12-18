"""Pins the mechanisms behind every Chapter 48 number. Nothing is
called and no real vendor is scored; the vendor's deliveries, the
quote, the clause, the exercise companies and the figures are assumed
(configs/ch48.yaml)."""

import contextlib
import datetime as dt
import io
import math
import pathlib
import subprocess
import sys

import pytest

from westbrook_kit import ch48, ch48_exercises as E
from westbrook_kit import evals34 as V
from westbrook_kit import exit47 as X
from westbrook_kit import gates37 as P
from westbrook_kit import never46 as N
from westbrook_kit import sprint48 as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


@pytest.fixture(scope="module")
def sprint():
    return S.run_sprint()


def test_earlier_fixtures_are_reused_not_copied():
    assert S.X is X and S.N is N and S.V is V and S.P is P
    es = X.register47()
    assert len(es) == 51 and es[-1]["chain"] == "2d03a7cf9e05"
    assert X.next_retest() == "2029-02-28"  # Chapter 47's date stands


def test_ready_check_finds_each_gap_and_the_repairs_close_three():
    first = {sid: ck for sid, ck, _ in S.ready_table()}
    assert sum(ok for *_, ok in S.ready_table()) == 5
    assert first["S5"][4] is False  # the held-out cut did not exist
    assert first["S7"][1] is False  # "the customer's team" is nobody
    assert first["S8"][0] is False and first["S8"][2] is False
    assert [i.sid for i in S.sprint_backlog()] == [
        f"S{n}" for n in range(1, 9)
    ]
    assert set(S.LEFT_OUT) == {"S9", "S10"}
    assert not all(S.ready_checks(S.BY_ID["S9"]))  # vendor console
    assert S.ready_checks(S.BY_ID["S10"])[3] is False  # memory


def test_backlog_totals_and_the_acceptor_rule():
    bl = S.sprint_backlog()
    assert sum(i.weight for i in bl) == 100
    assert sum(i.days for i in bl) == 38
    assert all(i.acceptor in S.WESTBROOK for i in bl)
    assert all(i.days <= S.CAPACITY for i in bl)
    vendor = S.Item(
        "Z",
        "x",
        "the vendor's lead",
        "t",
        "f",
        (),
        1,
        "Westbrook repository",
        True,
        0,
    )
    assert S.ready_checks(vendor)[1] is False
    assert S.backlog_digest() == "2ca1386f692a"


def test_the_held_out_cut_is_disjoint_and_stable():
    dev, ho = S.golden_cut()
    assert (len(dev), len(ho)) == (200, 100)
    assert not {q["qid"] for q in dev} & {q["qid"] for q in ho}
    assert {q["qid"] for q in dev + ho} == {
        q["qid"] for q in V.golden()
    }
    assert V.set_digest(ho) == "c15d7d94d315"
    assert V.set_digest(dev) == "216dcf5e3d77"


def test_lower_bound_is_a_binomial_bound():
    assert S.lower_bound(0, 50) == 0.0
    assert S.lower_bound(100, 100) == pytest.approx(
        0.05 ** (1 / 100), abs=1e-6
    )
    assert round(S.lower_bound(88, 100), 3) == 0.813
    assert round(S.lower_bound(95, 100), 3) == 0.898
    bs = [S.lower_bound(k, 100) for k in range(60, 101)]
    assert bs == sorted(bs)
    k, n, lb = 88, 100, S.lower_bound(88, 100)
    tail = sum(
        math.comb(n, j) * lb**j * (1 - lb) ** (n - j)
        for j in range(k, n + 1)
    )
    assert tail == pytest.approx(0.05, abs=1e-6)


def test_each_seeded_defect_fails_its_test_and_the_fix_passes(sprint):
    rows, _ = sprint
    by = {}
    for r in rows:
        by.setdefault(r["sid"], []).append(r["ok"])
    assert by["S1"] == [False, True] and by["S2"] == [False, True]
    assert by["S4"] == [False, True] and by["S5"] == [False, True]
    assert by["S6"] == [False, True] and by["S7"] == [False, True]
    assert by["S3"] == [True] and by["S8"] == [True]
    notes = {(r["sid"], r["att"]): r["note"] for r in rows}
    assert (
        notes[("S2", 1)] == "10 names, 3 off the manifest, 3 on a line"
    )
    assert notes[("S4", 1)] == "0 of 325 asks keep their reviewer"
    assert notes[("S6", 1)].startswith("4 of 6 round-trip")


def test_the_sprint_run_and_its_burn_up(sprint):
    rows, acc = sprint
    assert len(rows) == 14 and sum(not r["ok"] for r in rows) == 6
    assert set(acc) == {i.sid for i in S.sprint_backlog()}
    assert S.first_pass(rows) == (2, 8)
    assert S.burn(rows) == [
        (1, 2, 1),
        (2, 4, 2),
        (3, 5, 4),
        (4, 7, 6),
        (5, 8, 7),
        (6, 8, 8),
    ]
    assert max(w for w in acc.values()) == 6
    assert S.week_review(6) == S.sprint_end() == "2028-10-20"


def test_silence_would_have_paid_for_failing_work(sprint):
    rows, acc = sprint
    d = S.deemed(rows)
    assert d == dict(
        late=2, failing=2, items=["S2", "S6"], released=31200
    )
    ls = [S.deemed(rows, n)["late"] for n in range(1, 11)]
    assert ls == sorted(ls, reverse=True)  # longer window, fewer late
    assert S.deemed(rows, 7)["late"] == 0
    assert S.CLAUSE["silence_accepts"] is False


def test_money_follows_acceptance_and_the_exit_test(sprint):
    _, acc = sprint
    full = S.payments(acc, True)
    assert full == dict(paid=120000, holdback=30000, released=30000)
    assert S.payments(acc, False)["released"] == 0
    part = S.payments({"S1": 2}, True)
    assert part["paid"] == 14400 and part["released"] == 0


def test_the_exit_test_is_a_condition_with_a_new_row():
    rows = S.exit_after()
    assert len(rows) == 8 and all(ok for _, ok, _ in rows)
    assert rows[-1][0].startswith("vendor-modelled")
    ok, note = S.t_ontology(dict(export_shape="buy", exposed=[]))
    assert not ok and note.startswith("4 of 6")
    ok, _ = S.t_ontology(
        dict(export_shape="contracts", exposed=["adjust_reserve"])
    )
    assert not ok  # an exposed action fails, whatever the export


def test_vendor_modelled_definitions():
    assert len(S.NEW_DEFS) == 6
    acts = [d for d in S.NEW_DEFS if d["kind"] == "action"]
    assert [a["name"] for a in acts] == [
        "adjust_reserve",
        "raise_dispute",
    ]
    assert sum(len(a["criteria"]) for a in acts) == 7
    names = {d["name"] for d in X.definitions()}
    assert not names & {d["name"] for d in S.NEW_DEFS}


def test_the_pack_and_the_cold_start_drill():
    assert len(S.PACK) == 10 and S.pack_complete()
    assert sum(n for _, n, _ in S.PACK) == 52
    bad = list(S.PACK) + [("token map", 5, "console")]
    assert not S.pack_complete(bad)
    assert S.pack_digest() == "1d48f6a08c86"
    assert S.t_pack(dict(runbook=S.RUNBOOK_V1))[1].startswith("3 of 5")
    assert S.t_pack(dict(runbook=S.RUNBOOK_V2)) == (
        True,
        "5 of 5 drill tasks from the pack alone",
    )


def test_cost_test_uses_the_traces():
    base = S.desk_cost_per_ask()
    assert round(base, 5) == 0.01172
    assert S.t_cost(dict(token_multiple=1.15))[0] is True
    assert S.t_cost(dict(token_multiple=1.30))[0] is False


def test_register_lines_52_to_55():
    es = S.register48()
    assert len(es) == 55 and P.verify_chain(es) is None
    assert es[:51] == X.register47()
    days = [dt.date.fromisoformat(e["recorded"]) for e in es[51:]]
    assert [d.strftime("%a") for d in days] == [
        "Thu",
        "Tue",
        "Tue",
        "Wed",
    ]
    assert es[-1]["chain"] == "f05b2bb12f8a"
    assert S.next_retest() == "2029-04-22"
    rows, acc = S.run_sprint()
    assert all(ok for _, ok, _ in S.gate48(rows, acc, es))


def test_exercise_results():
    assert E.window_hits(7) == (2, 1) and E.window_hits(8) == (1, 0)
    assert E.window_hits(9) == (0, 0)
    assert S.lower_bound(66, 80) < 0.80 <= S.lower_bound(72, 80)
    assert E.first_unaided() == 22
    ok = [all(S.ready_checks(i, E.SALT, E.HOME)) for i in E.SALT_ITEMS]
    assert ok == [True, False, False, False, False, False]
    assert not S.pack_complete(E.OFFERED)


def test_pinned_outputs_reproduce():
    assert run(ch48) == (QA / "ch48_lab_output.txt").read_text()
    assert run(E) == (QA / "ch48_exercises_output.txt").read_text()
    for f in ("ch48_lab_output.txt", "ch48_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch48_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch48"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
