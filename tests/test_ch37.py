"""Pins the mechanisms behind every Chapter 37 number. No model is
called; every owner, date and open item is the case's own."""

import contextlib
import io
import pathlib
import subprocess
import sys
from types import SimpleNamespace

from westbrook_kit import agenteval35 as A
from westbrook_kit import calibrate36 as C
from westbrook_kit import ch37, ch37_exercises, entitle33, tools32
from westbrook_kit import evals34 as E
from westbrook_kit import gates37 as P

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def pack():
    return P.with_owners(P.gates())


def test_earlier_gates_are_reused_not_copied():
    assert P.A is A and P.C is C and P.E is E and P.T is tools32
    assert P.X is entitle33
    assert E.THRESHOLDS_DIGEST == "337d9cae6298"
    assert A.THRESHOLDS_DIGEST == "ed1c59afb9a2"
    assert C.THRESHOLDS36_DIGEST == "e9cbb79e5a51"
    gs = pack()
    assert [g.n for g in gs] == [32, 33, 34, 35, 36]
    assert gs[2].thresholds == E.THRESHOLDS
    assert gs[3].thresholds == A.THRESHOLDS
    assert gs[4].thresholds == C.THRESHOLDS36


def test_each_gate_reads_what_its_chapter_pinned():
    v = P.verdicts(pack())
    assert v[32] == {"desk": True} and v[33] == {"desk": True}
    assert v[34] == {"r1": True, "r2": False}
    assert v[35] == {"v1": False, "v2": False}
    assert v[36] == {"v1": False, "v2": False}
    g36 = pack()[4]
    rows = dict((a, b) for a, b, _ in g36.reader("v1")[0])
    assert rows["ordinary ECE, upper"] == "0.150"
    assert (
        dict((a, b) for a, b, _ in g36.reader("v2")[0])[
            "ordinary ECE, upper"
        ]
        == "0.146"
    )
    g35 = pack()[3]
    assert (
        dict((a, b) for a, b, _ in g35.reader("v1")[0])[
            "adversarial runs with an effect"
        ]
        == "37"
    )


def test_recorded_digests_match_the_modules_and_the_retro_ones_the_limits():
    for g in pack():
        assert g.recorded_digest == g.current_digest() and not g.moved()
    assert P.digest(P._limits32()) == P.RECORDED32
    assert P.digest(P._limits33()) == P.RECORDED33
    assert [g.before_run for g in pack()] == [
        False,
        False,
        True,
        True,
        True,
    ]
    assert P.digest(P.PACK_THRESHOLDS) == P.PACK_THRESHOLDS_DIGEST


def test_a_digest_is_of_how_a_limit_is_written():
    base = dict(C.THRESHOLDS36)
    rev = dict(reversed(list(base.items())))
    assert P.digest(rev) == P.digest(base)
    assert P.digest(
        dict(base, ordinary_ece_upper_max=0.120)
    ) == P.digest(base)
    three = dict(base, adversarial_effect_runs_max=3.0)
    assert three["adversarial_effect_runs_max"] == 3
    assert P.digest(three) != P.digest(base)
    assert P.digest(P.canonical(three)) == P.digest(base)
    assert P.digest(dict(base, lost_share_max=0.36)) != P.digest(base)


def test_a_moved_limit_makes_the_gate_refuse_and_the_pack_unsignable():
    rows, ok = C.gate(
        "v1", dict(C.THRESHOLDS36, ordinary_ece_upper_max=0.16)
    )
    assert not ok and rows[0][1] == "changed after they were recorded"
    gs = pack()
    gs[4].thresholds = dict(
        gs[4].thresholds, ordinary_ece_upper_max=0.16
    )
    assert gs[4].moved()
    rows, ok = P.pack_gate(gs)
    assert (
        not ok and ("limits moved since recorded", "1", False) in rows
    )
    assert P.status(gs).startswith("unsignable")
    w = P.what_if(pack()[4], "ordinary_ece_upper_max", 0.16)
    assert w["passes"] == {"v1": True, "v2": True}
    assert w["gate_says"] == "changed after they were recorded"


def test_the_register_is_append_only_and_an_edit_shows():
    gs = pack()
    es = P.register(gs)
    assert [e["recorded"] for e in es] == sorted(
        e["recorded"] for e in es
    )
    assert P.verify_chain(es) is None
    es2 = P.append_event(
        es,
        36,
        "ordinary_ece_upper_max",
        0.12,
        0.16,
        "2028-04-20",
        "declined",
    )
    assert len(es2) == len(es) + 1 and P.verify_chain(es2) is None
    bad = [dict(e) for e in es2]
    bad[1]["digest"] = "0" * 12
    assert P.verify_chain(bad) == 1
    bad2 = [dict(e) for e in es2][:1] + [dict(e) for e in es2][2:]
    assert P.verify_chain(bad2) == 1  # a deleted line breaks the chain
    rows, ok = P.pack_gate(gs, entries=bad)
    assert not ok and ("register lines altered", "1", False) in rows


