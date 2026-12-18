"""Pins the mechanisms behind every Chapter 40 number. Nothing is
deployed and no model is called; the traffic is synthetic, and the
candidate model and its defect are planted."""

import contextlib
import dataclasses
import datetime as dt
import io
import pathlib
import subprocess
import sys

from westbrook_kit import agenteval35 as G
from westbrook_kit import calibrate36 as C
from westbrook_kit import ch40, ch40_exercises
from westbrook_kit import gates37 as P
from westbrook_kit import release40 as R
from westbrook_kit import shadow38 as S
from westbrook_kit import trace39 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def passes(rows):
    return R.passes(rows)


def rows_for(est, old, new, es, on, who, ok, lane):
    return R.release_rows(est, old, new, es, on, who, ok, lane)


def r1_register():
    return R.release_line(
        T.register39(),
        R.R1_RECORDED,
        "release R-1: x",
        R.mdigest(R.M2),
    )


def test_earlier_fixtures_are_reused_not_copied():
    assert R.T is T and R.S is S and R.P is P and R.G is G and R.C is C
    assert T.RULES_DIGEST == "38f1116c6e24"
    assert len(T.register39()) == 12


def test_manifest_digests_are_canonical_and_tied_to_the_limits():
    assert R.M1["limits_digest"] == T.RULES_DIGEST
    assert R.M2["limits_digest"] == "f078349ab47a"
    assert R.M2["limits_digest"] == T.rules_digest(R.M2["limits"])
    assert R.changed(R.M1, R.M2) == [
        "limits.p95_ms_max",
        "limits_digest",
    ]
    assert R.changed(R.M2, R.M3) == ["model"]
    m = dict(R.M2, limits=dict(R.M2["limits"], p95_ms_max=14000.0))
    assert R.mdigest(m) == R.mdigest(R.M2)
    swapped = dict(reversed(list(R.M2["limits"].items())))
    assert R.mdigest(dict(R.M2, limits=swapped)) == R.mdigest(R.M2)
    assert R.mdigest(dict(R.M2, build="gw-1.4.1")) != R.mdigest(R.M2)


def test_the_plan_finds_the_hand_edits_and_applies_only_what_was_saved():
    est = R.estate0()
    pl = R.plan(R.DESIRED, est.infra)
    assert [k for k, *_ in pl] == [
        "gateway.egress",
        "trace_store.retention_days",
    ]
    done = R.apply(pl, R.plan_digest(pl), est.infra)
    assert R.plan(R.DESIRED, done) == []
    moved = R.plan(
        dict(R.DESIRED, **{"gateway.replicas": 3}), est.infra
    )
    assert R.apply(moved, R.plan_digest(pl), est.infra) is None


def test_r1_is_refused_with_drift_and_passes_after_the_plan():
    es = r1_register()
    est = R.estate0()
    rows = rows_for(
        est,
        R.M1,
        R.M2,
        es,
        R.R1_STAGING,
        "Erik Lundgren",
        "Ray Marchant",
        "staging",
    )
    bad = [n for n, ok, _ in rows if not ok]
    assert bad == ["plan for the estate is empty"]
    pl = R.plan(R.DESIRED, est.infra)
    est = dataclasses.replace(
        est, infra=R.apply(pl, R.plan_digest(pl), est.infra)
    )
    assert passes(
        rows_for(
            est,
            R.M1,
            R.M2,
            es,
            R.R1_STAGING,
            "Erik Lundgren",
            "Ray Marchant",
            "staging",
        )
    )
    est = R.promote(est, R.M2, "staging")
    assert passes(
        rows_for(
            est,
            R.M1,
            R.M2,
            es,
            R.R1_SHADOW,
            "Erik Lundgren",
            "Ray Marchant",
            "shadow",
        )
    )
    assert not passes(
        rows_for(
            est,
            R.M1,
            R.M2,
            es,
            R.R1_SHADOW,
            "Ray Marchant",
            "Ray Marchant",
            "shadow",
        )
    )


def clean_estate():
    est = R.estate0()
    pl = R.plan(R.DESIRED, est.infra)
    return dataclasses.replace(
        est, infra=R.apply(pl, R.plan_digest(pl), est.infra)
    )


