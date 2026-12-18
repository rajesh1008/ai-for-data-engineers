"""Pins the mechanisms behind every Chapter 43 number. Nothing is
called; the traffic is synthetic, and every time, rate, budget and
capacity is assumed."""

import contextlib
import dataclasses
import io
import pathlib
import subprocess
import sys

import pytest

from westbrook_kit import ch43, ch43_exercises
from westbrook_kit import cost42 as C
from westbrook_kit import gates37 as P
from westbrook_kit import incident43 as I
from westbrook_kit import release40 as R
from westbrook_kit import shadow38 as S
from westbrook_kit import surface41 as V
from westbrook_kit import trace39 as T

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
    assert I.R is R and I.V is V and I.T is T and I.C is C
    assert I.S is S and I.P is P
    assert len(trs) == 600
    assert trs[0].day.isoformat() == "2028-07-10"
    assert trs[-1].day.isoformat() == "2028-08-04"
    es = C.register42()
    assert len(es) == 29 and es[-1]["chain"] == "e5ce3b34bb78"


def test_only_reads_inside_the_window_are_exposed(trs):
    a, b = I.ab(I.STALL), I.ab(I.FRESH)
    assert I.work_minutes(a, b) == 598
    assert I.work_minutes(b, a) == 0
    ex = I.blast(trs)
    exp = [t for t in trs if ex[t.n]["exposed"]]
    assert len(exp) == 23
    for t in exp:
        assert any(a <= m < b for _, m, _ in I.reads(t))
        assert t.day in (I.DAY, I.NEXT)
    sp = [t for t in exp if ex[t.n]["spoiled"]]
    assert [t.n for t in sp] == [76, 77, 92, 94, 99, 100]
    assert all(ex[t.n]["changed"] for t in sp)
    assert all(t.stratum in I.STATUS_STRATA for t in sp)
    assert not any(ex[t.n]["exposed"] for t in trs if not I.reads(t))


def test_a_shorter_window_exposes_fewer_runs(trs):
    full = len(I.exposed_runs(trs))
    early = len(I.exposed_runs(trs, fresh=I.REPORT))
    none = len(I.exposed_runs(trs, fresh=I.STALL))
    assert none == 0 < early < full


def test_only_the_freshness_probe_fires_on_the_day(trs):
    rows = {r["name"]: r for r in I.detectors(trs)}
    assert rows["nightly load check (rows > 0)"]["at"] is None
    assert rows["connector process is up"]["at"] is None
    p = rows["freshness probe (newest event)"]
    assert I.stamp(p["at"]) == "Wed 12 Jul 11:10" and p["lag"] == 18
    assert p["exposed"] == 1 and p["spoiled"] == 0
    h = rows["a handler's report"]
    assert (h["exposed"], h["spoiled"]) == (19, 4)
    assert rows["afternoon shadow reading"]["at"] > h["at"]
    assert I.probe_fires(budget=30) - I.probe_fires() == 15


def test_degradation_removes_wrong_writes_and_moves_work(trs):
    b = {n: I.world_bill(w, trs) for n, w in I.worlds().items()}
    hap = b["as it happened"]
    assert (hap["wrong"], hap["stale_asks"]) == (2, 2)
    for n in ("probe, stale-aware", "probe, hold all", "probe, off"):
        assert b[n]["wrong"] == b[n]["stale_asks"] == 0
    sa, ha = b["probe, stale-aware"], b["probe, hold all"]
    assert hap["asks"] < sa["asks"] < ha["asks"]
    assert b["probe, off"]["minutes"] > 2 * ha["minutes"]
    assert sum(len(I.reads(t)) > 0 for t in trs) == 423


def test_read_only_sends_more_asks_than_the_desk_can_take(trs):
    q = I.read_only_queue(trs)
    assert [(n, all_) for _, n, all_, _ in q] == [(16, 30), (19, 30)]
    assert all(all_ > cap for _, _, all_, cap in q)
    assert I.CAP_DAY == 2 * V.REVIEW_CAP == 16


