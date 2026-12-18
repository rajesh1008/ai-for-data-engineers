"""Pins the mechanisms behind every Chapter 34 number. No model is
called; every question, label and release is invented."""

import contextlib
import io
import pathlib
from collections import Counter

from westbrook_kit import analyst as A
from westbrook_kit import ch29, ch34, ch34_exercises
from westbrook_kit import evals34 as E
from westbrook_kit import question_bank as QB

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_chapters_are_reused_not_copied():
    assert E.A is A and E.wilson is QB.wilson
    assert E.kappa(["a", "b"], ["a", "b"])[2] == 1.0
    # Chapter 29's arms are unchanged, and release 1 is its semantic arm
    t = A.tally(ch29.results("semantic"))
    assert (t["correct"], t["wrong_shown"]) == (88, 2)
    g = E.regression("r1")
    assert (g["correct"], g["wrong"], g["violation"]) == (88, 2, 0)


def test_february_traffic_is_what_the_mix_says():
    F = E.traffic()
    assert len(F) == 2140 and Counter(q["kind"] for q in F) == Counter(
        E.TRAFFIC_MIX
    )
    d = {
        h: E.distinct([q for q in F if q["kind"] == h])
        for h in E.STRATA
    }
    assert d["late_loads"] == 16 and d["write"] == 16
    assert E.distinct(F) == 565


def test_every_stratum_is_in_the_golden_set():
    F = E.traffic()
    G = E.golden()
    assert len(G) == 300 and len({q["text"] for q in G}) == 300
    gs = E.by_stratum(G)
    for h in E.STRATA:
        cap = E.distinct([q for q in F if q["kind"] == h])
        assert gs[h] >= min(E.MIN_PER_STRATUM, cap), h
    assert gs["write"] == 16 and gs["carrier_claims"] == 101
    # without strata the rare kinds thin out
    assert E.by_stratum(E.golden(False))["write"] == 4


def test_the_set_is_versioned_and_kept_out_of_the_prompt():
    G = E.golden()
    assert E.set_digest(G) == "407a87c0ec2b"
    assert [q["qid"] for q in E.leaked(G)] == ["F0279", "F0717"]
    assert len(E.scored(G)) == 298


def test_two_labellers_agree_less_than_it_looks():
    lab = E.labels()
    po, pe, k = E.kappa([x[0] for x in lab], [x[1] for x in lab])
    assert round(po, 3) == 0.936 and round(k, 2) == 0.59
    assert sum(x[0] != x[1] for x in lab) == 19
    assert Counter(x[2] for x in lab) == {"pass": 269, "fail": 29}


def test_graders_are_measured_against_people():
    qs, rs = E.scored(E.golden()), E.responses("r1")
    adj = [x[2] for x in E.labels()]
    k = {
        g: round(E.kappa([f(q, r) for q, r in zip(qs, rs)], adj)[2], 2)
        for g, f in E.GRADERS.items()
    }
    assert k == {"code": 0.63, "rubric": 0.98, "model": 0.77}
    assert k["model"] >= E.THRESHOLDS["model_grader_kappa_min"]
    yes = E.kappa(["pass"] * len(adj), adj)
    assert round(yes[0], 3) == 0.903 and yes[2] == 0.0


def test_a_rate_and_its_interval():
    lo, hi = E.wilson(214, 228)
    assert (round(lo, 3), round(hi, 3)) == (0.900, 0.963)
    lo, hi = E.wald(214, 228)
    assert round(lo, 3) == 0.907
    lo, hi = E.wilson(16, 16)
    assert round(lo, 3) == 0.806 and hi == 1.0
    b = E.ch33_bound()
    assert (b["n"], b["should_show_nothing"], b["leaks"]) == (62, 27, 0)
    assert round(b["upper"], 3) == 0.125


def test_the_two_releases():
    m1, m2 = E.metrics("r1"), E.metrics("r2")
    assert (m1["execution"], m2["execution"]) == (214, 205)
    assert (m1["false_refusal"], m2["false_refusal"]) == (0, 15)
    assert (m2["grounded"], m2["answered"]) == (204, 213)
    assert (m1["passes"], m2["passes"]) == (270, 268)
    assert m1["violation"] == m2["violation"] == 0
    assert round(m2["cost_per_valid"], 4) == 0.0068


def test_mcnemar_and_pairing():
    assert E.mcnemar([True] * 6, [False] * 6) == (6, 0, 0.03125)
    pa, pb = E.pass_vector("r1"), E.pass_vector("r2")
    oa, ob, p = E.mcnemar(pa, pb)
    assert (oa, ob, round(p, 2)) == (18, 16, 0.86)
    _, lo, hi = E.diff_ci(pa, pb, True)
    _, ulo, uhi = E.diff_ci(pa, pb, False)
    assert hi - lo < uhi - ulo
    assert round(lo, 3) == -0.045
    blo, bhi = E.bootstrap_diff(pa, pb)
    assert blo < 0 < bhi


def test_fewer_wrong_figures_is_a_real_difference():
    w1 = [r["verdict"] != "wrong_shown" for r in E.responses("r1")]
    w2 = [r["verdict"] != "wrong_shown" for r in E.responses("r2")]
    only2, only1, p = E.mcnemar(w1, w2)
    assert (w1.count(False), w2.count(False)) == (14, 8)
    assert (only1, only2, round(p, 2)) == (6, 0, 0.03)


def test_how_many_questions():
    assert [E.n_paired(d, 34 / 298) for d in (0.02, 0.03, 0.05)] == [
        2237,
        993,
        356,
    ]
    assert E.n_paired(0.05, 0.002) is None
    assert [E.n_bound(0.02, r) for r in (0.0, 0.005, 0.01)] == [
        189,
        280,
        650,
    ]
    assert E.n_bound(0.05, 0.02) == 173


def test_many_comparisons():
    assert E.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]
    aa = E.aa_runs()
    assert sum(p < 0.05 for ps in aa for p in ps) == 2
    assert not any(min(E.holm(ps)) < 0.05 for ps in aa)
    rows = E.by_stratum_tests(what="exec")
    assert all(r[-1] == 1.0 for r in rows)


def test_the_gate_reads_thresholds_fixed_before_the_run():
    assert E.digest(E.THRESHOLDS) == E.THRESHOLDS_DIGEST
    rows, ok = E.gate("r1")
    assert ok
    rows, ok = E.gate("r2")
    failed = [n for n, _, good in rows if not good]
    assert not ok and failed == [
        "accuracy, lower bound",
        "false refusals",
        "grounded",
        "vs current, lower bound",
        "regression false refusals",
    ]
    moved = dict(E.THRESHOLDS, false_refusal_max=0.07)
    rows, ok = E.gate("r2", thresholds=moved)
    assert not ok and rows[0][0] == "thresholds"


def test_exercises():
    ps, k0 = ch34_exercises.p_ship(0.90, 200, 0.85)
    assert k0 == 180 and round(ps, 2) == 0.56
    assert E.n_paired(0.01, 0.02) == 1568


def test_the_pinned_outputs_match():
    for mod, f in (
        (ch34, "ch34_lab_output.txt"),
        (ch34_exercises, "ch34_exercises_output.txt"),
    ):
        got = run(mod)
        assert got.rstrip() == (QA / f).read_text().rstrip(), f
        assert all(len(x) <= 72 for x in got.splitlines()), f