def test_each_row_of_the_gate_can_refuse_alone():
    es = r1_register()
    est = R.promote(clean_estate(), R.M2, "staging")
    ok = lambda e, new, es_=es, on=R.R1_SHADOW, lane="shadow": [
        n
        for n, good, _ in rows_for(
            e, R.M1, new, es_, on, "Erik Lundgren", "Ray Marchant", lane
        )
        if not good
    ]
    assert ok(est, R.M2) == []
    assert ok(est, dict(R.M2, build="gw-1.4.1")) != []
    higher = dict(R.M2, limits=dict(R.M2["limits"], p95_ms_max=15000))
    assert "every changed field has an allowance in the register" in ok(
        est, higher
    )
    assert "new manifest's digest recorded before the apply" in ok(
        est, R.M2, T.register39()
    )
    alias = dict(R.M2, model="claims-model-a@latest")
    assert "model pinned to a dated version, not an alias" in ok(
        est, alias
    )
    held = dataclasses.replace(est, switch="hold_all")
    assert ok(held, R.M2) == ["switch at normal"]
    fresh = clean_estate()
    assert ok(fresh, R.M2) == ["manifest has passed the lane before"]
    short = dataclasses.replace(est, keep=1)
    assert ok(short, R.M2) == ["previous manifest kept for a rollback"]


def test_r1_replay_moves_no_day_on_the_shadow_weeks_and_one_slow_day():
    trs = T.traces()
    a = T.evaluate(trs, R.M1["limits"], check=False)
    b = T.evaluate(trs, R.M2["limits"], check=False)
    assert a == b
    n12 = n14 = 0
    for i, ps in enumerate(T.stream_set("drift", 30, 431)):
        tt = T.traces_of(ps, f"drift{i}", ops=True)
        for v in T.day_only(tt).values():
            n12 += v["p95_ms"] > 12000
            n14 += v["p95_ms"] > 14000
    assert (n12, n14) == (30, 29)


def test_candidate_trace_is_consistent_and_deterministic():
    base, cand = R.release_stream()
    again = R.release_stream()[1]
    assert [T.canon(t) for t in cand] == [T.canon(t) for t in again]
    for b, c in zip(base[:200], cand[:200]):
        kids = c.spans[1:]
        assert c.root.ms == sum(s.ms for s in kids)
        assert c.root.attrs["claims.release"] == "M3"
        assert b.root.attrs["claims.release"] == "M2"
        assert c.tokens_in == b.tokens_in
        assert c.decision == b.decision and c.good == b.good
        for x, y in zip(b.tools, c.tools):
            if x.attrs["gen_ai.tool.name"] != R.DEFECT_TOOL:
                assert (
                    x.attrs["claims.retry.count"]
                    == y.attrs["claims.retry.count"]
                )
    assert sum(len(t.tools) for t in cand) == sum(
        len(t.tools) for t in base
    )


def test_canary_halts_on_the_second_day_on_tool_retries():
    base, cand = R.release_stream()
    rows, res = R.canary(base, cand, R.M3["limits"])
    assert res == (
        "halt",
        dt.date(2028, 6, 15),
        ["tool retries"],
        "canary",
    )
    first, second = rows
    assert (first["runs"], first["calls"]) == (11, 24)
    assert first["sig"]["retry_share"] > R.M3["limits"]["retry_share"]
    assert first["fires"] == []
    assert (second["runs"], second["calls"]) == (20, 41)
    assert round(second["sig"]["retry_share"], 3) == 0.098
    assert R.exposed(rows, base) == (20, 60)


def test_a_fixed_candidate_completes_under_14000_and_not_always_under_12000():
    ok = R.canary_study(30, 481, 0.0, R.M3["limits"])
    assert all(r[0] == "complete" and r[3] == "all" for r in ok)
    old = R.canary_study(30, 481, 0.0, R.M1["limits"])
    assert sum(r[0] == "halt" for r in old) == 8
    assert all(r[2] == ["slow runs"] for r in old if r[0] == "halt")
    bad = R.canary_study(30, 481, R.DEFECT_P, R.M3["limits"])
    assert sum(r[0] == "halt" for r in bad) == 30
    assert sum(r[1] == dt.date(2028, 6, 15) for r in bad) == 27


def test_quality_rules_are_too_noisy_on_a_canary_cohort():
    w = R.canary_window_study(30, 481, 0.25)
    assert w == dict(
        total=480, over_wrong=30, over_agree=58, acted_median=17
    )


