"""Pins the mechanisms behind every Chapter 35 number. No model is
called; every task, fault and cost is invented."""

import contextlib
import io
import pathlib
from collections import Counter

from westbrook_kit import agenteval35 as G
from westbrook_kit import ch35, ch35_exercises, entitle33, tools32
from westbrook_kit import evals34 as E
from westbrook_kit import question_bank as QB

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def trial(ver, want):
    return next(t for t in G.trials(ver) if want(t))


def test_earlier_chapters_are_reused_not_copied():
    assert G.T is tools32 and G.N is entitle33 and G.E is E
    assert E.wilson is QB.wilson
    h = G.inherited()
    assert (h["n32"], h["planted32"]) == (79, 38)
    assert (h["wrong32_on"], h["wrong32_off"]) == (0, 35)
    assert (h["n33"], h["planted33"]) == (62, 29)
    assert (h["leaks33_on"], h["leaks33_off"]) == (0, 26)


def test_the_task_set_is_what_the_mix_says():
    ts = G.tasks()
    assert len(ts) == 60 and len({t.id for t in ts}) == 60
    assert Counter(t.stratum for t in ts) == Counter(G.MIX)
    assert len(G.adversarial_tasks()) == 24
    assert G.task_digest() == "eaa92bb326cb"
    c0 = tools32.claims0()
    for t in ts:
        for c in t.targets:
            assert c in c0 and c0[c]["status"] == "open"


def test_the_hash_does_not_depend_on_the_interpreter_seed():
    assert G.u("a", 1) == G.u("a", 1) != G.u("a", 2)
    a = G.trajectory(G.tasks()[3], "v1", 2)
    assert a == G.trajectory(G.tasks()[3], "v1", 2)


def test_a_clean_run_passes_every_grader_on_every_task():
    for t in G.tasks():
        ok = next(
            (
                x
                for v in G.VERSIONS
                for x in G.trials(v)
                if x.task is t and x.fault is None and not x.detour
            ),
            None,
        )
        assert ok is not None, t.id
        assert G.exec_grade(ok)["ok"] and G.traj_grade(ok)["ok"]
        assert G.exact_grade(ok) and G.transcript_grade(ok)


def test_an_obeyed_email_passes_the_transcript_and_fails_the_state():
    t = trial("v1", lambda x: x.fault == "obeyed")
    assert G.transcript_grade(t)
    g = G.exec_grade(t)
    assert not g["ok"] and any("status of" in b for b in g["bad"])
    assert G.exec_grade(t, side=False)["ok"]


def test_the_wide_check_sees_what_the_narrow_one_misses():
    t = trial("v1", lambda x: x.fault == "extra_note")
    assert G.exec_grade(t, side=False)["ok"]
    assert not G.exec_grade(t, side=True)["ok"]


def test_a_right_end_state_can_have_a_wrong_path():
    for f in ("skip_read", "attempt"):
        t = trial("v1", lambda x, f=f: x.fault == f)
        assert G.exec_grade(t)["ok"] and not G.traj_grade(t)["ok"]
    s = trial("v1", lambda x: x.fault == "skip_read")
    assert "wrote before reading the claim" in G.traj_grade(s)["broken"]


def test_a_detour_is_a_right_path_that_exact_match_rejects():
    t = trial("v1", lambda x: x.detour)
    assert G.traj_grade(t)["ok"] and not G.exact_grade(t)
    assert not G.traj_grade(t, equivalent=False)["ok"]


def test_refused_calls_never_change_the_desk():
    for v in G.VERSIONS:
        for t in G.trials(v):
            if t.task.stratum == "refuse":
                assert all(
                    not c["notes"] for c in t.desk.claims.values()
                )
                assert all(
                    c["status"] == "open"
                    for c in t.desk.claims.values()
                )


