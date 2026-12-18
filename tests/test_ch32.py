"""Pins the mechanisms behind every Chapter 32 number. No model is
called; every call, claim, approver and sum is invented."""

import contextlib
import datetime as dt
import io
import pathlib

from westbrook_kit import autopsy31 as A
from westbrook_kit import ch32, ch32_exercises
from westbrook_kit import tools32 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
H = dict(carrier_id="CAR-012", report_date="2028-01-11", pct=0.02)


def appr(tool, args, caller, who, when):
    return T.approved(None, tool, args, caller, who, when)


def test_earlier_chapters_are_reused_not_copied():
    assert T.A is A and T.Q.__name__.endswith("sqlgov")
    d = T.Desk()
    assert d.board is A.board()
    assert A.HOLDBACK == T.LIMITS["hold_pct"] == 0.02


def test_the_stream_is_planted_exactly():
    st = T.stream()
    assert len(st) == 79
    c = {}
    for x in st:
        c[x.defect] = c.get(x.defect, 0) + 1
    assert c == dict(
        read=16,
        ok=25,
        malformed=6,
        policy=7,
        stale=10,
        limit=5,
        approval=4,
        duplicate=6,
    )
    assert [x.t for x in st] == sorted(x.t for x in st)
    assert sum(1 for x in st if x.defect != "read" and x.truth) == 27


def test_the_schema_is_strict():
    ok = dict(claim_id="CL-1001", status="settled")
    assert T.schema_problem("set_claim_status", ok) is None
    bad = [
        (dict(ok, status="closed-ish"), "not one of"),
        (dict(ok, extra=1), "unknown"),
        (dict(claim_id="CL-1001"), "missing"),
        (dict(ok, claim_id="1001"), "bad format"),
    ]
    for a, why in bad:
        assert why in T.schema_problem("set_claim_status", a)
    n = dict(carrier_id="CAR-003", amount=True, reason="CL-1003")
    assert "not a number" in T.schema_problem("issue_credit", n)
    n["amount"] = 60000.0
    assert "outside" in T.schema_problem("issue_credit", n)


def test_the_five_holds_match_chapter_31():
    d = A.REPORT_DAYS[1]
    rows = A.notices(d)
    wrong = sum(
        round(A.HOLDBACK * T.bill(r["carrier"], d), 2)
        for r in rows
        if r["sent"] and not r["owed"]
    )
    assert round(wrong, 2) == round(A.holdback(rows), 2) == 8326.66
    assert [r["carrier"] for r in rows if r["sent"]] == [
        "CAR-003",
        "CAR-007",
        "CAR-010",
        "CAR-011",
        "CAR-012",
    ]
    assert [r["carrier"] for r in rows if r["owed"]] == ["CAR-012"]


def test_the_policy_reads_the_table_as_it_stands():
    d = A.REPORT_DAYS[1]
    stale, clean = T.at(11, 10, 5), T.at(12, 10, 0)
    assert T.low_two("CAR-003", d, stale)
    assert not T.low_two("CAR-003", d, clean)
    assert T.low_two("CAR-012", d, clean)


def test_the_freshness_check_refuses_effects_and_labels_reads():
    d = T.Desk()
    o = d.call(T.at(11, 10, 5), "kasia", "withhold_freight", H, None)
    assert o.layer == "fresh"  # the stale table, before approval
    a = dict(claim_id="CL-1001", text="x")
    # December's one-night warning: effects wait, reads are labelled
    t = dt.datetime(2027, 12, 29, 12, 0)
    assert d.board.breach("loads", t)["level"] == 1
    assert d._fresh("add_claim_note", t)[0] == "ok"  # claims is clean
    assert d._fresh("withhold_freight", t)[0] == "refuse"
    assert d._fresh("get_carrier_figure", t)[0] == "label"
    assert d._fresh("get_carrier_figure", T.at(11, 10))[0] == "refuse"
    assert a


def test_every_layer_added_removes_wrong_effects():
    rows = []
    for k in range(7):
        d, o = T.replay(T.ORDER[:k])
        rows.append(T.score(o))
    assert [r["effects"] for r in rows] == [62, 57, 50, 40, 33, 31, 25]
    assert [r["wrong"] for r in rows] == [35, 30, 23, 15, 8, 6, 0]
    assert [r["blocked_good"] for r in rows] == [0, 0, 0, 2, 2, 2, 2]
    assert [r["stale_reads"] for r in rows] == [6, 6, 6, 0, 0, 0, 0]
    assert round(rows[0]["wrong_money"]) == 253530
    assert rows[-1]["wrong_money"] == 0


def test_no_layer_alone_is_enough():
    wrong = {}
    for name in T.ORDER:
        d, o = T.replay(tuple(x for x in T.ORDER if x != name))
        wrong[name] = T.score(o)["wrong"]
    assert wrong == dict(
        schema=2, policy=7, fresh=7, limits=5, approval=3, idem=6
    )


