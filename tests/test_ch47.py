"""Pins the mechanisms behind every Chapter 47 number. Nothing is
called and no real vendor is scored; the offer, the placement, the
efforts, the suppliers and the exercise companies are assumed
(configs/ch47.yaml)."""

import contextlib
import io
import pathlib
import subprocess
import sys

import pytest

from westbrook_kit import ch47, ch47_exercises as E
from westbrook_kit import evals34 as V
from westbrook_kit import exit47 as X
from westbrook_kit import gates37 as P
from westbrook_kit import incident43 as I
from westbrook_kit import never46 as N
from westbrook_kit import ontology28 as O
from westbrook_kit import sqlgov as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


@pytest.fixture(scope="module")
def es():
    return X.register47()


def test_earlier_fixtures_are_reused_not_copied():
    assert X.N is N and X.O is O and X.S is S and X.V is V
    assert X.I is I and X.P is P
    assert len(N.register46()) == 48  # Chapter 46's register unchanged
    assert N.register46()[-1]["chain"] == "745d09277d20"


def test_holdings_are_counted_from_the_fixtures():
    h = X.holdings()
    assert h["definitions"] == 18 and h["criteria"] == 12
    assert h["kinds"] == dict(object=6, link=5, action=3, metric=4)
    assert (h["lines"], h["tools"], h["traces"]) == (7, 8, 600)
    assert (h["golden"], h["golden_digest"]) == (300, "407a87c0ec2b")


def test_every_line_runs_in_a_westbrook_component():
    for ln in N.LINES:
        comps = X.enforced_by(ln)
        assert comps and set(comps) <= set(X.COMPONENTS)
    assert X.enforced_by(N.LINES[-1]) == ("SQL guard",)
    assert [len(X.lines_held(o)) for o in X.OPTIONS] == [7, 0, 7]


def test_definitions_survive_unless_kept_in_an_extension():
    assert X.t_definitions("build")["kept"] == 18
    assert X.t_definitions("contracts")["lost"] == []
    d = X.t_definitions("buy")
    assert (d["kept"], d["criteria"], d["owners"]) == (11, 12, 7)
    assert set(d["lost"]) == {a.name for a in O.ACTIONS} | set(
        S.METRICS
    )


def test_extension_block_is_dropped_by_a_neutral_reader():
    d = dict(kind="metric", name="x", sql="1", owner="o")
    doc = X.export_definition(d, "buy")
    assert doc["nonportable_extensions"] == {"owner": "o"}
    assert X.import_definition(doc) == dict(
        kind="metric", name="x", sql="1"
    )
    assert X.import_definition(X.export_definition(d, "contracts")) == d


def test_offer_catalogue_matches_three_lines_and_manifest_clears_it():
    hits = X.t_lines("buy")["hits"]
    assert [(n, lid) for _, n, lid in hits] == [
        ("bulk_delete", "N2"),
        ("run_python", "N6"),
        ("share_with_workspace", "N1"),
    ]
    assert X.t_lines("buy")["ontology_exposed"] == [
        a.name for a in O.ACTIONS
    ]
    c = X.t_lines("contracts")
    assert c["hits"] == [] and c["exposed"] == 5
    assert X.t_lines("build")["hits"] == []


def test_review_history_survives_only_where_westbrook_holds_logs():
    assert X.t_logs("buy")["reviewed"] == 0
    lg = X.t_logs("contracts")
    assert lg["asks"] == lg["reviewed"] == 325 and lg["chain"] is None


def test_cutover_carries_waiting_asks_only_when_held():
    ws = X.in_flight()
    assert [t.n for t in ws] == [598, 599]
    assert X.t_cutover("contracts")["lost"] == 0
    b = X.t_cutover("buy")
    assert (b["carried"], b["lost"], b["asked_twice"]) == (0, 2, 2)


def test_exit_cost_follows_from_the_counts():
    totals = [X.exit_cost(X.exit_test(o))[1] for o in X.OPTIONS]
    assert totals == [10.0, 54.5, 10.0]
    assert X.exit_cost(X.exit_test("buy"))[2] == 325
    assert [len(X.RUNS[o]) for o in X.OPTIONS] == [9, 2, 8]


def test_merger_changes_who_not_whether():
    assert X.concentration() == ("Warehouse W", 2, 10)
    assert X.concentration(merger=X.MERGER) == ("Supplier PQ", 3, 10)
    assert len(X.open_exits()) == 7
    assert len(X.open_exits(X.layers_for("buy"))) == 4
    assert X.concentration(X.layers_for("buy"))[:2] == ("Vendor V", 4)


def test_protocol_drift_flags_four_of_five_features():
    rows = X.protocol_drift()
    assert sum(s != "unchanged" for _, s in rows) == 4
    assert dict(rows)["tools"] == "unchanged"


def test_gate_passes_contracts_and_refuses_the_offer(es):
    assert all(ok for _, ok, _ in X.policy47_rows("contracts", es))
    assert not any(ok for _, ok, _ in X.policy47_rows("buy", es))


def test_register_lines_49_to_51_chain(es):
    assert len(es) == 51 and es[:48] == N.register46()
    assert P.verify_chain(es) is None
    assert es[48]["digest"] == X.exit_digest(X.exit_test("contracts"))
    assert es[50]["digest"] == X.policy47_digest()
    assert es[-1]["chain"] == "2d03a7cf9e05"
    bad = [dict(e) for e in es]
    bad[49]["kind"] = bad[49]["kind"].replace("Martin", "Erik")
    assert P.verify_chain(bad) == 49
    assert X.next_retest() == "2029-02-28"


def test_exercises_compute_what_they_print():
    assert (
        len(E.salt(False)["lost"]) == 5 and E.salt(False)["days"] == 6.0
    )
    assert E.salt(True)["days"] == 2.0
    assert E.hp_export() == list(E.HP_EXT_ONLY)
    assert X.concentration(E.KESTREL, E.KESTREL_MERGER)[1] == 3
    got = [E.handover(r).split(":")[0] for r in E.FLIGHT]
    assert got == [
        "carried",
        "new decision",
        "held",
        "closed",
        "held",
        "carried",
    ]


def test_pinned_outputs_reproduce():
    assert run(ch47) == (QA / "ch47_lab_output.txt").read_text()
    assert run(E) == (QA / "ch47_exercises_output.txt").read_text()
    for f in ("ch47_lab_output.txt", "ch47_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch47_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch47"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
