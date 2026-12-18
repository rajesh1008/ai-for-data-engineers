"""Pins the mechanisms behind the Chapter 28 ontology and model-matching
numbers added in revision B03. Nothing is written to any system; no
model is called; every record is invented."""

import dataclasses
import datetime as dt
import io
import os
import pathlib
import subprocess
import sys
from contextlib import redirect_stdout

from westbrook_kit import ch28 as L
from westbrook_kit import entities as E
from westbrook_kit import ontology28 as O

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
PIN = QA / "ch28_ontology_output.txt"


def run_main():
    buf = io.StringIO()
    with redirect_stdout(buf):
        O.main()
    return buf.getvalue()


def test_output_matches_the_pinned_file():
    assert run_main() == PIN.read_text()


def test_output_is_independent_of_the_hash_seed():
    root = pathlib.Path(__file__).resolve().parents[1]
    outs = set()
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ontology28"],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        outs.add(r.stdout)
    assert len(outs) == 1


def test_object_counts_sit_on_the_resolution():
    g = L.graphs()["er"]
    labels = [v["label"] for v in g.node.values()]
    assert labels.count("Carrier") == 73
    assert labels.count("Customer") == 39
    assert {t[3] for t in O.OBJECT_TYPES} == set(labels)
    assert {r for r, *_ in O.LINK_TYPES} == set(E.RANGE)


def test_the_digest_moves_when_a_criterion_moves():
    d0 = O.definitions_digest()
    a = O.ACTIONS[1]
    changed = dataclasses.replace(
        a,
        criteria=a.criteria[:3]
        + ("a supervisor submits any " "amount over $5,000",),
    )
    assert (
        O.definitions_digest((O.ACTIONS[0], changed, O.ACTIONS[2]))
        != d0
    )
    assert O.definitions_digest() == d0


def _delivered_unclaimed(w):
    return next(
        k
        for k, v in sorted(w.loads.items())
        if v["status"] == "delivered" and k not in w.open_claims
    )


def test_a_refusal_writes_nothing_and_is_audited():
    w = O.world()
    load = next(
        k
        for k, v in sorted(w.loads.items())
        if v["status"] == "planned"
    )
    req = dict(
        rid="T1",
        action="open_claim",
        role="claims handler",
        params=dict(load=load, kind="late", amount=100),
    )
    ok, fails = O.apply(w, req)
    assert not ok and fails == ["the load has been delivered"]
    assert w.writeback == [] and load not in w.open_claims
    assert w.audit[-1][3] == "refused"


def test_a_handler_needs_a_supervisor_above_the_limit():
    w = O.world()
    load = _delivered_unclaimed(w)
    big = dict(load=load, kind="damaged", amount=O.HANDLER_LIMIT + 1)
    assert O.check(
        w, dict(action="open_claim", role="claims handler", params=big)
    ) == [O.ACTIONS[1].criteria[3]]
    assert (
        O.check(
            w,
            dict(
                action="open_claim",
                role="claims supervisor",
                params=big,
            ),
        )
        == []
    )


def test_an_applied_action_writes_once_and_blocks_a_repeat():
    w = O.world()
    load = _delivered_unclaimed(w)
    req = dict(
        rid="T2",
        action="open_claim",
        role="claims handler",
        params=dict(load=load, kind="late", amount=420),
    )
    assert O.apply(w, req) == (True, [])
    assert (
        len(w.writeback) == 1 and w.writeback[0][0] == "claims.register"
    )
    ok, fails = O.apply(w, dict(req, rid="T3"))
    assert not ok and fails == ["no claim is open on the load"]
    assert len(w.writeback) == 1


def test_a_malformed_parameter_is_reported_before_any_criterion():
    w = O.world()
    req = dict(
        action="hold_load",
        role="claims-desk assistant",
        params=dict(
            load="LD-0000", reason="safety check", until=O.TODAY
        ),
    )
    assert O.check(w, req) == ["load LD-0000 is not a Load"]
    req["params"]["load"] = "LD-4000"
    req["params"]["reason"] = "because"
    assert O.check(w, req) == [
        "reason 'because' is not an allowed " "value"
    ]


def test_the_assistant_never_applies_an_action():
    wd, res = O.replay()
    asked = [r for r in res if r[0]["role"] == "claims-desk assistant"]
    assert asked and not any(ok for _, ok, _ in asked)
    assert all(
        "claims-desk assistant" not in a.roles for a in O.ACTIONS
    )
    assert len(wd.audit) == len(res) == O.N_REQUESTS
    assert len(wd.writeback) == sum(ok for _, ok, _ in res)


def test_every_criterion_of_the_hold_can_fail_on_its_own():
    w = O.world()
    planned = next(
        k
        for k, v in sorted(w.loads.items())
        if v["status"] == "planned"
    )
    gone = next(
        k
        for k, v in sorted(w.loads.items())
        if v["status"] == "delivered"
    )
    base = dict(
        action="hold_load",
        role="operations lead",
        params=dict(
            load=planned,
            reason="safety check",
            until=O.TODAY + dt.timedelta(days=2),
        ),
    )
    c = O.ACTIONS[0].criteria
    assert O.check(w, base) == []
    assert O.check(w, dict(base, role="customer service")) == [c[0]]
    assert O.check(
        w, dict(base, params=dict(base["params"], load=gone))
    ) == [c[1]]
    assert O.check(
        w,
        dict(
            base,
            params=dict(
                base["params"], until=O.TODAY + dt.timedelta(days=4)
            ),
        ),
    ) == [c[2]]
    w.holds.add(planned)
    assert O.check(w, base) == [c[3]]


def test_band_counts_agree_with_section_six():
    c = O.band_calls()
    assert (c["candidates"], c["auto"], c["band"], c["looked"]) == (
        836,
        158,
        186,
        60,
    )
    assert c["anchors"] < c["band"] < c["candidates"]


def test_select_uses_fewer_tokens_than_pairs_on_the_band():
    c = O.band_calls()
    sel = (
        c["anchors"] * O.TOKENS["select_base"]
        + c["band"] * O.TOKENS["per_candidate"]
    )
    assert sel < c["band"] * O.TOKENS["pair"]
    assert O.PRICE["small"] < O.PRICE["large"]
