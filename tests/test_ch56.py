"""Pins the mechanisms behind every Chapter 56 number. Nothing is
called; no model, network or vendor. All synthetic."""

import contextlib
import io
import pathlib

from westbrook_kit import board55 as B
from westbrook_kit import ch56, ch56_exercises as XE
from westbrook_kit import ontology28 as O
from westbrook_kit import system56 as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_reuses_earlier_chapters():
    assert S.B is B and S.O is O
    assert len(B.register55()) == 75


def test_twelve_components_all_owned():
    assert len(S.COMPONENTS) == 12
    assert S.owners_check() == []


def test_no_orphans_no_bad_edges():
    assert S.orphans() == [] and S.bad_edges() == []


def test_every_component_declares_an_audit_event():
    assert S.unaudited() == []
    assert all(len(v[2]) >= 1 for v in S.COMPONENTS.values())


def test_write_paths_are_the_memory_store_and_the_action_layer():
    assert {t for _s, t in S.write_paths()} >= {
        "memory_store", "action_layer"}
    assert all(ok for *_x, ok in S.audit_coverage())


def test_memory_store_emits_write_read_erase():
    assert S.COMPONENTS["memory_store"][2] == (
        "memory.write", "memory.read", "memory.erase")


def test_action_layer_events_cover_refusal():
    assert "action.refused" in S.COMPONENTS["action_layer"][2]


def test_action_rows_come_from_chapter_28():
    assert [r[0] for r in S.action_rows()] == [a.name for a in O.ACTIONS]


def test_replay_chain_verifies_and_detects_tamper():
    log = S.replay()
    assert len(log) == 5 and S.verify(log)
    log[2] = dict(log[2], what="altered")
    assert not S.verify(log)


def test_unowned_unaudited_store_refuses_its_steps():
    cs = dict(S.COMPONENTS, memory_store=("agent", "", ()))
    assert S.owners_check(cs) == ["memory_store"]
    refused = [e["seq"] for e in S.replay(components=cs) if "refused" in e]
    assert refused == [2, 3]


def test_orphan_is_found():
    cs = dict(S.COMPONENTS, shadow=("agent", "x", ("a",)))
    assert S.orphans(cs) == ["shadow"]


def test_bad_edge_is_found():
    assert S.bad_edges(edges=S.EDGES + (("a", "b"),)) == [("a", "b")]


def test_mermaid_names_every_component_and_edge():
    m = S.mermaid()
    assert all(c in m for c in S.COMPONENTS)
    assert m.count("-->") == len(S.EDGES)


def test_register_extends_55_by_one_line():
    es = S.register56()
    assert len(es) == 76 and es[-1]["gate"] == 56
    assert es[:75] == B.register55()


def test_lab_and_exercises_match_pins():
    for mod, name in ((ch56, "ch56_lab"), (XE, "ch56_exercises")):
        assert run(mod) == (QA / f"{name}_output.txt").read_text()
