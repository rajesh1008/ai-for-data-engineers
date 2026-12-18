"""Pins every Chapter 13 number quoted in the book. No model is called:
the plan changes, contacts, jobs, replica outage, runs, estimates and
the Harrow & Pike and Saltmarsh cases are seeded fixtures
(orchestrate.py); the scheduling, retry and backoff arithmetic, the
SQLite writes, the backfill planner, the alert diff and the authority
check are real code."""
import random

import pytest

from westbrook_kit import grain as G
from westbrook_kit import orchestrate as O

MSGS, LOADS = G.day()
POS, LINKS = G.orders(LOADS)
CH = O.plan_changes(LOADS, LINKS)
CS = O.order_contacts(LOADS, LINKS, CH)


def test_plan_changes_and_the_0740_move():
    assert len(CH) == 46 and sum(c.cases for c in CH) == 9225
    mv = O.the_move(CH)
    assert (mv.po, mv.src, mv.dst, mv.cases) == ("H-58101", "PF-745",
                                                 "PF-451", 200)
    night = [x for x in O.plan_at(LINKS, CH, 120) if x[0] == mv.po]
    now = [x for x in O.plan_at(LINKS, CH, 555) if x[0] == mv.po]
    assert sum(c for *_, c in night) == sum(c for *_, c in now) == 678
    assert ("H-58101", "PF-745", 261) in now and len(now) == 3


def test_gate_rules_at_0915():
    pend = O.pending_since(CH, 120, "H-58101", 555)
    assert pend == 460
    assert O.gate(120, 555, pend, "age") == "answer"
    assert O.gate(120, 555, pend, "pending") == "decline"
    assert O.gate(550, 555, 552, "pending") == "wait"


@pytest.mark.parametrize("strategy,builds,stale,lag", [
    ("nightly", 1, 29, 749), ("hourly", 24, 2, 62),
    ("on_change", 28, 1, 13)])
def test_three_ways_to_rebuild(strategy, builds, stale, lag):
    a = O.score_day(LOADS, LINKS, CH, CS, strategy)
    assert (a["builds"], a["stale"]) == (builds, stale)
    assert max(v for _, v in O.staleness_curve(LINKS, CH, strategy,
                                               1)) == lag
    g = O.score_day(LOADS, LINKS, CH, CS, strategy, gate=True)
    assert g["stale"] == 0


def test_backoff_is_capped_and_jitter_stays_below_the_cap():
    assert [O.backoff(n) for n in (1, 2, 5, 9)] == [60, 120, 960, 960]
    r = random.Random(1)
    assert all(0 <= O.backoff(n, rng=r) <= min(960, 60 * 2 ** (n - 1))
               for n in range(1, 12) for _ in range(50))


def test_retry_storm_policies():
    got = {p: O.retry_storm(p) for p in ("fixed", "exponential",
                                         "jitter", "pool")}
    assert (got["fixed"]["failed"], got["fixed"]["done"]) == (92, 48)
    assert all(got[p]["failed"] == 0 for p in got if p != "fixed")
    assert got["pool"]["rejected"] == 0
    last = {p: got[p]["last"] for p in got}
    assert last["pool"] < last["jitter"] < last["exponential"]
    assert O.layered_attempts(3, 3, 2) == 48
    assert O.layered_attempts(2, 2, 2, 2, 2) == 243


def test_a_retry_duplicates_an_append_but_not_an_overwrite():
    for mode, rows, dup in (("append", 2084, 812),
                            ("overwrite", 1272, 0)):
        con = O.bridge_db()
        O.write_bridge(con, LINKS, "2026-10-13", "overwrite")
        O.run_with_retries(con, LINKS, "2026-10-14", mode, 812)
        assert O.bridge_rows(con, "2026-10-14") == rows
        assert O.grain_violations(con, "2026-10-14") == dup
        assert O.bridge_rows(con, "2026-10-13") == 1272


def test_failed_overwrite_leaves_the_old_rows():
    con = O.bridge_db()
    O.write_bridge(con, LINKS, "2026-10-14", "overwrite")
    with pytest.raises(O.ReplicaDropped):
        O.write_bridge(con, LINKS[:5], "2026-10-14", "overwrite", 3)
    assert O.bridge_rows(con, "2026-10-14") == 1272


def test_plan_backfill_follows_the_reprocess_behaviours():
    runs = O.ALERT_RUNS
    assert O.plan_backfill(runs, 12, 16, "none") == []
    assert O.plan_backfill(runs, 12, 16, "failed") == [14]
    assert O.plan_backfill(runs, 12, 16, "completed") == [12, 13, 14,
                                                          15, 16]
    assert O.plan_backfill(runs, 1, 19, "failed") == [4, 8, 11, 14, 18]
    assert 20 not in O.plan_backfill(runs, 1, 20, "completed")
    assert O.backfill_hours(list(range(19)), 4) == 7.5


def test_delay_alert_backfill_and_policies():
    d = O.backfill_diff(O.alert_week())
    tot = {k: sum(v[k] for v in d.values()) for k in
           ("both", "only_received", "only_corrected")}
    assert tot == dict(both=440, only_received=71, only_corrected=140)
    assert O.apply_policy(d, "raise")["sent"] == 140
    assert O.apply_policy(d, "withdraw")["cancelled"] == 71
    assert O.apply_policy(d, "report") == dict(sent=0, cancelled=0,
                                               review_rows=211)


def test_the_assistant_cannot_act_on_the_scheduler():
    acts = O.ops_assistant(dict(duplicates=True, missed_days=True,
                                replica_down=True))
    res = [O.authorise(a) for a in acts]
    assert res.count("refused") == 3 and res.count("queued") == 2
    assert O.authorise("mark_success", "Ray Marchant") == "refused"
    assert O.authorise("unknown_tool") == "refused"
    assert O.authorise("propose_backfill", "Kasia Dziedzic") == \
        "run as Kasia Dziedzic"


def test_harrow_and_saltmarsh():
    n = O.harrow_nights()
    assert O.harrow_schedule(n, "clock")["partial"] == 8
    d = O.harrow_schedule(n, "dependency")
    assert (d["by6"], d["partial"]) == (27, 0)
    assert O.harrow_backfill() == [2000] * 7
    assert O.harrow_backfill(mode="append") == [4000] * 7
    assert O.saltmarsh_month() == dict(ran=26, stale_reports=4, held=4)


def test_ch13_outputs_match_pinned(capsys):
    import pathlib
    from westbrook_kit import ch13, ch13_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch13.main()
    lab = capsys.readouterr().out
    ch13_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch13_{name}_output.txt"
        if pinned.exists():
            assert out == pinned.read_text()
    assert "gate rule 'pending': decline" in lab
    assert "dependency by 06:00 27 of 30" in ex
