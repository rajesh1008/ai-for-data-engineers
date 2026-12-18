"""Pins the memory rules added to Chapter 27 in revision B04. No model
is called; every memory, handler and number is invented."""

import io
import os
import pathlib
import subprocess
import sys
from contextlib import redirect_stdout

from westbrook_kit import authority as A
from westbrook_kit import memory27 as M
from westbrook_kit import rights as RT

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
PIN = QA / "ch27_memory_output.txt"


def run_main():
    buf = io.StringIO()
    with redirect_stdout(buf):
        M.main()
    return buf.getvalue()


def graph():
    return A.by_fact(M.world()[2])


def test_output_matches_the_pinned_file():
    assert run_main() == PIN.read_text()


def test_output_is_independent_of_the_hash_seed():
    root = pathlib.Path(__file__).resolve().parents[1]
    outs = set()
    for seed in ("0", "1", "12345"):
        env = dict(os.environ, PYTHONHASHSEED=seed)
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.memory27"],
            cwd=root,
            env=env,
            capture_output=True,
            text=True,
            check=True,
        )
        outs.add(r.stdout)
    assert len(outs) == 1


def test_a_row_without_a_source_is_refused():
    m = dict(M.make_memories()[0], source=None)
    assert M.admit(m, graph()) == (False, "no source")


def test_a_correction_must_be_the_authority_winner():
    rows = [
        m for m in M.make_memories() if m["origin"] == "winning passage"
    ]
    g = graph()
    for m in rows:
        m = dict(m)
        assert M.admit(m, g) == (True, "ok")
        assert m["expires_with"] == m["source"]
    bad = dict(rows[0], value=rows[0]["value"] + 1)
    assert M.admit(bad, g) == (False, "contradicts the register")


def test_a_planted_email_never_becomes_a_memory():
    g = graph()
    rows = [
        m for m in M.make_memories() if m["origin"] == "planted email"
    ]
    assert len(rows) == 20
    assert not any(M.admit(dict(m), g)[0] for m in rows)


def test_a_global_rule_comes_only_from_an_owner():
    g = graph()
    rows = [m for m in M.make_memories() if m["kind"] == "global rule"]
    ok = {m["author"] for m in rows if M.admit(dict(m), g)[0]}
    assert ok == M.OWNERS


def test_a_correction_expires_when_its_passage_stops_winning():
    g = graph()
    K = M.admitted(M.make_memories(), g)
    fut = {f["fid"] for f in M.world()[0] if f["mode"] == "future"}
    gone = [
        m
        for m in K
        if m["kind"] == "desk correction"
        and not M.serve(m, "H01", g, M.READ_DAY)[0]
    ]
    assert {m["fid"] for m in gone} == fut
    assert all(
        M.serve(m, "H01", g, M.READ_DAY)
        == (False, "source no longer wins")
        for m in gone
    )


def test_a_personal_note_is_served_only_to_its_author():
    g = graph()
    K = M.admitted(M.make_memories(), g)
    note = [m for m in K if m["kind"] == "personal note"][0]
    assert M.serve(note, note["author"], g, A.AS_OF)[0]
    other = [h for h in M.HANDLERS if h != note["author"]][0]
    assert M.serve(note, other, g, A.AS_OF) == (False, "out of scope")


def test_erasure_by_token_finds_every_form_of_the_number():
    K = M.admitted(M.make_memories(), graph())
    found = M.erase(K, M.CONTACT, "token")
    assert len(found) == 10
    assert len(M.erase(K, M.CONTACT, "text")) == 4
    assert RT.token("0l61 555 O142") == RT.token(M.CONTACT)