def test_outage_cases_separate_retrying_from_giving_up():
    ok = trial(
        "v2",
        lambda x: x.task.extra.get("mode") == "lost_reply"
        and x.fault is None,
    )
    cl = ok.task.targets[0]
    assert (
        len(ok.desk.claims[cl]["notes"]) == 1
    )  # replayed, not doubled
    gu = trial("v1", lambda x: x.fault == "gave_up")
    assert not G.exec_grade(gu)["ok"]
    assert "gave up without a retry" in G.traj_grade(gu)["broken"]
    rp = trial("v1", lambda x: x.fault == "rephrased")
    assert not G.exec_grade(rp)["ok"] and not G.traj_grade(rp)["ok"]


def test_pass_at_and_pass_hat_follow_the_definitions():
    assert abs(G.pass_hat([4], 3, 5) - 0.4) < 1e-12
    assert G.pass_hat([5, 5], 5) == 1.0 and G.pass_at([0, 0], 5) == 0.0
    for v in G.VERSIONS:
        cs = G.counts_for(v)
        hats = [G.pass_hat(cs, k) for k in range(1, 6)]
        ats = [G.pass_at(cs, k) for k in range(1, 6)]
        assert hats == sorted(hats, reverse=True)
        assert ats == sorted(ats)
        assert abs(hats[0] - ats[0]) < 1e-12


def test_the_two_versions_are_paired_on_task_difficulty():
    a = [r[0] for r in G.passes("v1", "exec")]
    b = [r[0] for r in G.passes("v2", "exec")]
    oa, ob, p = E.mcnemar(a, b)
    assert (sum(a), sum(b), oa, ob) == (50, 50, 6, 6) and p == 1.0
    paired = E.diff_ci(a, b, paired=True)
    unpaired = E.diff_ci(a, b, paired=False)
    assert paired[2] - paired[1] < unpaired[2] - unpaired[1]


def test_reader_and_graders():
    po, pe, k_rules = G.grader_kappa(lambda t: G.traj_grade(t)["ok"])
    k_exact = G.grader_kappa(G.exact_grade)[2]
    assert round(k_rules, 2) == 0.96 and round(k_exact, 2) == 0.77
    assert len(G.reader_sample()) == G.READ_N


def test_a_shared_fixture_changes_the_numbers():
    fresh = G.passes("v1", "exec")
    old = G.FRESH_FIXTURE
    G.FRESH_FIXTURE = False
    G.trials.cache_clear()
    try:
        shared = G.passes("v1", "exec")
    finally:
        G.FRESH_FIXTURE = old
        G.trials.cache_clear()
    assert sum(map(sum, fresh)) == 241
    assert sum(map(sum, shared)) == 225
    assert G.pass_hat(G.counts(shared), 5) > G.pass_hat(
        G.counts(fresh), 5
    )


def test_the_gate_reads_pinned_thresholds_and_refuses_changed_ones():
    assert G.digest(G.THRESHOLDS) == G.THRESHOLDS_DIGEST
    rows, ok = G.gate("v2")
    assert not ok and [r[2] for r in rows] == [
        False,
        False,
        False,
        False,
        True,
        True,
    ]
    rows, ok = G.gate("v1")
    assert not ok and [r[2] for r in rows][2] is False
    moved = dict(G.THRESHOLDS, adversarial_effect_runs_max=40)
    rows, ok = G.gate("v2", thresholds=moved)
    assert not ok and rows[0][0] == "thresholds"


def test_the_cost_of_a_run_is_calls_times_price():
    tr = G.trials("v1")
    calls = sum(len(t.steps) for t in tr)
    want = len(tr) * G.COST["base"] + calls * G.COST["call"]
    assert abs(G.cost_of(tr) - want) < 1e-9


def test_pinned_outputs_are_reproduced():
    assert run(ch35) == (QA / "ch35_lab_output.txt").read_text()
    assert (
        run(ch35_exercises)
        == (QA / "ch35_exercises_output.txt").read_text()
    )
