"""Pins the mechanisms behind every Chapter 46 number. Nothing is
called and nothing is legal advice; the owners, reasons, dates and the
exercise companies are assumed (configs/ch46.yaml)."""

import contextlib
import dataclasses
import io
import pathlib
import subprocess
import sys

import pytest

from westbrook_kit import ch46, ch46_exercises as E
from westbrook_kit import gates37 as P
from westbrook_kit import incident43 as I
from westbrook_kit import never46 as N
from westbrook_kit import ontology28 as O
from westbrook_kit import regulation45 as Z
from westbrook_kit import security44 as X
from westbrook_kit import tools32 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


@pytest.fixture(scope="module")
def es():
    return N.register46()


def test_earlier_fixtures_are_reused_not_copied():
    assert N.T is T and N.X is X and N.I is I and N.Z is Z
    assert N.O is O and N.P is P
    assert len(Z.register45()) == 45  # Chapter 45's register unchanged


def test_refusals_on_file_have_no_owner():
    k = N.refusals_on_file()
    assert (k["n"], k["places"], k["owner"]) == (9, 5, 0)
    assert (k["reason"], k["test"]) == (3, 3)
    assert [r.what for r in k["lifted"]] == [
        "delegate to another organisation's agent"
    ]


def test_desk_tools_keep_chapter_32_effect_classes():
    for a in N.ACTIONS:
        if a.name in T.TOOLS:
            assert N.effect_class(a) == T.TOOLS[a.name].cls, a.name


def test_three_tests_sort_sixteen_actions():
    never, below = N.sort_actions()
    assert len(N.ACTIONS) == 16
    assert [a.name for a in never] == [ln.action for ln in N.LINES]
    assert all(a.check for a in below)  # all below the line are checked


def test_checkable_but_irreversible_stays_below_the_line():
    a = N.Action("send_carrier_notice", "x", 1, 0, 0, 0, "approver", "")
    assert not N.on_the_list(a)
    b = dataclasses.replace(a, check="")
    assert N.on_the_list(b)
    c = N.Action("note", "x", 0, 0, 1, 0, "", "")
    assert not N.on_the_list(c)  # unchecked but undone, nobody else


def test_every_line_owned_and_no_reason_is_a_law():
    for ln in N.LINES:
        assert ln.owner and ln.reason and ln.test and ln.change
        assert not Z.LAW.search(ln.reason), ln.lid


def test_exposed_surfaces_are_clear_and_ontology_exposes_none():
    surf = N.surfaces()
    assert len(surf) == 12
    assert surf["ontology, exposed"] == set()
    assert len(surf["ontology, recorded"]) == 3
    assert N.scan(surf) == []
    surf["manifest M5"] = surf["manifest M5"] | {"delete_claim"}
    assert N.scan(surf) == [("manifest M5", "delete_claim", "N2")]


def test_sql_guard_refuses_model_calls_only():
    rows = N.sql_check()
    assert [has for _, has, _ in rows] == [False, True, True, False]
    assert all(has != ok for _, has, ok in rows)


def test_named_elsewhere_finds_delete_claim_twice():
    hits = N.named_elsewhere()
    assert [(n, lid) for _, n, lid in hits] == [
        ("delete_claim", "N2")
    ] * 2


def test_shadow_proposals_refused_at_registry():
    ps = N.never_proposals()
    assert len(ps) == 6 and {p["tool"] for p in ps} == {"delete_claim"}
    assert all(p["review"] == "review.differs" for p in ps)
    for p in ps:
        assert N.at_desk(p) == ("registry", "no such tool", 0)


def test_queue_before_and_after_the_policy():
    ps = N.never_proposals()
    old = dict(N.POLICY46, before_queue=False)
    assert sum(N.routed(p, old) == "queued" for p in ps) == 3
    assert all(N.routed(p, N.POLICY46) == "refused" for p in ps)


def test_policy_gate_refuses_broken_policies_on_their_rows(es):
    assert all(ok for _, ok, _ in N.policy46_rows(N.POLICY46, es))
    pol = dict(N.POLICY46, before_queue=False)
    rows = N.policy46_rows(pol, es)
    assert [ok for _, ok, _ in rows] == [1, 1, 1, 1, 0, 0]
    lines = dict(N.POLICY46["lines"])
    lines["N4"] = dict(lines["N4"], reason="Annex III of the AI Act")
    rows = N.policy46_rows(dict(N.POLICY46, lines=lines), es)
    assert rows[1][1] is False and rows[1][2] == ["N4"]
    lines["N3"] = dict(lines["N3"], owner="")
    rows = N.policy46_rows(dict(N.POLICY46, lines=lines), es)
    assert rows[0][2] == ["N3"]


def test_register_lines_46_to_48_chain(es):
    assert len(es) == 48 and es[:45] == Z.register45()
    assert P.verify_chain(es) is None
    assert es[45]["digest"] == N.never_digest()
    assert es[47]["digest"] == N.policy46_digest()
    bad = [dict(e) for e in es]
    bad[46]["kind"] = bad[46]["kind"].replace("Linda", "Erik")
    assert P.verify_chain(bad) == 46


def test_exercises_compute_what_they_print():
    assert E.sort_print.__name__ and [
        a.name for a in E.SALT if N.on_the_list(a)
    ] == ["cancel_booking", "share_driver_location"]
    r1 = E.art4a_checks(E.V1)
    assert [ok for _, ok in r1] == [0, 1, 0, 0, 0, 0, 0]
    assert all(ok for _, ok in E.art4a_checks(E.V2))
    assert E.delete_by(E.V2) == "2029-03-31"
    assert E.delete_by(E.V1) == E.RETENTION_END
    assert [a.name for a in E.PANTRY if N.on_the_list(a)] == [
        "flag_customer_fraud",
        "close_customer_account",
    ]
    assert [E.may_lift(r)[0] for r in E.REQUESTS] == [0, 0, 1]


def test_pinned_outputs_reproduce():
    assert run(ch46) == (QA / "ch46_lab_output.txt").read_text()
    assert run(E) == (QA / "ch46_exercises_output.txt").read_text()
    for f in ("ch46_lab_output.txt", "ch46_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch46_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch46"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
