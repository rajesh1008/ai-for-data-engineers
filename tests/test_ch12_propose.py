"""Pins the Chapter 12 proposal gate added in revision B12 (when an
agent proposes the definition). No model is called: the agent is a
rule-based stand-in; the orders, loads and bridge are Chapter 12's
fixtures; the query log and owners are assumptions."""
import io
import os
import pathlib
import subprocess
import sys
from contextlib import redirect_stdout

import pytest

from westbrook_kit import grain as G
from westbrook_kit import propose12 as P

PIN = pathlib.Path(__file__).resolve().parents[2] / "qa" / \
    "ch12_propose_output.txt"


@pytest.fixture
def con():
    msgs, loads = G.day()
    pos, links = G.orders(loads)
    return G.database(loads, pos, links)


@pytest.fixture
def ps(con):
    out = P.draft_proposals(con)
    for p in out:
        P.recheck(con, p)
    return out


def test_agent_drafts_three_proposals_with_evidence(con):
    ps = P.draft_proposals(con)
    assert [p.metric for p in ps] == [
        "loads_by_carrier", "order_value_by_carrier",
        "on_time_share_by_customer"]
    assert all(p.queries_read and p.tests_run for p in ps)
    # every test the agent ran passed, on the table it named
    assert all(r == "pass" for p in ps for _, r in p.tests_run)
    assert ps[1].grain == "purchase_order"


def test_gate_finds_the_grain_the_agent_did_not_test(ps):
    p2 = ps[1]
    assert p2.state == "rejected"
    grain = dict((n, (ok, note)) for n, ok, note in p2.checks)["grain"]
    assert grain == (False, "most rows per po_number 4")


def test_the_failed_metric_doubles_the_value(ps):
    note = [c for c in ps[1].checks if c[0] == "reconciles"][0]
    assert note[1] is False
    assert note[2] == ("$37,642,433 by the metric, "
                       "$18,440,344 at the grain")


def test_two_proposals_pass_the_checks(ps):
    assert [p.state for p in ps] == [
        "accepted by checks", "rejected", "accepted by checks"]


def test_acceptance_is_not_approval(ps):
    p1, p2, p3 = ps
    for p, who in ((p3, "agent"), (p1, "agent"), (p1, "Ray Marchant"),
                   (p2, "Ray Marchant"), (p3, "Kasia Dziedzic")):
        with pytest.raises(P.NotApproved):
            P.approve(p, who)
    assert p3.state == "accepted by checks" and p3.approved_by is None
    P.approve(p1, "Erik Lundgren")
    assert p1.state == "approved" and P.in_force(p1)


def test_an_approval_holds_for_one_digest(ps):
    p1 = ps[0]
    P.approve(p1, "Erik Lundgren")
    assert p1.approved_digest == "a5b8ce4b0cc4"
    p1.expr = "count(distinct e.load_ref)"
    assert not P.in_force(p1)


def test_the_layer_answers_at_the_grain(con):
    with pytest.raises(G.FanOut):
        G.compile_metric("order_value", "carrier")
    rows = con.execute(G.compile_metric("allocated_order_value",
                                        "carrier")).fetchall()
    assert len(rows) == 4
    assert round(sum(v for _, v in rows)) == 18440344


def test_output_matches_the_pinned_file():
    buf = io.StringIO()
    with redirect_stdout(buf):
        P.main()
    if PIN.exists():
        assert buf.getvalue() == PIN.read_text()
    assert "reconciles FAIL" in buf.getvalue()


def test_output_is_independent_of_the_hash_seed():
    root = pathlib.Path(__file__).resolve().parents[1]
    outs = set()
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.propose12"],
            cwd=root, env=env, capture_output=True, text=True, check=True)
        outs.add(r.stdout)
    assert len(outs) == 1
