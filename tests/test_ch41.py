"""Pins the mechanisms behind every Chapter 41 number. Nothing is
deployed and no model is called; the traffic is synthetic, and the
catalogue, the routes, the keys and the calendar are assumed."""

import contextlib
import dataclasses
import io
import pathlib
import subprocess
import sys

from westbrook_kit import ch41, ch41_exercises
from westbrook_kit import entitle33 as E
from westbrook_kit import gates37 as P
from westbrook_kit import release40 as R
from westbrook_kit import shadow38 as S
from westbrook_kit import surface41 as V
from westbrook_kit import tools32 as X
from westbrook_kit import trace39 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def planned():
    return ch41.after_plan(V.estate41())


def failing(rows):
    return [i + 1 for i, r in enumerate(rows) if not r[1]]


def test_earlier_fixtures_are_reused_not_copied():
    assert V.R is R and V.T is T and V.P is P and V.E is E and V.X is X
    assert V.R.T is T and V.R.S is S
    assert len(V.register41_base()) == 18
    assert V.register41_base()[-1]["chain"] == "1dc9fc3ccc88"


def test_the_catalogue_search_finds_what_the_allowlist_does_not():
    g = V.gaps()
    assert len(V.CATALOGUE) == 22
    assert len(g["unlabelled"]) == 4 and len(g["orphans"]) == 4
    dis = V.discovery()
    assert len(dis) == 15
    assert sorted(a.name for a in dis if V.sensitive(a)) == sorted(
        g["unlabelled"]
    )
    assert not any(V.sensitive(a) for a in V.allowlist())
    assert all(V.readable(a.label, V.ROLE) for a in V.allowlist())
    assert not V.readable("", V.ROLE)
    assert not V.readable("customer", V.ROLE)


def test_every_tool_table_is_on_the_allowlist():
    assert set(V.tool_tables()) <= set(V.ALLOW)


def test_m4_adds_three_fields_and_digests_are_canonical():
    assert R.changed(R.M2, V.M4) == [
        "catalogue",
        "catalogue_digest",
        "routes",
        "routes_digest",
        "surface",
    ]
    assert V.M4["limits_digest"] == R.M2["limits_digest"]
    again = V.manifest41(tuple(reversed(V.ALLOW)))
    assert R.mdigest(again) == R.mdigest(V.M4)
    assert R.mdigest(V.M4A) != R.mdigest(V.M4)
    assert [p[3] for p in V.proposals()] == [
        "Carmen Figueroa",
        "Erik Lundgren",
        "Kasia Dziedzic",
    ]


def test_the_plan_finds_three_hand_edits_and_the_saved_plan_clears_them():
    est = V.estate41()
    pl = R.plan(V.DESIRED41, est.infra)
    assert [p[0] for p in pl] == [
        "catalogue.edits_through",
        "model_gateway.key_overlap_min",
        "portal.egress",
    ]
    assert R.apply(pl, "0" * 12, est.infra) is None
    assert not R.plan(V.DESIRED41, planned().infra)


def test_m4_passes_only_after_the_plan_and_each_row_can_refuse_alone():
    es = V.register41()
    rows = V.rows41(V.estate41(), R.M2, V.M4, es, V.RECORDED_ON)
    assert failing(rows) == [10]
    assert V.ROW_NAMES[9] == rows[9][0]
    est = planned()
    rows = V.rows41(est, R.M2, V.M4, es, V.RECORDED_ON)
    assert R.passes(rows) and len(rows) == 10
    # row 1: a lane that runs something else
    odd = dataclasses.replace(
        est, running=dict(est.running, staging=R.M3)
    )
    assert failing(V.rows41(odd, R.M2, V.M4, es, V.RECORDED_ON)) == [1]
    # row 2 and 3: no allowance, no line
    assert failing(
        V.rows41(est, R.M2, V.M4, V.register41_base(), V.RECORDED_ON)
    ) == [2, 3]
    edits = dict(
        (
            n,
            failing(
                V.rows41(est, R.M2, m, ch41.es_for(m), V.RECORDED_ON)
            ),
        )
        for n, m in ch41_exercises.edit_manifests()
    )
    assert list(edits.values()) == [[4, 5], [5], [6], [7], [8], [4]]


def test_the_gateway_refuses_aliases_and_callers_that_name_a_model():
    r = V.M4["routes"]
    assert V.resolve(r, "claims-model") == (
        200,
        "claims-model-a@2028-02",
    )
    assert V.resolve(r, "claims-model", "claims-model-latest")[0] == 400
    assert "alias" in V.resolve(r, "claims-model", "x-latest")[1]
    assert (
        V.resolve(r, "claims-model", "claims-model-b@2028-06")[0] == 400
    )
    assert V.resolve(r, "nope") == (404, "no such route")


