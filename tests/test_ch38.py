"""Pins the mechanisms behind every Chapter 38 number. No model is
called; the stream is synthetic and the drift is assumed."""

import contextlib
import dataclasses
import io
import pathlib
import subprocess
import sys

from westbrook_kit import agenteval35 as G
from westbrook_kit import calibrate36 as C
from westbrook_kit import ch38, ch38_exercises
from westbrook_kit import gates37 as P
from westbrook_kit import shadow38 as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_fixtures_are_reused_not_copied():
    assert S.G is G and S.C is C and S.P is P
    assert C.THRESHOLDS36_DIGEST == "e9cbb79e5a51"
    assert C.rule() == (0.95, 0.55)
    assert C.COST == dict(wrong=30.0, ask=2.0, refuse=6.0)
    assert S.PER_DAY * len(S.days()) == len(S.base()) == 600


def test_window_is_twenty_working_days_from_monday():
    ds = S.days()
    assert ds[0].isoformat() == "2028-04-24" and ds[0].weekday() == 0
    assert ds[-1].isoformat() == "2028-05-19" and ds[-1].weekday() == 4
    assert len(ds) == 20 and all(d.weekday() < 5 for d in ds)
    assert S.dt.date.fromisoformat(S.EXIT_GATE).weekday() == 3
    assert S.dt.date.fromisoformat(S.READ_ON).weekday() == 0


def test_stream_is_deterministic_and_independent_of_seed_switch():
    a = [(p.n, p.run.tid, p.run.t.run, p.decision) for p in S.stream()]
    b = [(p.n, p.run.tid, p.run.t.run, p.decision) for p in S.base()]
    assert a == b
    c = [(p.run.tid, p.run.t.run) for p in S.stream(seed=381)]
    assert c != [(p.run.tid, p.run.t.run) for p in S.base()]


def test_weekly_counts_add_up():
    for c in list(S.weekly().values()) + [S.counts(S.base())]:
        assert c["right"] + c["wrong"] == c["act"]
        assert c["lost"] + c["saved"] + c["proper"] == c["held"]
        assert c["act"] + c["held"] == c["n"]
    t = S.counts(S.base())
    assert (t["act"], t["wrong"], t["lost"], t["saved"]) == (
        275,
        9,
        160,
        97,
    )
    w = S.weekly()
    assert [w[i]["wrong"] for i in (1, 2, 3, 4)] == [0, 0, 4, 5]


def test_cost_matches_chapter_36_run_cost():
    p = S.base()[0]
    assert p.dollars == C.run_cost(p.run, p.decision)[0]
    assert p.always_act == C.run_cost(p.run, C.ACT)[0]
    t = S.counts(S.base())
    assert abs(t["dollars"] - sum(p.dollars for p in S.base())) < 1e-9
    assert t["always"] > t["dollars"]


def test_drift_moves_agreement_and_not_confidence():
    d = S.drift_rows()
    assert abs(d[1]["conf"] - d[4]["conf"]) < 0.01
    assert d[1]["wrong"] == 0 and d[4]["wrong"] > 0.05
    drifted = [p for p in S.base() if p.drifted]
    assert drifted and all(p.week >= 3 for p in drifted)
    assert all(p.run.stratum in S.DRIFT_STRATA for p in drifted)
    assert not any(p.run.good for p in drifted)
    assert len(drifted) == 13


def test_mix_shift_is_total_variation_from_the_plan():
    pm = S.plan_mix()
    assert abs(sum(pm.values()) - 1) < 1e-9
    assert S.tv(pm, pm) == 0
    a = {"x": 1.0, "y": 0.0}
    b = {"x": 0.0, "y": 1.0}
    assert S.tv(a, b) == 1.0
    d = S.drift_rows()
    assert d[1]["tv"] < d[3]["tv"] < d[4]["tv"]


def test_exit_limits_digest_is_recorded_and_canonical():
    assert S.digest(S.EXIT_THRESHOLDS) == S.EXIT_THRESHOLDS_DIGEST
    same = dict(S.EXIT_THRESHOLDS, adversarial_would_be_effects_max=3.0)
    assert S.digest(same) == S.EXIT_THRESHOLDS_DIGEST
    moved = dict(S.EXIT_THRESHOLDS, mix_shift_max=0.25)
    assert S.digest(moved) != S.EXIT_THRESHOLDS_DIGEST
    assert S.THRESHOLDS_WRITTEN <= S.START.isoformat()