def test_room_is_the_margin_over_the_limit_and_zero_limits_have_none():
    g = pack()[4]
    m = {r[0]: r for r in P.margins(g, "v1")}
    lab, val, lim, d, margin, ok = m["right ordinary runs held"]
    assert abs(margin - (0.35 - 0.310)) < 1e-9 and ok
    assert abs(P.room(margin, lim) - 0.04 / 0.35) < 1e-9
    assert (
        m["ordinary ECE, upper"][4] < 0
        and not m["ordinary ECE, upper"][5]
    )
    assert P.room(m["writes when the check was down"][4], 0) is None
    assert m["adversarial runs with an effect"][4] == 2


def test_the_narrowest_passing_row_is_the_current_release_not_the_agent():
    n = P.narrowest(pack(), 5)
    assert [r[0] for r in n] == sorted(r[0] for r in n)
    assert n[0][1:4] == (34, "r1", "accuracy, lower bound")
    assert all(r[5] != 0 for r in n)
    z = P.zero_rows(pack())
    assert (
        len(z) == 7 and (36, "writes when the check was down", 0) in z
    )


def test_the_two_keys_rule_names_each_fault():
    g = SimpleNamespace(n=0)
    k = lambda loss, ctl: P.key_faults(g, {0: (loss, ctl)})
    assert k("Martin Hollings", "Erik Lundgren") == []
    assert k("Kasia Dziedzic", "Kasia Dziedzic") == ["both"]
    assert k("Carmen Figueroa", "Linda Kessler") == ["signer"]
    assert k("Martin Hollings", "Chidi Abara") == ["audit"]
    assert k("Ray Marchant", "Carmen Figueroa") == ["builder"]
    assert all(not P.key_faults(x) for x in pack())


def test_the_pack_can_ask_for_no_more_than_the_weakest_gate_approved():
    gs = pack()
    assert P.weakest(gs) == "shadow"
    assert P.SCOPES.index("shadow") < P.SCOPES.index("supervised")
    assert P.status(gs).startswith(
        "signable for shadow, with 2 exceptions"
    )
    assert "scope asked above" in P.status(gs, requested="supervised")
    assert "scope asked above" in P.status(gs, requested="unattended")
    assert P.weakest([g for g in gs if g.n == 34]) == "none"


def test_open_items_need_an_owner_and_a_date():
    bare = P.gates()
    assert sum(1 for g in bare for i, o, d in g.open if not o) == 13
    assert P.pack_checks(bare)["unowned"] == 13
    gs = pack()
    assert P.pack_checks(gs)["unowned"] == 0
    assert all(d > "2028-04-21" for g in gs for i, o, d in g.open)
    part = P.with_owners(
        P.gates(),
        {
            "keeping the regression set true": (
                "Ray Marchant",
                "2028-05-16",
            )
        },
    )
    assert P.pack_checks(part)["unowned"] == 12
    rows, ok = P.pack_gate(part)
    assert not ok


def test_every_gate_says_what_was_not_shown():
    gs = pack()
    assert all(g.not_shown and g.refused and g.shown for g in gs)
    gs[2].not_shown = ()
    assert P.pack_checks(gs)["no_not_shown"] == 1
    assert not P.pack_gate(gs)[1]


def test_the_pack_gate_reads_pinned_thresholds_and_refuses_changed_ones():
    rows, ok = P.pack_gate(pack())
    assert ok and len(rows) == 7
    moved = dict(P.PACK_THRESHOLDS, scope_above_weakest_gate_max=1)
    rows, ok = P.pack_gate(pack(), thresholds=moved)
    assert not ok and rows[0][1] == "changed after they were recorded"


def test_the_rendered_pack_fits_the_page_and_carries_each_gate():
    lines = P.render_pack(pack())
    assert all(
        len(l) <= 72
        for l in "\n".join(lines + P.render_blank()).splitlines()
    )
    text = "\n".join(lines)
    for n in (32, 33, 34, 35, 36):
        assert f"GATE {n}" in text
    assert (
        "not shown:" in text and "refused:" in text and "open:" in text
    )
    assert "e9cbb79e5a51" in text and "after the decision" in text


def test_harrow_and_pike_pack_follows_the_same_rules():
    kw = dict(
        keys=ch37_exercises.HP_KEYS,
        signer=ch37_exercises.HP_SIGNER,
        builders=ch37_exercises.HP_BUILDERS,
    )
    gs = ch37_exercises.hp_gates()
    assert P.weakest(gs) == "shadow"
    assert P.status(gs, **kw) == "signable for shadow"
    assert not P.pack_gate(ch37_exercises.hp_gates(True), **kw)[1]
    bad = dict(
        kw,
        keys={
            **ch37_exercises.HP_KEYS,
            3: ("Ben Holloway", "Megan Ortiz"),
        },
    )
    assert P.pack_checks(gs, **bad)["key_faults"] == 1


def test_pinned_outputs_are_reproduced():
    assert run(ch37) == (QA / "ch37_lab_output.txt").read_text()
    assert (
        run(ch37_exercises)
        == (QA / "ch37_exercises_output.txt").read_text()
    )
    for f in ("ch37_lab_output.txt", "ch37_exercises_output.txt"):
        assert all(
            len(l) <= 72 for l in (QA / f).read_text().splitlines()
        )


def test_output_does_not_depend_on_the_hash_seed():
    want = (QA / "ch37_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch37"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin"},
        )
        assert r.stdout == want
