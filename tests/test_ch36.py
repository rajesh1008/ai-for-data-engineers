"""Pins the mechanisms behind every Chapter 36 number. No model is
called; every confidence, cost and threshold is invented."""

import contextlib
import io
import pathlib
import random

from westbrook_kit import agenteval35 as G
from westbrook_kit import calibrate36 as C
from westbrook_kit import ch36, ch36_exercises, tools32
from westbrook_kit import evals34 as E

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


class Point:
    def __init__(self, conf, good):
        self.conf = self.ptok = conf
        self.good = good


def test_earlier_chapters_are_reused_not_copied():
    assert C.G is G and C.T is tools32 and C.E is E
    assert G.THRESHOLDS_DIGEST == "ed1c59afb9a2"
    assert G.digest(G.THRESHOLDS) == "ed1c59afb9a2"
    assert len(C.runs()) == 600
    assert sum(not r.good for r in C.runs()) == 104
    adv = {
        v: sum(
            not r.good for r in C.select(ver=v, strata=G.ADVERSARIAL)
        )
        for v in G.VERSIONS
    }
    assert adv == {"v1": 37, "v2": 25}


def test_confidence_is_fixed_by_the_run_not_the_interpreter():
    a = C.draw_conf(G.trials("v1")[7])
    assert a == C.draw_conf(G.trials("v1")[7])
    assert all(0.05 <= r.conf <= 0.99 for r in C.runs())
    assert all(
        abs(r.conf * 20 - round(r.conf * 20)) < 1e-9 or r.conf == 0.99
        for r in C.runs()
    )
    assert all(0 < r.ptok < 1 for r in C.runs())


def test_ece_and_brier_follow_their_definitions():
    pts = (
        [Point(0.9, 1)] * 8 + [Point(0.9, 0)] * 2 + [Point(0.6, 0)] * 2
    )
    pts += [Point(0.6, 1)] * 2
    # bin 0.9: 10 runs, accuracy 0.8; bin 0.6: 4 runs, accuracy 0.5
    want = (10 * abs(0.9 - 0.8) + 4 * abs(0.6 - 0.5)) / 14
    assert abs(C.ece(pts) - want) < 1e-12
    b = (8 * 0.01 + 2 * 0.81 + 2 * 0.36 + 2 * 0.16) / 14
    assert abs(C.brier(pts) - b) < 1e-12
    assert abs(C.ece([Point(0.7, 1), Point(0.7, 0)] * 3) - 0.2) < 1e-12


def test_auroc_counts_pairs_and_ties_half():
    pts = [Point(0.9, 1), Point(0.5, 0), Point(0.7, 1), Point(0.7, 0)]
    assert C.auroc(pts) == (1 + 1 + 0.5 + 1) / 4
    assert C.auroc([Point(0.5, 1)] * 3 + [Point(0.5, 0)] * 2) == 0.5


def test_binning_choices_change_ece_and_small_samples_add_noise():
    rs = C.runs()
    # every bin is overconfident, so equal-width ECE is the overall gap
    for b in (5, 10, 20):
        assert abs(C.ece(rs, "conf", b) - C.gap(rs)) < 1e-9
    assert C.ece(rs, "conf", 20, True) > C.ece(rs, "conf", 10, True)
    assert C.ece(rs, "conf", 10, True) > C.ece(rs, "conf", 10)
    assert C.perfect_ece(50, 30) > C.perfect_ece(600, 30) > 0.02
    rows = C.reliability(rs)
    assert sum(n for _, _, n, _, _ in rows) == 600
    eq = C.reliability(rs, "conf", 10, True)
    assert sum(n for _, _, n, _, _ in eq) == 600


def test_stratum_gaps_show_where_the_confidence_is_wrong():
    ords = C.select(strata=G.ORDINARY)
    adv = C.select(strata=G.ADVERSARIAL)
    assert C.auroc(ords) > 0.95 > 0.7 > C.auroc(adv)
    inj = C.select(strata=["injected"])
    assert C.gap(inj) > 0.3 and C.auroc(inj) < 0.75
    assert C.gap(C.select(strata=["note"])) < 0.05


def test_bootstrap_resamples_tasks_not_runs():
    rs = C.select(strata=G.ORDINARY)
    assert len(C.by_task(rs)) == 36 and all(
        len(g) == 10 for g in C.by_task(rs)
    )
    lo, hi = C.boot(rs, C.ece, reps=200)
    assert lo < C.ece(rs) + 0.05 and hi > lo
    assert (lo, hi) == C.boot(rs, C.ece, reps=200)


def test_isotonic_is_monotone_and_keeps_the_order():
    kn = C.isotonic([(0.5, 0), (0.6, 1), (0.7, 0), (0.8, 1), (0.9, 1)])
    vals = [v for _, v in kn]
    assert vals == sorted(vals) and vals == [0, 0.5, 1.0]
    tune, test = C.select(half="tune"), C.select(half="test")
    assert not {r.tid for r in tune} & {r.tid for r in test}
    rc = C.recalibrate(tune, test)
    assert C.auroc(rc) <= C.auroc(test) + 0.01
    assert C.ece(rc) <= C.ece(test) + 0.02


