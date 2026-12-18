"""Pins the semantic-filter lab added to Chapter 23 in revision B05. No
model is called; every note, rate and price is invented."""

import io
import os
import pathlib
import subprocess
import sys
from contextlib import redirect_stdout
from functools import lru_cache

from westbrook_kit import semantic23 as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
PIN = QA / "ch23_semantic_output.txt"


@lru_cache(maxsize=None)
def notes():
    return S.make_notes()


@lru_cache(maxsize=None)
def pass_a():
    return S.run_filter(notes(), "A")


def test_output_matches_the_pinned_file():
    buf = io.StringIO()
    with redirect_stdout(buf):
        S.main()
    assert buf.getvalue() == PIN.read_text()


def test_output_is_independent_of_the_hash_seed():
    root = pathlib.Path(__file__).resolve().parents[1]
    outs = set()
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.semantic23"],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
        )
        outs.add(r.stdout)
    assert len(outs) == 1


def test_a_damage_word_with_a_denial_makes_the_rules_abstain():
    def r(t):
        return S.rule_tier(dict(text=t))

    assert r("x: wet floor at the dock, pallets fine") is None
    assert r("x: no damage noted, 4 pallets checked in") is False
    assert r("x: pallet crushed at the dock") is True
    assert r("x: forklift went through 3 cartons") is None


def test_every_wrong_rule_is_one_keyword_collision():
    bad = [
        n
        for n in notes()
        if S.rule_tier(n) is not None and S.rule_tier(n) != n["truth"]
    ]
    assert bad and all("reefer" in n["text"] for n in bad)


def test_null_rows_are_in_neither_the_filter_nor_its_complement():
    V, _, _ = pass_a()
    t = sum(v is True for v in V.values())
    f = sum(v is False for v in V.values())
    nl = sum(v is None for v in V.values())
    assert t + f + nl == S.N and nl > 0


def test_a_stuck_note_is_null_on_every_attempt():
    stuck = [n for n in notes() if S.u("stuck", n["i"]) < S.P_STUCK]
    assert stuck
    for n in stuck[:5]:
        assert all(S.model_filter(n, "A", a) is None for a in range(6))


def test_retries_trade_money_for_fewer_nulls_and_change_the_answer():
    rows = []
    for r in (0, 1, 2):
        V, calls, usd = S.run_filter(notes(), "A", r)
        rows.append(
            (
                sum(v is None for v in V.values()),
                calls,
                usd,
                sum(v is True for v in V.values()),
            )
        )
    assert rows[0][0] > rows[1][0] > rows[2][0]
    assert rows[0][1] < rows[1][1] < rows[2][1]
    assert rows[0][3] < rows[1][3] < rows[2][3]


def test_the_same_query_run_twice_gives_different_rows():
    V, _, _ = pass_a()
    again, _, _ = S.run_filter(notes(), "A")
    other, _, _ = S.run_filter(notes(), "B")
    assert V == again
    assert sum(V[i] != other[i] for i in V) > 1000


def test_the_cascade_leaves_no_row_unseen():
    settled, queue, calls, usd = S.cascade(notes())
    assert len(settled) + len(queue) == S.N
    assert calls < S.N and usd < pass_a()[2]


def test_the_cascade_is_wrong_less_often_than_the_model_alone():
    settled, queue, _, _ = S.cascade(notes())
    V, _, _ = pass_a()
    assert S.wrong(notes(), settled) < S.wrong(notes(), V)


def test_a_golden_set_estimate_comes_with_an_interval():
    lo, hi = S.wilson(190, 200)
    assert lo < 0.95 < hi and hi - lo > 0.05
    assert S.wilson(19, 20)[0] < lo


def test_a_join_multiplies_the_calls():
    assert S.N * S.CATEGORIES == 480000