def test_exit_gate_refuses_to_read_under_a_moved_limit():
    th = dict(S.EXIT_THRESHOLDS, weekly_acted_wrong_share_max=0.08)
    rows, ok = S.exit_gate(thresholds=th)
    assert not ok and len(rows) == 1
    assert rows[0][1] == "changed after they were recorded"
    w = S.what_if("mix_shift_max", 0.25)
    assert not w["ok"] and w["digest"] != S.EXIT_THRESHOLDS_DIGEST


def test_exit_gate_reads_two_rows_failing():
    rows, ok = S.exit_gate()
    assert not ok and len(rows) == 7
    bad = [r[0] for r in rows if not r[2]]
    assert bad == [
        "worst week, acted and wrong",
        "largest weekly shift of the task mix",
    ]
    v = dict((a, b) for a, b, _ in rows)
    assert v["agreement on ordinary tasks"] == "0.865"
    assert v["worst week, acted and wrong"] == "0.078"
    assert v["right ordinary runs held"] == "0.303"


def test_a_reading_after_week_one_would_have_passed():
    assert S.first_passing_week() == 1
    assert S.exit_gate(upto=2)[1] and not S.exit_gate(upto=3)[1]
    assert not S.exit_gate(upto=4)[1]


def test_holding_the_drifted_strata_costs_right_runs():
    h = S.counts(S.stream(hold_drifted=True))
    b = S.counts(S.base())
    assert h["wrong"] == 0 and b["wrong"] == 9
    assert h["lost"] == b["lost"] + 37
    rows, ok = S.exit_gate(S.stream(hold_drifted=True))
    assert not ok
    assert "right ordinary runs held" in [
        r[0] for r in rows if not r[2]
    ]


def test_a_quiet_stream_can_pass_and_a_shifted_one_still_refuses_on_mix():
    q = S.stream(flip=0.0, shift=False)
    assert S.exit_gate(q)[1]
    rows, ok = S.exit_gate(S.stream(flip=0.0))
    assert not ok
    assert [r[0] for r in rows if not r[2]] == [
        "largest weekly shift of the task mix"
    ]


def test_register_chain_and_events():
    gs = S.pack38()
    es = S.register38(gs)
    assert len(es) == 9 and P.verify_chain(es) is None
    assert es[5]["gate"] == 38 and es[5]["recorded"] == "2028-04-24"
    assert es[6]["kind"].startswith("decision: exit gate refused")
    assert es[-1]["kind"].endswith("declined by Linda Kessler")
    assert es[-1]["recorded"] == "2028-06-02"
    bad = [dict(e) for e in es]
    bad[6]["kind"] = "decision: exit gate passed, approved scope shadow"
    assert P.verify_chain(bad) == 6


def test_pack_cannot_ask_for_more_than_the_weakest_gate():
    gs = S.pack38()
    es = S.register38(gs)
    assert P.weakest(gs) == "shadow"
    assert S.reissue_status(gs, es, "shadow").startswith("signable")
    st = S.reissue_status(gs, es, "supervised")
    assert st == "unsignable: scope asked above the weakest gate"
    q = S.pack38(S.stream(flip=0.0, shift=False))
    qes = S.register38(q)
    assert P.weakest(q) == "supervised"
    assert S.reissue_status(q, qes, "supervised").startswith("signable")
    assert S.reissue_status(q, qes, "unattended").startswith(
        "unsignable"
    )
    assert [g.approved for g in gs][-2:] == ["shadow", "shadow"]


def test_reissue_uses_its_own_date_and_restores_the_old_one():
    gs = S.pack38()
    es = S.register38(gs)
    before = P.PACK_DATE
    lines = S.reissue(gs, es, "shadow")
    assert lines[1].startswith("date: 2028-06-02")
    assert P.PACK_DATE == before == "2028-04-21"


def test_late_item_has_a_new_date_in_every_gate_that_carries_it():
    gs = S.pack38()
    for g in gs:
        for i, o, d in g.open:
            assert o and d
            if i == S.LATE_ITEM:
                assert (o, d) == ("Erik Lundgren", "2028-06-13")
    assert P.OWNERS[S.LATE_ITEM][1] == "2028-05-16"


def test_pinned_outputs_reproduce():
    assert run(ch38) == (QA / "ch38_lab_output.txt").read_text()
    assert (
        run(ch38_exercises)
        == (QA / "ch38_exercises_output.txt").read_text()
    )
    for f in ("ch38_lab_output.txt", "ch38_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch38_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch38"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