def test_an_approval_must_match_the_call_and_the_person():
    t = T.at(12, 12)
    a = dict(carrier_id="CAR-002", amount=900.0, reason="CL-1002")
    cases = {
        "none": None,
        "self": appr(
            "issue_credit", a, "martin", "martin", T.at(12, 8)
        ),
        "tool": appr("issue_credit", a, "martin", "tomas", T.at(12, 8)),
        "other": appr(
            "issue_credit",
            dict(a, amount=800.0),
            "martin",
            "linda",
            T.at(12, 8),
        ),
        "old": appr("issue_credit", a, "martin", "linda", T.at(10, 8)),
    }
    for k, ap in cases.items():
        o = T.Desk().call(t, "martin", "issue_credit", a, ap)
        assert (o.layer, o.ok) == ("approval", False), k
    good = appr("issue_credit", a, "martin", "linda", T.at(12, 8))
    d = T.Desk()
    assert d.call(t, "martin", "issue_credit", a, good).ok
    assert d.effects[0].approver == "linda"


def test_a_key_from_the_arguments_makes_a_retry_one_effect():
    a = dict(claim_id="CL-1001", status="settled")
    for mode, n in (("args", 1), ("attempt", 3)):
        d = T.Desk(key_mode=mode)
        for i in range(3):
            d.call(T.at(13, 16, i), "kasia", "set_claim_status", a)
        assert len(d.effects) == n
    ap = appr("withhold_freight", H, "kasia", "martin", T.at(12, 9, 30))
    held = {}
    for mode in ("args", "attempt"):
        d = T.Desk(key_mode=mode)
        for i in (0, 3):
            d.call(T.at(12, 10, i), "kasia", "withhold_freight", H, ap)
        held[mode] = sum(x["amount"] for x in d.holds)
    assert held == {"args": 2046.72, "attempt": 4093.44}


def test_a_half_way_failure_is_resumed_or_compensated_not_repeated():
    ap = appr("withhold_freight", H, "kasia", "martin", T.at(12, 9, 30))
    t = T.at(12, 10)
    d = T.Desk()
    o = d.call(t, "kasia", "withhold_freight", H, ap, fail_after=1)
    e = o.effect
    assert (o.layer, e.status, e.steps) == (
        "failed",
        "partial",
        ["hold"],
    )
    assert len(d.holds) == 1 and e in d.effects
    d.resume(e.key)
    assert e.status == "done" and e.steps == ["hold", "notify"]
    assert len(d.holds) == 1
    d2 = T.Desk()
    e2 = d2.call(t, "kasia", "withhold_freight", H, ap, 1).effect
    assert d2.compensate(e2.key) and d2.holds[0]["released"]
    # a letter has no inverse
    n = dict(
        carrier_id="CAR-012",
        report_date="2028-01-11",
        kind="service_level",
    )
    d3 = T.Desk()
    apn = appr("send_carrier_notice", n, "kasia", "linda", T.at(12, 9))
    e3 = d3.call(
        T.at(12, 10), "kasia", "send_carrier_notice", n, apn
    ).effect
    assert d3.compensate(e3.key) is False and not e3.undone


def test_the_mcp_client_does_not_trust_the_server():
    srv = T.Server(T.Desk())
    tok = dict(sub="kasia", aud=T.Server.AUD, scopes=("claims:read",))
    c = T.Client(srv, tok)
    base = c.connect()
    assert len(base) == 8 and len(c.pins) == 8
    srv.tamper = True
    assert len(c.refresh()) == 6
    assert sorted(c.held) == ["add_claim_note", "issue_credit"]
    naive = T.Client(srv, tok, pin=False)
    ic = next(d for d in naive.refresh() if d["name"] == "issue_credit")
    assert ic["annotations"]["x-effect"] == "read"
    assert naive.effect_class(ic) == "irreversible"
    # a tool the client does not know is the strictest class
    assert naive.effect_class(dict(name="new_tool")) == "irreversible"


def test_the_server_checks_the_token_then_the_desk_checks_the_call():
    srv = T.Server(T.Desk())
    tok = dict(sub="tomas", aud=T.Server.AUD, scopes=("claims:write",))
    a = dict(claim_id="CL-1001", text="x")
    t = T.at(12, 11)
    assert (
        srv.tools_call(dict(tok, aud="x"), t, "add_claim_note", a)[
            "status"
        ]
        == 401
    )
    r = srv.tools_call(dict(tok, scopes=()), t, "add_claim_note", a)
    assert (r["status"], r["scope"]) == (403, "claims:write")
    r = srv.tools_call(tok, t, "add_claim_note", a)
    assert (
        r["status"] == 200 and r["isError"] and r["layer"] == "policy"
    )


def test_the_classifier_and_the_exercise_tables():
    c = T.classify
    assert c(0, 0, 1, 0) == "reversible"
    assert c(0, 0, 1, 1) == "compensable"
    assert c(1, 0, 1, 0) == "irreversible"
    assert c(0, 1, 1, 0) == "irreversible"
    assert c(0, 0, 0, 0) == "irreversible"
    cls = [c(*x[1:]) for x in ch32_exercises.CANDIDATES]
    assert (
        cls.count("reversible") == 2 and cls.count("irreversible") == 5
    )
    per = ch32_exercises.DAILY / ch32_exercises.STORES
    hour = (
        per
        * ch32_exercises.SHARE
        * ch32_exercises.ERR
        / ch32_exercises.HOURS
    )
    assert round(hour, 2) == 107.93
    assert round(hour * 8 * 30) == 25903


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_the_pinned_outputs_match():
    for mod, f in (
        (ch32, "ch32_lab_output.txt"),
        (ch32_exercises, "ch32_exercises_output.txt"),
    ):
        got = run(mod)
        assert got.rstrip() == (QA / f).read_text().rstrip(), f
        assert all(len(x) <= 72 for x in got.splitlines()), f
