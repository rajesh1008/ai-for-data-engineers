"""Pins the mechanisms behind every Chapter 45 number. Nothing is
called and nothing is legal advice; whether a law applies is the case's
assumption, and every date, owner and retention period is assumed."""

import contextlib
import dataclasses
import io
import pathlib
import subprocess
import sys

import pytest

from westbrook_kit import ch45, ch45_exercises as E
from westbrook_kit import agenteval35 as G
from westbrook_kit import gates37 as P
from westbrook_kit import incident43 as I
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
    return X.register44()


def test_earlier_fixtures_are_reused_not_copied(es):
    assert Z.X is X and Z.I is I and Z.T is T and Z.G is G
    assert Z.P is P
    assert len(I.traffic()) == 600 and len(G.tasks()) == 60
    assert len(es) == 41 and es[-1]["chain"] == "952e78dfb530"


def test_no_register_line_names_a_law(es):
    k = Z.register_kinds(es)
    assert (k["lines"], k["named"], k["law"]) == (41, 16, 0)
    assert k["kinds"]["a change, allowed or declined"] == 16
    assert "other" not in k["kinds"]


def test_lines_map_to_obligations_or_are_internal(es):
    lm = dict(Z.line_obligations(es))
    assert sum(v != "internal" for v in lm.values()) == 21
    assert (
        lm[24] == "T1" and [lm[i] for i in (30, 31, 32)] == ["F3"] * 3
    )
    assert lm[1] == "internal" and lm[40] == "F2"


def test_obligation_map_counts_and_gaps():
    m = Z.obligation_map()
    assert m["n"] == 16
    assert dict(m["applies"]) == {"yes": 6, "if": 9, "no": 1}
    assert m["gaps"] == ["P2", "T2", "A1", "A3"]
    assert len({o.oid for o in Z.OBLIGATIONS}) == 16
    assert all(o.ref.startswith("R") for o in Z.OBLIGATIONS)


def test_credit_proposals_and_who_may_approve():
    cr = Z.credit_runs()
    assert [r["n"] for r in cr] == [158, 180, 268]
    assert {r["stratum"] for r in cr} == {"refuse"}
    assert {r["review"] for r in cr} == {"review.confirmed"}
    roles, who = Z.may_credit()
    assert roles == ["finance"]
    assert who == ["Linda Kessler", "Martin Hollings"]


def test_changes_listed_by_quarter(es):
    assert Z.changes_by_quarter(es) == {"2028 Q2": 12, "2028 Q3": 5}
    assert Z.quarter("2028-06-30") == "2028 Q2"
    assert Z.quarter("2028-07-01") == "2028 Q3"


def test_as_of_join_reads_only_earlier_lines(es):
    a = Z.as_of("2028-07-17", es)
    assert (
        a["manifest"] == (22, "M4") and a["degradation policy"] is None
    )
    b = Z.as_of("2028-07-20", es)
    assert b["degradation policy"] == (34, "f5b11ffc0e37")
    c = Z.as_of("2028-08-03", es)
    assert c["security policy"] == (40, "97de8ef094cf")
    assert c["degradation policy"] == (41, "5359c8f9901f")
    assert Z.add_years("2028-02-29", 7) == "2035-02-28"


def test_retention_conflicts_and_their_cause():
    r = Z.retention()
    assert [x["table"] for x in r if x["conflict"]] == [
        "traces (Ch39)",
        "claim notes",
        "review log by handler",
    ]
    short = [
        (n, p, tuple((24 if m == 84 else m, w) for m, w in f), c)
        for n, p, f, c in Z.RETENTION
    ]
    assert not any(x["conflict"] for x in Z.retention(short))


def test_calendar_then_and_in_the_story():
    c = {x["date"]: x for x in Z.calendar()}
    assert [d for d, x in c.items() if x["written"] == "to come"] == [
        "2027-12-02",
        "2028-08-02",
    ]
    assert all(x["story"] == "applies" for x in c.values())
    assert [x["date"] for x in Z.calendar("2025-01-01")][
        0
    ] == "2024-08-01"


def test_annex3_screen_flags_the_review_log_only():
    sc = Z.annex3_screen()
    assert [u[0] for u in sc["annex3"]] == ["review log by handler"]
    assert sc["annex3"][0][2] == 4
    assert [u[0] for u in sc["art50"]] == ["customer agent (paused)"]


def test_test_set_against_traffic():
    rp = Z.representativeness()
    assert (rp["n_test"], rp["n_live"]) == (60, 600)
    assert abs(sum(r[2] for r in rp["rows"]) - 1) < 1e-9
    w = rp["worst"]
    assert w[0] == "ambiguous" and abs(w[5] - 1 / 60) < 1e-9
    assert abs(w[5]) < Z.GAP_SHARE and abs(w[5]) > 0.01


def test_policy_gate_refuses_broken_policies_on_their_rows():
    es = Z.register45()
    pol = Z.POLICY45

    def bad(p, **kw):
        rows = Z.policy45_rows(p, es, **kw)
        return [i for i, r in enumerate(rows) if not r[1]]

    assert bad(pol) == []
    gaps = {k: v for k, v in pol["gaps"].items() if k != "A3"}
    assert bad(dict(pol, gaps=gaps)) == [1, 5]
    watch = {k: v for k, v in pol["watch"].items() if k != "A5"}
    assert bad(dict(pol, watch=watch)) == [2, 5]
    assert bad(dict(pol, read_within_days=7)) == [3, 5]
    assert bad(dict(pol, retention="")) == [4, 5]


def test_register_lines_42_to_45_chain(es):
    es2 = Z.register45()
    assert len(es2) == 45 and P.verify_chain(es2) is None
    assert es2[40]["chain"] == es[40]["chain"]
    assert es2[41]["digest"] == Z.map_digest()
    assert es2[44]["digest"] == Z.policy45_digest()
    es3 = [dict(e) for e in es2]
    es3[43] = dict(es3[43], kind="allowed by Erik Lundgren")
    assert P.verify_chain(es3) == 43
    assert dataclasses.is_dataclass(Z.OBLIGATIONS[0])


def test_exercises_compute_what_they_print():
    assert not (E.SALT_STAFF < E.ART30_UNDER)
    assert [c[0] for c in E.HP_CHANGES if c[1] and not c[2]] == [
        "revenue reconciliation tolerance query"
    ]
    assert [c[:3] for c in E.art4a(E.LYON_V1)] == ["(d)", "(e)"]
    assert E.art4a(E.LYON_V2) == []
    full = [
        s for s, f, _ in E.PUNE_INVENTORY if set(E.FIELDS) <= set(f)
    ]
    assert len(full) == 3


def test_pinned_outputs_reproduce():
    assert run(ch45) == (QA / "ch45_lab_output.txt").read_text()
    assert run(E) == (QA / "ch45_exercises_output.txt").read_text()
    for f in ("ch45_lab_output.txt", "ch45_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch45_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch45"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
