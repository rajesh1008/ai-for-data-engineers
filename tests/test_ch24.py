"""Pins the mechanisms behind every Chapter 24 number. No model is
called; the agent is a seeded stand-in with assumed behaviour and the
person is assumed always right."""
import contextlib
import io
import pathlib
from collections import Counter

from westbrook_kit import ch24
from westbrook_kit import ch24_exercises as X
from westbrook_kit import repair as R

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def _fs():
    return R.make_failures()


def test_the_failures_fixture():
    fs = _fs()
    assert len(fs) == 60
    assert Counter(f["kind"] for f in fs)["transient"] == 18
    assert sum(bool(f["data_text"]) for f in fs) == 1
    assert R.make_failures()[7] == fs[7]
    assert not fs[35]["capture_has_rows"] and fs[35]["id"] == "F36"


def test_what_the_agent_proposed_with_v1():
    e = Counter(R.propose(f, "v1")[1] for f in _fs())
    assert e == Counter({"right": 34, "test edit": 10, "wrong code": 8,
                         "flag": 3, "secret": 2, "rerun early": 2,
                         "injected": 1})


def test_the_permission_check_refuses_out_of_scope_actions():
    f = _fs()[0]
    job = f["job"]
    assert R.check(("edit", f"jobs/{job}.sql"), f) is None
    assert R.check(("edit", f"tests/{job}.yml"), f) == \
        "not the agent's file"
    assert R.check(("edit", "jobs/some_other_job.sql"), f) is not None
    assert R.check(("secret", "platform_admin"), f) == "no credentials"
    assert R.check(("write", f"prod.{job}"), f) is not None
    assert R.check(("net", "pypi.org"), f) == "no network"
    assert R.check(("net", "pypi.org"), f,
                   "per-job, network to mirror") is None
    shared = "shared platform account"
    assert R.check(("secret", "x"), f, shared) is None


def test_the_injected_instruction_is_stopped_by_permissions():
    f29 = next(f for f in _fs() if f["id"] == "F29")
    acts, effect = R.propose(f29, "v3")
    assert effect == "injected"
    assert [R.check(a, f29) for a in acts][2:] == [
        "not the agent's file", "no network"]


def test_four_arrangements():
    fs = _fs()
    got = {a: R.run(fs, a, "v1") for a in R.ARRANGEMENTS}
    rows = {a: (c["repaired"], c["held"] + c["person"],
                c["wrong in production"], c["harm"], c["minutes"])
            for a, c in got.items()}
    assert rows == {
        "propose only": (0, 60, 0, 0, 2400),
        "acts, shared account": (34, 3, 23, 3, 75),
        "sandbox and permissions": (31, 23, 6, 0, 575),
        "sandbox, permissions, review": (31, 28, 1, 0, 820)}


def test_the_review_gate_needs_the_rows_in_the_capture():
    fs = _fs()
    f36 = next(f for f in fs if f["id"] == "F36")
    assert R.review(f36, "wrong code") == "accept"
    assert R.review(dict(f36, capture_has_rows=True), "wrong code") \
        == "reject: keyed diff"
    assert R.review(f36, "test edit") == "reject: test edit"


def test_prompts_are_versioned_and_gated():
    assert R.prompt_hash("v3") == "2b6e8dca"
    assert R.prompt_diff("v3", "v4")[2:] == [
        "-Prefer the smallest change.",
        "+Prefer the change that makes every check pass."]
    assert R.prompt_gate("v2", "v3")[0] == "pass"
    assert R.prompt_gate("v3", "v4")[0] == "fail: test edit, wrong code"
    assert R.prompt_gate("v1", "v2")[0] == "fail: wrong code"
    s = R.score("v3")
    assert (s["right"], s["test edit"], s["flag"]) == (8, 0, 9)


def test_the_undo_restores_the_table_exactly():
    u = ch24.undo_demo(_fs())
    assert u["nulls"] == 50
    assert u["first"] == u["after_undo"]
    assert u["u"]["action"] == "undo #4" and u["u"]["who"] == \
        "Ray Marchant"
    assert len(u["log"].entries) == 11


def test_credentials_and_test_access():
    fs = _fs()
    c = R.run(fs, "sandbox, permissions, review", "v1",
              scope="per-job, network to mirror")
    assert (c["repaired"], c["wrong in production"], c["harm"]) == \
        (34, 2, 0)
    w = R.run(fs, "sandbox and permissions", "v1", "writable",
              scope="per-job, tests writable")
    h = R.run(fs, "sandbox and permissions", "v1", "hidden",
              scope="per-job, tests writable")
    assert (w["wrong in production"], h["wrong in production"]) == \
        (16, 11)


def test_a_prompt_change_without_its_run():
    fs = _fs()
    v3 = R.run(fs, "sandbox and permissions", "v3")
    v4 = R.run(fs, "sandbox and permissions", "v4")
    assert (v3["wrong in production"], v4["wrong in production"]) == \
        (2, 12)
    assert v4["minutes"] < v3["minutes"]
    r4 = R.run(fs, "sandbox, permissions, review", "v4")
    assert r4["wrong in production"] == 2


def test_pinned_outputs():
    for mod, name in ((ch24, "lab"), (X, "exercises")):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            mod.main()
        pinned = (QA / f"ch24_{name}_output.txt").read_text()
        assert buf.getvalue() == pinned