def test_a_quiet_catalogue_edit_is_found_by_the_cadence(trs):
    r = I.suspect_catalogue(trs)
    assert r["differs"] == [] and r["differs_after"] == ["shadow"]
    assert I.hhmm(r["found"]) == "14:00"
    assert (r["acted_unrecorded"], r["turned"]) == (1, 3)
    acted = [
        I.suspect_catalogue(trs, every=e)["acted_unrecorded"]
        for e in (15, 60, 240, 1440)
    ]
    assert acted == sorted(acted) == [0, 1, 4, 4]


def test_recovery_replays_the_exposed_runs_as_one_burst(trs):
    r = I.recovery(trs)
    assert (r["exposed"], r["naive"]) == (23, 60)
    assert round(r["replay_usd"], 4) == 0.3032
    assert r["wh_burst"][1] == 1 and r["wh_spread"][1] == 23
    assert r["wh_burst"][0] < r["wh_spread"][0]


def test_an_unlabelled_incident_fails_the_weekly_reading(trs):
    lim = S.EXIT_THRESHOLDS["weekly_acted_wrong_share_max"]
    w, n = I.week_reading(trs)
    assert (w, n) == (4, 69) and w / n > lim
    w, n = I.week_reading(trs, drop=True)
    assert (w, n) == (1, 59) and w / n <= lim


def test_only_allowed_people_lift_a_level():
    got = [ok for _, _, ok in I.lifts()]
    assert got == [False, False, True, True]
    assert I.may_lift(("automatic", ""))
    assert not I.may_lift(("Ray Marchant", ""))


def test_each_broken_policy_is_refused_on_its_row():
    es = I.register43()
    assert all(r[1] for r in I.policy_rows(I.POLICY, es))
    refused = {1: I.WRITES, 2: I.WRITES[1:], 3: I.WRITES}
    rows = I.policy_rows(I.POLICY, es, refused=refused)
    assert [i + 1 for i, r in enumerate(rows) if not r[1]] == [2, 5]
    rows = I.policy_rows(
        I.POLICY, es, reads=dict(I.READS, get_policy="policy_terms")
    )
    assert [i + 1 for i, r in enumerate(rows) if not r[1]] == [3]
    pol = (I.POLICY[0][:5] + (("Ray Marchant", ""),),) + I.POLICY[1:]
    rows = I.policy_rows(pol, es)
    assert [i + 1 for i, r in enumerate(rows) if not r[1]] == [4, 5]
    rows = I.policy_rows(I.POLICY, es[:33])
    assert [i + 1 for i, r in enumerate(rows) if not r[1]] == [5]


def test_register_lines_chain_and_a_changed_line_is_found():
    es = I.register43()
    assert len(es) == 37 and P.verify_chain(es) is None
    assert [e["gate"] for e in es[29:]] == [43] * 8
    assert es[33]["digest"] == I.policy_digest()
    assert all(C.card_digest() in e["kind"] for e in es[34:])
    bad = [dict(e) for e in es]
    bad[31] = dict(bad[31], kind=bad[31]["kind"].replace("23", "13"))
    assert P.verify_chain(bad) == 31


def test_the_policy_digest_moves_with_any_line():
    d = I.policy_digest()
    assert d == "f5b11ffc0e37"
    pol = list(I.POLICY)
    pol[0] = pol[0][:1] + (2,) + pol[0][2:]
    assert I.policy_digest(tuple(pol)) != d
    assert dataclasses.is_dataclass(I.traffic()[0])


def test_pinned_outputs_reproduce():
    assert run(ch43) == (QA / "ch43_lab_output.txt").read_text()
    assert (
        run(ch43_exercises)
        == (QA / "ch43_exercises_output.txt").read_text()
    )
    for f in ("ch43_lab_output.txt", "ch43_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch43_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch43"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