def test_rollback_restores_the_recorded_manifest_if_it_is_kept():
    est = R.promote(
        R.promote(R.estate0(), R.M2, "shadow"), R.M3, "shadow"
    )
    rb = R.rollback(est, "shadow")
    assert R.mdigest(rb.running["shadow"]) == R.mdigest(R.M2)
    assert rb.recorded["shadow"] == R.mdigest(R.M2)
    for keep, one, two in (
        (1, False, False),
        (2, True, False),
        (3, True, True),
    ):
        e = dataclasses.replace(R.estate0(), keep=keep)
        e = R.promote(R.promote(e, R.M2, "shadow"), R.M3, "shadow")
        r1 = R.rollback(e, "shadow")
        r2 = R.rollback(r1, "shadow") if r1 else None
        assert (r1 is not None, r2 is not None) == (one, two)


def test_a_quiet_edit_is_seen_and_stops_the_next_release():
    est = R.promote(R.estate0(), R.M2, "shadow")
    qe = R.quiet_edit(est, "shadow", "p95_ms_max", 13000)
    assert R.unrecorded(qe, "shadow") and not R.unrecorded(
        est, "shadow"
    )
    es = R.register40()
    rows = rows_for(
        qe,
        R.M2,
        R.M3,
        es,
        R.R2_RECORDED,
        "Erik Lundgren",
        "Kasia Dziedzic",
        "shadow",
    )
    assert rows[0][1] is False


def test_the_switch_asymmetry_and_its_log():
    for who in R.HOLD_BY:
        assert R.may_flip(who, "hold_all")
    for who in ("Martin Hollings", "Chidi Abara"):
        assert not R.may_flip(who, "hold_all")
    assert R.may_flip("Linda Kessler", "normal")
    assert not R.may_flip("Erik Lundgren", "normal")
    assert R.may_flip("Erik Lundgren", "normal", "Kasia Dziedzic")
    assert not R.may_flip("Ray Marchant", "normal", "Kasia Dziedzic")
    log = R.flip([], "t1", "Kasia Dziedzic", "hold_all", "drill")
    assert R.flip(log, "t2", "Erik Lundgren", "normal", "x") is None
    log = R.flip(
        log, "t2", "Erik Lundgren", "normal", "x", "Kasia Dziedzic"
    )
    assert len(log) == 2 and log[1]["chain"] != log[0]["chain"]
    assert R.flip([], "t", "Martin Hollings", "hold_all", "x") is None


def test_the_switch_holds_the_next_run_and_the_replay_counts():
    trs = T.traces()
    day, minute = dt.date(2028, 5, 15), 12 * 60
    end = dt.date(2028, 5, 19)
    assert R.switch_effect(trs, day, minute, end) == (59, 5)
    h = R.held(trs, day, minute, end)
    for t in h:
        late = t.day > day or (
            t.day == day and R.start_minute(t) >= minute
        )
        if late and t.day <= end:
            assert t.decision == C.ASK
            assert t.root.attrs["claims.switch"] == "hold_all"
        else:
            assert (
                t.decision
                == next(x for x in trs if x.n == t.n).decision
            )
    fri = dt.date(2028, 5, 19)
    assert round(T.daily(trs)[fri]["acted_wrong"], 3) == 0.078
    assert T.daily(h)[fri]["acted_wrong"] == 0


def test_register_lines_chain_and_a_changed_line_is_found():
    es = R.register40()
    assert len(es) == 16 and P.verify_chain(es) is None
    base, cand = R.release_stream()
    _, res = R.canary(base, cand, R.M3["limits"])
    es = R.close_r2(es, res[1], "tool retries")
    assert len(es) == 18 and P.verify_chain(es) is None
    assert es[-1]["digest"] == R.mdigest(R.M2)
    assert es[-2]["digest"] == R.mdigest(R.M3)
    assert R.ruled(
        es, "model", R.M2["model"], R.M3["model"], "Linda Kessler"
    )
    assert not R.ruled(
        es, "model", R.M3["model"], R.M2["model"], "Linda Kessler"
    )
    forged = [dict(e) for e in es]
    forged[13]["kind"] = "release R-1: nothing"
    assert P.verify_chain(forged) == 13


def test_pinned_outputs_reproduce():
    assert run(ch40) == (QA / "ch40_lab_output.txt").read_text()
    assert (
        run(ch40_exercises)
        == (QA / "ch40_exercises_output.txt").read_text()
    )
    for f in ("ch40_lab_output.txt", "ch40_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch40_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch40"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