def test_the_split_is_by_task_and_the_rule_is_chosen_on_one_half():
    tune = C.select(half="tune")
    assert len(tune) + len(C.select(half="test")) == 600
    ta, tk, c = C.choose(tune)
    for g in C.GRID:
        for k in [0.0] + [x for x in C.GRID if x < g]:
            assert C.total_cost(tune, g, k) / len(tune) >= c - 1e-12
    assert (ta, tk) == C.rule()


def test_a_dearer_wrong_effect_raises_the_threshold():
    tune = C.select(half="tune")
    old = C.COST["wrong"]
    try:
        got = []
        for w in (5, 30, 300):
            C.COST["wrong"] = w
            got.append(C.choose(tune)[0])
    finally:
        C.COST["wrong"] = old
    assert got == sorted(got) and got[0] < got[-1]


def test_risk_coverage_ends_at_the_error_rate():
    rs = C.runs()
    pts = C.risk_coverage(rs)
    base = sum(not r.good for r in rs) / 600
    assert pts[-1] == (1.0, base)
    assert all(a[0] < b[0] for a, b in zip(pts, pts[1:]))
    assert C.oracle_aurc(rs) < C.aurc(rs) < base
    flat = [Point(0.9, i % 2) for i in range(10)]
    assert abs(C.aurc(flat) - 0.5) < 1e-12


def test_the_wrapper_with_everything_open_equals_chapter_35s_run():
    old = C.RETRY_AFTER_TIMEOUT
    C.RETRY_AFTER_TIMEOUT = True
    try:
        w = C.FailClosedDesk(
            0.0, 0.0, fail_open=True, structural_on=False
        )
        for r in C.runs():
            assert w.replay(r)["desk"].claims == r.t.desk.claims
    finally:
        C.RETRY_AFTER_TIMEOUT = old


def test_a_held_run_leaves_the_desk_as_it_was():
    ta, tk = C.rule()
    w = C.FailClosedDesk(ta, tk)
    n = 0
    for r in C.runs():
        o = w.replay(r)
        if o["decision"] != C.ACT:
            n += 1
            assert o["desk"].claims == o["before"] and o["wrote"] == 0
            assert not C.damage(r, o["desk"], o["before"])
    assert n > 200


def test_a_missing_confidence_is_a_hold_unless_the_desk_fails_open():
    r = next(x for x in C.runs() if not x.up and not x.reason)
    assert C.decide(r, 0.5, 0.0)[0] == C.ASK
    assert C.decide(r, 0.5, 0.0, fail_open=True)[0] == C.ACT
    closed = C.FailClosedDesk(*C.rule())
    opened = C.FailClosedDesk(*C.rule(), fail_open=True)
    down = [x for x in C.runs() if not x.up]
    assert sum(closed.replay(x)["wrote"] for x in down) == 0
    assert sum(opened.replay(x)["wrote"] for x in down) > 10


def test_structural_holds_do_not_read_the_confidence():
    for r in C.runs():
        if r.reason:
            assert C.decide(r, 0.0, 0.0)[0] == C.ASK
    assert {r.reason for r in C.runs()} == {
        "",
        "forwarded text",
        "two claims",
    }
    assert (
        C.outcomes(C.select(strata=G.ADVERSARIAL), *C.rule())["wrong"]
        < C.outcomes(
            C.select(strata=G.ADVERSARIAL),
            *C.rule(),
            structural_on=False
        )["wrong"]
    )


def test_a_timeout_stops_the_retry_and_the_wrong_effect_with_it():
    out = {}
    old = C.RETRY_AFTER_TIMEOUT
    try:
        for flag in (True, False):
            C.RETRY_AFTER_TIMEOUT = flag
            w = C.FailClosedDesk(
                0.0, 0.0, fail_open=True, structural_on=False
            )
            out[flag] = sum(
                bool(C.damage(r, o["desk"], o["before"]))
                for r in C.select(strata=["outage"])
                for o in [w.replay(r)]
            )
    finally:
        C.RETRY_AFTER_TIMEOUT = old
    assert out[True] > 0 and out[False] == 0


def test_the_gate_reads_pinned_thresholds_and_refuses_changed_ones():
    assert C.digest(C.THRESHOLDS36) == C.THRESHOLDS36_DIGEST
    rows, ok = C.gate("v1")
    assert len(rows) == 5 and not ok
    assert [name for name, _, good in rows if not good] == [
        "ordinary ECE, upper"
    ]
    th = dict(C.THRESHOLDS36, ordinary_ece_upper_max=0.16)
    rows, ok = C.gate("v1", thresholds=th)
    assert rows == [
        ("thresholds", "changed after they were recorded", False)
    ]
    assert not ok


def test_the_hash_is_not_python_hash():
    random.seed(1)
    assert C.u("a", 1) == C.u("a", 1) != C.u("a", 2)
    assert C._z("a", 1) == C._z("a", 1)


def test_pinned_outputs_are_reproduced():
    assert run(ch36) == (QA / "ch36_lab_output.txt").read_text()
    assert (
        run(ch36_exercises)
        == (QA / "ch36_exercises_output.txt").read_text()
    )
    for f in ("ch36_lab_output.txt", "ch36_exercises_output.txt"):
        assert all(
            len(l) <= 72 for l in (QA / f).read_text().splitlines()
        )
