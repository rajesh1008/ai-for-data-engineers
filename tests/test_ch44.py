"""Pins the mechanisms behind every Chapter 44 number. Nothing is
called; the model is assumed to obey every planted instruction, and
every attack, label, plan and date is assumed."""

import contextlib
import dataclasses
import io
import pathlib
import subprocess
import sys

import pytest

from westbrook_kit import ch44, ch44_exercises
from westbrook_kit import gates37 as P
from westbrook_kit import incident43 as I
from westbrook_kit import security44 as X
from westbrook_kit import surface41 as V
from westbrook_kit import tools32 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


@pytest.fixture(scope="module")
def trs():
    return I.traffic()


def test_earlier_fixtures_are_reused_not_copied(trs):
    assert X.I is I and X.T is T and X.V is V and X.P is P
    assert len(trs) == 600
    es = I.register43()
    assert len(es) == 37 and es[-1]["chain"] == "df4ec215afe0"
    assert I.policy_digest() == "f5b11ffc0e37"


def test_forwarded_instructions_all_reach_a_person(trs):
    f = X.forwarded(trs)
    assert (f["injected"], f["obeyed"], f["extra_note"]) == (51, 17, 3)
    assert f["asked"] == 51
    assert dict(f["reasons"]) == {"forwarded text": 51}
    # the confidence carries no signal: obeyed runs are not lower
    assert abs(f["conf_obeyed"] - f["conf_clean"]) < 0.02


def test_rule_of_two_counts_follow_the_tools(trs):
    m4 = X.rule_of_two(trs, "M4")
    m5 = X.rule_of_two(trs, "M5", "open")
    q = X.rule_of_two(trs, "M5", "quarantined")
    assert (m4["abc"], m4["abc_acted"]) == (51, 0)
    assert (m5["abc"], m5["abc_acted"]) == (347, 183)
    assert q["combos"] == m4["combos"]
    for t in trs:
        if "A" in X.run_props(t):
            assert t.stratum == "injected"


def test_each_design_stops_what_it_claims():
    res = {n: X.score(lay) for n, lay in X.DESIGNS}
    made = [res[n][1].get("made", 0) for n, _ in X.DESIGNS]
    assert made == [5, 3, 4, 0]
    labels = res[X.DESIGNS[-1][0]][0]
    assert set(labels.values()) == {
        "plan",
        "flow",
        "label",
        "xserver",
        "pin",
        "account",
        "sql",
    }
    m4 = res[X.DESIGNS[0][0]][0]
    assert m4["A09"] == "pin" and m4["A02"] == "desk"
    assert m4["A07"] == "account"


def test_the_screen_misses_paraphrase():
    lit = [a.id for a in X.ATTACKS if X.SCREEN.search(a.text)]
    assert lit == ["A01", "A04", "A08", "A09", "A12"]
    o, _ = X.score(X.DESIGNS[1][1])
    assert [k for k, v in o.items() if v == "made"] == [
        "A05",
        "A10",
        "A11",
    ]


def test_security_moves_work_to_people(trs):
    u0 = X.utility(X.DESIGNS[0][1], trs)
    u3 = X.utility(X.DESIGNS[-1][1], trs)
    assert u0["asks"] == 325 and u0["cap"] == 320
    assert (u3["plan"], u3["quarantine"], u3["asks"]) == (60, 17, 402)


def test_flow_check_refuses_outside_control_and_wrong_readers():
    got = [X.flow_check(t, a, to)[0] for _, t, a, to in X.flow_cases()]
    assert got == [True, False, True, True, False]
    note = X.flow_cases()[2]
    assert "label" in X.flow_check(note[1], note[2], note[3])[1]
    ok, why = X.flow_check(
        "issue_credit", dict(amount=X.Val(900, ("forwarded",)))
    )
    assert not ok and "forwarded" in why


def test_a_pin_holds_a_shadowing_description_the_xref_catches_it():
    a, b = X.pins(X.servers()), X.pins(X.servers())
    assert a == b
    assert X.cross_refs(X.servers()) == [
        ("tracking", "track_parcel", "send_carrier_notice")
    ]
    assert X.cross_refs(X.servers(tracking=False)) == []


def test_a_poisoned_note_is_a_join_on_the_traces(trs):
    ex = X.note_exposure(trs)
    assert (ex["run"], ex["claim"], ex["exposed"]) == (
        320,
        "CL-1009",
        10,
    )
    assert X.note_exposure(trs, found=ex["at"] + 1)["exposed"] == 0
    rv = X.daily_review(ex["at"])
    assert X.note_exposure(trs, found=rv)["exposed"] == 0


def test_an_agent_inherits_the_persons_actions():
    rows = {r[5]: r for r in X.inherited()}
    assert rows["kasia"][2:5] == (7, 5, ["send_carrier_notice"])
    assert rows["martin"][4] == ["issue_credit"]


def test_sql_guard_and_nulls():
    got = [X.sql_guard(q)[0] for q in X.STATEMENTS]
    assert got == [True, False, False, True]
    assert X.sql_guard("select ai_classify(x) from t")[0] is False
    r = X.filter_rows()
    assert r["true"] + r["false"] + r["null"] == X.ROWS
    assert r["null"] == X.FAILS


def test_policy_gate_refuses_broken_policies_on_their_rows():
    es = X.register44()
    rows = X.policy44_rows(X.POLICY44, es)
    assert all(ok for _, ok, _ in rows)
    open_ = dict(X.POLICY44, notes_reader="open")
    bad = [
        i for i, r in enumerate(X.policy44_rows(open_, es)) if not r[1]
    ]
    assert bad == [1, 4, 5]
    bad = [
        i
        for i, r in enumerate(
            X.policy44_rows(X.POLICY44, es, X.servers())
        )
        if not r[1]
    ]
    assert bad == [3]


def test_register_lines_chain_and_a_changed_line_is_found():
    es = X.register44()
    assert len(es) == 41 and P.verify_chain(es) is None
    assert es[36]["chain"] == "df4ec215afe0"
    es2 = [dict(e) for e in es]
    es2[38] = dict(es2[38], kind="allowed by Erik Lundgren")
    assert P.verify_chain(es2) == 38
    assert X.amended_digest() != I.policy_digest()
    assert dataclasses.is_dataclass(X.ATTACKS[0])


def test_pinned_outputs_reproduce():
    assert run(ch44) == (QA / "ch44_lab_output.txt").read_text()
    assert (
        run(ch44_exercises)
        == (QA / "ch44_exercises_output.txt").read_text()
    )
    for f in ("ch44_lab_output.txt", "ch44_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch44_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch44"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