def test_the_calendar_refuses_a_retiring_model_after_the_margin():
    assert V.days_left("claims-model-a@2028-02", "2028-06-22") is None
    assert V.days_left("claims-model-a@2028-02", V.NOTICE_ON) == 191
    assert V.stale_after("claims-model-a@2028-02") == "2028-11-01"
    assert V.stale_after(V.EMBED_OLD) == "2028-09-01"
    est, es = planned(), V.register41()
    for on, ok in (("2028-10-31", True), ("2028-11-02", False)):
        rows = V.rows41(est, R.M2, V.M4, es, on)
        assert R.passes(rows) is ok
        if not ok:
            assert failing(rows) == [7, 9]
    old = [a.name for a in V.CATALOGUE if a.embed == V.EMBED_OLD]
    assert not set(old) & set(V.ALLOW)


def test_a_rotation_needs_an_overlap_longer_than_the_slowest_replica():
    assert V.rotation_study(0) == dict(
        calls=2300, in_window=74, failed=46, runs=14
    )
    assert V.rotation_study(2)["failed"] == 46
    assert V.rotation_study(3)["failed"] == 0
    assert V.rotation_study(V.OVERLAP_MIN)["failed"] == 0
    assert V.rotation_grid(0) == (175, 480)
    assert V.rotation_grid(10) == (0, 480)
    assert V.rotation_grid(10, lag_max=12) == (58, 480)
    assert V.rotation_grid(12, lag_max=12) == (0, 480)


def test_the_card_names_its_manifest_only_on_the_release_traces():
    base, cand = R.release_stream()
    assert all(V.complete(V.card(t)) for t in base + cand)
    assert not any(V.complete(V.card(t)) for t in T.traces())
    assert {V.card(t)["release"] for t in base} == {"M2"}
    assert {V.card(t)["release"] for t in cand} == {"M3"}
    assert V.card(base[0], held=True)["decision"] == "held"


def test_the_queue_order_matters_less_than_the_capacity():
    rank, share = V.ask_rank()
    assert rank == [
        "forwarded text",
        "two claims",
        "low confidence",
        "check down",
    ]
    assert share["forwarded text"] > 0.4
    q8, q12, q16 = (V.queue_study(c) for c in (8, 12, 16))
    assert (q8["fifo"], q8["confidence"], q8["reason"]) == (45, 49, 50)
    assert q8["oracle"] == q8["wrong"] == 79
    assert q8["reason"] - q8["fifo"] < q12["fifo"] - q8["fifo"]
    assert q16["reason"] == 79


def test_holding_every_run_from_noon_enlarges_the_queue():
    base, _ = R.release_stream()
    days = sorted({t.day for t in base})
    assert V.hold_load(base, days[2], 12 * 60) == (11, 18)
    assert V.hold_load(base, days[6], 12 * 60) == (13, 25)


def test_the_portal_admits_a_person_and_nothing_else():
    got = {n: V.portal(t, a, c)[0] for n, t, a, c in V.portal_cases()}
    assert list(got.values()) == [200, 403, 403, 401, 429]
    svc = V.portal(E.service_token(), "CUS-001")
    assert svc[0] == 403


def test_a_quiet_edit_to_the_allowlist_is_seen_by_the_digest():
    est = R.promote(planned(), V.M4, "shadow")
    assert V.reconcile(est) == []
    q = V.quiet_catalogue_edit(
        est, "shadow", "claims_notes", ["", "x", 1]
    )
    assert V.reconcile(q) == ["shadow"]
    assert q.recorded == est.recorded
    rows = V.rows41(
        q, V.M4, V.M4, V.register41(), V.NOTICE_ON, "shadow"
    )
    assert not rows[0][1]


def test_register_lines_chain_and_a_changed_line_is_found():
    es = V.register41()
    assert len(es) == 24 and P.verify_chain(es) is None
    assert [e["gate"] for e in es[18:]] == [41] * 6
    assert es[21]["digest"] == R.mdigest(V.M4)
    bad = [dict(e) for e in es]
    bad[20] = dict(bad[20], recorded="2028-06-19")
    assert P.verify_chain(bad) == 20


def test_pinned_outputs_reproduce():
    assert run(ch41) == (QA / "ch41_lab_output.txt").read_text()
    assert (
        run(ch41_exercises)
        == (QA / "ch41_exercises_output.txt").read_text()
    )
    for f in ("ch41_lab_output.txt", "ch41_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch41_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch41"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
