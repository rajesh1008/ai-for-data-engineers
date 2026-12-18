"""Pins the mechanisms behind every Chapter 42 number. Nothing is
billed and no model or warehouse is called; the traffic is synthetic,
and every price, multiplier, scale and limit is assumed."""

import contextlib
import io
import pathlib
import subprocess
import sys

import pytest

from westbrook_kit import ch42, ch42_exercises
from westbrook_kit import cost42 as C
from westbrook_kit import deterministic as D
from westbrook_kit import gates37 as P
from westbrook_kit import pods as K
from westbrook_kit import release40 as R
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
    return C.traffic()


@pytest.fixture(scope="module")
def st():
    return C.strategies()


def test_earlier_fixtures_are_reused_not_copied(trs):
    assert C.R is R and C.V is V and C.T is T and C.D is D
    assert C.K is K and C.P is P
    assert len(trs) == 600 and trs[0].tokens_in > 0
    es = V.register41()
    assert len(es) == 24 and es[-1]["chain"] == "5c3952fef7b0"


def test_the_meter_prices_twenty_days_at_chapter_39s_card(trs):
    tot = sum(C.run_usd(t) for t in trs)
    assert round(tot, 2) == 7.11
    assert round(tot / 600, 4) == 0.0119
    ts, ds = C.split(trs)
    assert round(ts, 3) == 0.117 and round(ds, 3) == 0.398
    led = C.ledger(trs)
    assert led["compound"]["usd"] > led["refuse"]["usd"]
    assert sum(v["runs"] for v in led.values()) == 600


def test_nothing_is_cached_when_the_prefix_is_under_the_minimum(trs):
    for ttl in (None, 5, 60):
        r = C.cache_study(trs, 0, ttl, 512)
        assert r["eligible"] == r["hits"] == r["writes"] == 0
        assert round(r["usd"], 2) == 7.11


def test_a_longer_prompt_costs_more_unless_it_is_cached(trs):
    base = C.cache_study(trs)["usd"]
    v8 = C.cache_study(trs, C.V8_ADD)["usd"]
    short = C.cache_study(trs, C.V8_ADD, 5, 1024)
    long_ = C.cache_study(trs, C.V8_ADD, 60, 1024)
    assert round(v8 / base - 1, 2) == 0.87
    assert (short["hits"], short["writes"]) == (1700, 600)
    assert (long_["hits"], long_["writes"]) == (2280, 20)
    assert short["usd"] < v8 and long_["usd"] < base
    assert C.cache_study(trs, C.V8_ADD, 60, 2048)["usd"] == v8


def test_a_cache_entry_expires_and_a_write_costs_more():
    assert round(C.reads_to_repay(5), 2) == 0.28
    assert round(C.reads_to_repay(60), 2) == 1.11
    assert C.prefix_multiplier([0, 4], 5) == (1.25 + 0.1) / 2
    assert C.prefix_multiplier([0, 6], 5) == 1.25
    assert C.prefix_multiplier([0, 240, 480], 60) == 2.0
    assert C.prefix_multiplier([0, 6], None) == 1.0
    assert C.prefix_multiplier([0, 6], 5, prefix=500) == 1.0


def test_bytes_billed_follow_columns_pruning_and_a_floor():
    w = C.widths()
    b = {s[0]: C.bytes_billed(s, w) for s in C.SHAPES}
    assert (
        b["notes of a load, SELECT * LIMIT 10"]
        == b["notes of a load, SELECT *"]
    )
    assert b["notes of a load, id and kind, clustered"] == C.MIN_BILLED
    part = b["scorecard, fortnight, partitioned"]
    whole = b["scorecard, fortnight, not partitioned"]
    assert round(part / whole, 2) == round(C.window_share(), 2) == 0.15
    assert C.mix_bytes(C.FOUND, w) > 20 * C.mix_bytes(C.FIXED, w)
    assert C.lookups_a_day() == 27


def test_a_per_second_warehouse_bills_a_minute_each_time_it_wakes():
    one, wakes, secs = C.warehouse_usd([480])
    assert wakes == 1 and secs == C.QUERY_S + C.SUSPEND_S
    many, wakes, _ = C.warehouse_usd([480 + 16 * i for i in range(10)])
    assert wakes == 10 and round(many / one, 6) == 10
    burst, wakes, _ = C.warehouse_usd(
        [480 + 0.1 * i for i in range(10)]
    )
    assert wakes == 1 and burst < many / 5
    assert C.warehouse_usd([0])[0] == pytest.approx(
        64 / 3600 * C.WH_CREDITS_HR * C.CREDIT_USD
    )


def test_field_bill_reproduces_chapter_23s_cost(st):
    for k, r in st.items():
        assert round(C.field_bill(r)["usd"], 2) == r["usd"], k
    r = st["rules, model, validators"]
    b = C.field_bill(r)
    assert b["per_call"] == pytest.approx(0.003)
    assert b["per_field"] < b["per_accepted"] < b["per_correct"] + 1e-4
    assert round(b["person"] + b["model"], 2) == 9.45
    assert b["person"] > 7 * b["model"]


