"""Pins the mechanisms behind every Chapter 55 number. Nothing is
called; no model, network or vendor. Every shipment, rate, time, owner,
rule and date about Westbrook is synthetic and assumed
(configs/ch55.yaml). The event shapes follow the OpenLineage pages as
read on 2026-12-11."""

import contextlib
import io
import pathlib
from decimal import Decimal

from westbrook_kit import board55 as B
from westbrook_kit import ch55, ch55_exercises as XE
from westbrook_kit import exit54 as E
from westbrook_kit import gates37 as P

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_chapter_54_is_reused_not_copied():
    assert B.E is E and B.P is P
    es = E.register54()
    assert len(es) == 72 and es[-1]["chain"] == "e214e2498e4b"


def test_the_figure_adds_up():
    f = B.figure()
    assert f["gross"] == Decimal("2598957.25")
    assert f["credits"] == Decimal("24494.62")
    assert f["net"] == f["gross"] - f["credits"]
    assert sum(n for _ok, n in B.on_time().values()) == B.N


def test_a_tenth_of_a_point_decides_a_credit():
    cr = B.credits()
    assert cr["Pellham Foods"]["share"] > 0
    assert cr["Verity Pharma"]["share"] == 0
    a = float(cr["Pellham Foods"]["rate"])
    b = float(cr["Verity Pharma"]["rate"])
    assert f"{a:.1%}" == f"{b:.1%}" == "90.0%"
    assert B.margin("Verity Pharma") == (1, Decimal("8623.46"))


def test_explicit_edges_beat_inputs_times_outputs():
    evs = B.events(rerun=True)
    ex, nv = B.edges(evs), B.edges(evs, explicit=False)
    assert (len(ex), len(nv)) == (17, 22)
    assert len(nv - ex) == 6 and len(ex - nv) == 1
    assert ("lake.on_time_quarter", "billing.invoice_lines") in nv - ex


def test_upstream_reaches_the_paper():
    up = B.upstream()
    assert len(up) == 15
    assert (
        "signed amendment PDF" in up and "proof-of-delivery scans" in up
    )


def test_events_follow_the_run_cycle():
    states = {"START", "RUNNING", "COMPLETE", "ABORT", "FAIL", "OTHER"}
    evs = B.events(rerun=True)
    assert len(evs) == 13
    assert all(e["eventType"] in states for e in evs)
    ids = [e["run"]["runId"] for e in evs]
    assert len(set(ids)) == len(ids) and all(len(i) == 12 for i in ids)
    for e in evs:
        o = e["outputs"][0]["facets"]["ownership"]["owners"][0]
        assert o["type"] == "MAINTAINER" and o["name"].startswith("E-")


def test_a_failed_rerun_leaves_the_input_stale_and_the_page_withheld():
    fr = {f["dataset"]: f["fresh"] for f in B.freshness()}
    assert [k for k, v in fr.items() if not v] == ["wms.accessorials"]
    p = B.page()
    assert not p["served"] and p["blocks"] == [
        "stale: wms.accessorials (last run before cut-off)"
    ]


def test_the_page_is_served_after_the_rerun():
    p = B.page(B.REASSEMBLED, rerun=True)
    assert p["served"] and p["blocks"] == []
    assert B.out_of_order(B.REASSEMBLED, True) == []


def test_a_figure_built_before_its_input_is_withheld():
    late = dict(B.RERUN)
    del late["bill_quarter"], late["build_q2_net_billed"]
    old = B.RERUN
    B.RERUN = late
    try:
        bad = B.out_of_order(B.REASSEMBLED, True)
        p = B.page(B.REASSEMBLED, rerun=True)
    finally:
        B.RERUN = old
    assert bad == [("bill_quarter", "wms.accessorials")]
    assert not p["served"]
    assert all(f["fresh"] for f in p["freshness"])


def test_a_vacant_owner_stops_the_page():
    p = B.page(B.REASSEMBLED, rerun=True, reassigned={})
    assert not p["served"]
    assert p["blocks"] == [
        "no owner: rates.amendments_keyed (vacant since 2029-06-14)"
    ]


def test_a_keying_error_is_caught_twice():
    bad = Decimal("426.50")
    p = B.page(B.REASSEMBLED, rerun=True, keyed=bad)
    assert "keyed amendment differs from the signed page" in p["blocks"]
    w = B.walk(keyed=bad)
    assert sum(not x["agrees"] for x in w) == 1


def test_the_walkthrough_reperforms_every_sampled_line():
    w = B.walk()
    assert len(w) == B.SAMPLE == 25
    assert all(x["agrees"] for x in w) and all(
        x["hops"] == 5 for x in w
    )
    assert [x["sid"] for x in w] == [x["sid"] for x in B.walk()]


def test_exceptions_and_the_keyed_figure():
    ex = B.exceptions()
    assert ex["pod_open"] == 34 and ex["pod_amount"] == Decimal(
        "14561.75"
    )
    assert ex["keyed_lines"] == 419
    assert (
        ex["keyed_amount"] == Decimal("197822.50") and ex["keyed_check"]
    )


def test_two_packs_sent_back_one_accepted():
    assert [len(B.check_pack(B.pack(v))) for v in (1, 2, 3)] == [
        2,
        1,
        0,
    ]
    assert B.check_pack(B.pack(2)) == [
        "page 2: refused gate missing: customer-facing agent"
    ]


def test_register_lines_73_to_75():
    es = B.register55()
    assert len(es) == 75 and P.verify_chain(es) is None
    assert es[71]["chain"] == "e214e2498e4b"
    assert [e["recorded"] for e in es[72:]] == [
        "2029-07-02",
        "2029-07-17",
        "2029-07-24",
    ]
    assert es[-1]["chain"] == "15b2a45ace8c"


def test_exercises():
    assert XE.hp_pass() == {
        "rev_orders": 0,
        "rev_payments": 0,
        "rev_fulfilled": 5,
        "rev_ledger": 7,
    }
    assert [r[0] for r in XE.sm_check() if not r[3]] == [
        "fuel surcharge sheet"
    ]
    assert sum(1 for _f, late in XE.cm_status() if late) == 2
    assert len(XE.pc_overlap()) == 60


def test_outputs_match_pins_and_fit_72_columns():
    lab, ex = run(ch55), run(XE)
    assert lab == (QA / "ch55_lab_output.txt").read_text()
    assert ex == (QA / "ch55_exercises_output.txt").read_text()
    assert max(len(x) for x in (lab + ex).splitlines()) <= 72