def test_the_cheapest_strategy_depends_on_what_a_wrong_field_costs(st):
    a, p = st["rules, model, validators"], st["rules, then a person"]
    be = (C.field_bill(p)["usd"] - C.field_bill(a)["usd"]) / (
        a["wrong"] - p["wrong"]
    )
    assert round(be, 2) == 3.17
    lo = C.field_bill(a, err=2.5)["all_in"]
    assert lo < C.field_bill(p, err=2.5)["all_in"]
    assert (
        C.field_bill(a, err=4.0)["all_in"]
        > C.field_bill(p, err=4.0)["all_in"]
    )
    never = st["rules that never abstain"]
    assert C.field_bill(never)["per_correct"] < 0.0015
    assert C.field_bill(never)["all_in"] > 0.09


def test_cards_and_batch_change_only_the_model_part(st):
    r = st["rules, model, validators"]
    m = C.field_bill(r)
    top = C.field_bill(r, "top tier")
    small = C.field_bill(r, "small tier", True)
    assert round(top["model"] / m["model"], 6) == 4.0
    assert C.field_bill(r, batch=True)["model"] == pytest.approx(
        m["model"] / 2
    )
    assert small["person"] == m["person"]
    assert (m["model"] - small["model"]) / C.ERROR_USD < 1


def test_a_claim_costs_people_not_tokens(trs):
    rows = [C.claim_usd(t) for t in trs]
    tot = sum(r["total"] for r in rows) / 600
    assert round(C.manual_usd(), 2) == 6.28
    assert round(tot, 2) == 2.64
    assert sum(r["tokens"] for r in rows) / 600 / tot < 0.005
    assert round(C.break_even_wrong_share(trs), 3) == 0.599
    assert sum(not t.good for t in trs) == 81


def test_a_migration_is_a_dollar_and_a_few_hours(trs):
    e = C.re_embed()
    assert e["tokens"] == 9_120_000 and round(e["hours"], 2) == 4.56
    assert round(e["usd"], 2) == 0.91
    assert C.re_embed(batch=True)["usd"] == pytest.approx(e["usd"] / 2)
    assert C.replay_usd(trs) == pytest.approx(
        1.2 * C.replay_usd(trs, "claims-model-a@2028-02")
    )
    assert V.days_left("claims-model-a@2028-02", "2028-06-26") == 188


def test_the_time_is_in_the_model_calls(trs):
    a = C.latency(trs)
    assert (
        a["p95"] == 9070
        and a["p95"] < R.M2["limits"]["p95_ms_max"] == 14000
    )
    assert a["chat"] / a["mean"] > 0.85
    b = C.latency(R.release_stream()[1])
    assert b["p95"] == 11103
    assert C.concurrency(trs) < 0.01


def test_the_gate_refuses_each_world_on_the_row_written_for_it(st):
    es = C.register42()

    def bad(**kw):
        rows = C.gate_rows(C.COST_CARD, C.world(strat=st, **kw), es)
        return [i + 1 for i, r in enumerate(rows) if not r[1]]

    assert bad() == []
    assert bad(add=C.V8_ADD) == [2]
    assert bad(add=C.V8_ADD, ttl=60) == []
    assert bad(mix=C.FOUND) == [3, 5]
    assert bad(model="claims-model-c@2028-09") == [1]
    assert bad(strategy="model, no validators") == [4]
    assert bad(strategy="rules that never abstain") == [4]


def test_an_unrecorded_edit_to_the_card_is_refused_by_row_six(st):
    es = C.register42()
    w = C.world(strat=st)
    edited = dict(C.COST_CARD, scan_gib_day_max=8.0)
    rows = C.gate_rows(edited, w, es)
    assert [i + 1 for i, r in enumerate(rows) if not r[1]] == [6]
    assert C.card_digest(edited) != C.card_digest()
    early = [e for e in es if e["gate"] == C.GATE][:3]
    assert not C.gate_rows(C.COST_CARD, w, es[:24] + early)[5][1]


def test_register_lines_chain_and_a_changed_line_is_found():
    es = C.register42()
    assert len(es) == 29 and P.verify_chain(es) is None
    assert [e["gate"] for e in es[24:]] == [42] * 5
    assert es[-1]["digest"] == C.card_digest()
    bad = [dict(e) for e in es]
    bad[26] = dict(bad[26], recorded="2028-06-22")
    assert P.verify_chain(bad) == 26


def test_pinned_outputs_reproduce():
    assert run(ch42) == (QA / "ch42_lab_output.txt").read_text()
    assert (
        run(ch42_exercises)
        == (QA / "ch42_exercises_output.txt").read_text()
    )
    for f in ("ch42_lab_output.txt", "ch42_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch42_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch42"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
