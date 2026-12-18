"""Pins the mechanisms behind every Chapter 39 number. No model and no
tracing service is run; the traces are synthetic and the drift and the
slow tool are planted."""

import contextlib
import dataclasses
import io
import pathlib
import subprocess
import sys

from westbrook_kit import agenteval35 as G
from westbrook_kit import calibrate36 as C
from westbrook_kit import ch39, ch39_exercises
from westbrook_kit import gates37 as P
from westbrook_kit import shadow38 as S
from westbrook_kit import trace39 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_fixtures_are_reused_not_copied():
    assert T.S is S and T.G is G and T.C is C and T.P is P
    assert S.EXIT_THRESHOLDS_DIGEST == "3e166dc13586"
    assert len(T.traces()) == len(S.base()) == 600


def test_traces_are_deterministic_and_have_unique_ids():
    a = [T.canon(t) for t in T.traces()]
    b = [T.canon(t) for t in T.traces_of(S.base())]
    assert a == b
    assert len({t.tid for t in T.traces()}) == 600
    assert T.canon(T.traces_of(S.base()[:1], "x")[0]) != a[0]


def test_trace_shape_follows_the_names_the_chapter_read():
    for t in T.traces():
        r = t.root
        assert r.name == "invoke_agent claims-desk-assistant"
        assert r.attrs["gen_ai.operation.name"] == "invoke_agent"
        assert r.parent == 0
        kids = t.spans[1:]
        assert all(s.parent == r.sid for s in kids)
        assert kids[-2].name == "claims.check"
        assert kids[-1].name == "claims.decide"
        for s in t.tools:
            assert s.attrs["gen_ai.operation.name"] == "execute_tool"
            tool = s.attrs["gen_ai.tool.name"]
            assert s.name == f"execute_tool {tool}"
        assert [e[1] for e in t.events] in (
            ["review.confirmed"],
            ["review.differs"],
        )


def test_root_time_and_tokens_are_the_sum_of_the_children():
    for t in T.traces():
        kids = t.spans[1:]
        assert t.ms == sum(s.ms for s in kids)
        for a, b in zip(kids, kids[1:]):
            assert a.start_ms + a.ms == b.start_ms
        chats = [s for s in kids if s.name.startswith("chat")]
        assert t.tokens_in == sum(
            s.attrs["gen_ai.usage.input_tokens"] for s in chats
        )
        assert t.tokens_out == sum(
            s.attrs["gen_ai.usage.output_tokens"] for s in chats
        )


def test_weekly_table_is_rebuilt_from_the_traces():
    tab = T.table_from(T.traces())
    for w, c in S.weekly().items():
        got = tab[w]
        assert (got["n"], got["act"], got["right"], got["wrong"]) == (
            c["n"],
            c["act"],
            c["right"],
            c["wrong"],
        )
    assert [tab[w]["wrong"] for w in (1, 2, 3, 4)] == [0, 0, 4, 5]


def test_decision_in_the_trace_is_the_proposals_decision():
    for t, p in zip(T.traces(), S.base()):
        assert t.root.attrs["claims.decision"] == p.decision
        assert t.good == p.run.good
        assert t.root.attrs["claims.confidence"] == p.run.conf


def test_rules_digest_is_recorded_and_refuses_a_changed_limit():
    assert T.rules_digest() == T.RULES_DIGEST == "38f1116c6e24"
    assert T.evaluate(T.traces()) is not None
    moved = dict(T.RULE_LIMITS, agreement_min=0.85)
    assert T.rules_digest(moved) != T.RULES_DIGEST
    assert T.evaluate(T.traces(), moved) is None
    typed = dict(T.RULE_LIMITS, check_down_writes=0.0, hold_days=2.0)
    assert T.rules_digest(typed) == T.RULES_DIGEST
    rev = dict(reversed(list(T.RULE_LIMITS.items())))
    assert T.rules_digest(rev) == T.RULES_DIGEST


def test_rules_on_the_lab_stream_fire_on_the_planted_days():
    f = T.evaluate(T.traces())
    fmt = lambda n: [d.isoformat() for d in f[n]]
    assert fmt("acted and wrong")[0] == "2028-05-12"
    assert len(f["acted and wrong"]) == 6
    assert fmt("mix shift") == [
        "2028-05-17",
        "2028-05-18",
        "2028-05-19",
    ]
    assert fmt("slow runs") == ["2028-05-11"]
    assert fmt("tool retries") == ["2028-05-11"]
    assert f["agreement falls"] == []
    assert f["write, check down"] == []


def test_window_rules_wait_for_the_window_and_the_hold():
    sig = T.daily(T.traces())
    days = list(sig)
    assert sig[days[0]] is None and sig[days[1]] is None
    assert sig[days[2]]["n"] == 90
    assert sig[days[7]]["n"] == 150
    one = dict(T.RULE_LIMITS, hold_days=1)
    f1 = T.evaluate(T.traces(), one, check=False)
    assert f1["acted and wrong"][0].isoformat() == "2028-05-11"


def test_mean_confidence_does_not_see_the_drift():
    sig = [s for s in T.daily(T.traces()).values() if s]
    assert all(0.91 <= s["conf"] <= 0.93 for s in sig)
    assert not any(r.signal == "conf" for r in T.RULES)


def test_the_slow_tool_is_one_day_and_one_tool_and_changes_no_outcome():
    rows = T.slice_tool(T.traces())
    assert rows["get_claim"][2] > 5 * rows["set_claim_status"][2]
    slow, n = T.wrong_share(
        T.traces(),
        lambda t: t.day == T.OPS_DAY
        and T.OPS_FROM <= (t.n - 1) % S.PER_DAY <= T.OPS_TO,
    )
    assert n == 12 and slow < 0.2
    quiet = T.traces_of(S.base(), "q", ops=False)
    f = T.evaluate(quiet)
    assert f["slow runs"] == [] and f["tool retries"] == []


def test_read_streams_quiet_and_drifted():
    q = T.rule_study("quiet", base_seed=431)
    dr = T.rule_study("drift", base_seed=431)
    assert q["acted and wrong"]["streams"] == 0
    assert q["mix shift"]["streams"] == 2
    assert dr["acted and wrong"]["hit"] == 27
    assert T.median_delay(dr["acted and wrong"]["first"]) == 3
    assert dr["mix shift"]["hit"] == 21
    assert T.median_delay(dr["mix shift"]["first"]) == 7
    assert dr["agreement falls"]["hit"] == 26
    assert all(
        lst == [T.OPS_DAY]
        for n in ("slow runs", "tool retries")
        for lst in dr[n]["lists"]
    )


def test_slice_finds_the_planted_attribute_and_only_that():
    rows = T.slice_wrong(T.traces())
    tot = {}
    for (st, v), (n, w) in rows.items():
        c = tot.setdefault(v, [0, 0])
        c[0] += n
        c[1] += w
    assert tot["2"][0] == 18 and tot["2"][1] == 11
    assert tot["1"][0] == 51 and tot["1"][1] == 8
    flipped = [t for t in T.traces() if t.drifted]
    assert len(flipped) == 13
    for t in flipped:
        vs = {
            s.attrs["claims.schema_version"]
            for s in t.tools
            if "claims.schema_version" in s.attrs
        }
        assert vs <= {"2"}


def test_seals_show_a_deleted_span_from_that_day_on():
    trs = T.traces()
    sl = T.seals(trs)
    assert len(sl) == 20 and T.first_broken_seal(trs, sl) is None
    bad = T.drop_span(trs, 100, "claims.check")
    i = T.first_broken_seal(bad, sl)
    assert sl[i]["day"] == "2028-04-27" and i == 3
    now = T.seals(bad)
    assert [e["chain"] for e in now[:i]] == [e["chain"] for e in sl[:i]]
    assert all(
        a["chain"] != b["chain"] for a, b in zip(now[i:], sl[i:])
    )


def test_register_has_a_line_for_the_digest_and_each_proposal():
    es = T.register39()
    assert len(es) == 12 and P.verify_chain(es) is None
    assert es[9]["gate"] == 39 and es[9]["digest"] == T.RULES_DIGEST
    assert es[9]["recorded"] == T.RULES_WRITTEN == "2028-06-05"
    assert "declined by Linda Kessler" in es[10]["kind"]
    assert "allowed by Erik Lundgren" in es[11]["kind"]
    bad = [dict(e) for e in es]
    bad[10]["kind"] = bad[10]["kind"].replace("declined", "allowed")
    assert P.verify_chain(bad) == 10
    assert es[:9] == S.register38(S.pack38())


def test_failing_open_makes_the_check_down_rule_fire():
    ps = T.reopen(S.base(), fail_open=True)
    trs = T.traces_of(ps, "open")
    acts = [
        t
        for t in trs
        if t.decision == "act" and not t.root.attrs["claims.check.up"]
    ]
    assert len(acts) == 37
    f = T.evaluate(trs)
    assert len(f["write, check down"]) == 19
    closed = T.reopen(S.base(), fail_open=False)
    assert [p.decision for p in closed] == [
        p.decision for p in S.base()
    ]


def test_paging_table_names_an_owner_and_an_escalation_for_every_rule():
    for scope in T.SCOPES:
        for n, sev, own, esc, rb, lim in T.paging_table(scope):
            assert sev in ("page", "ticket") and own != esc
            assert esc in ("Kasia Dziedzic", "Linda Kessler")
    f = T.evaluate(T.traces())
    pg, tk = T.page_days(f, "shadow")
    assert len(pg) == 0 and len(tk) == 7
    pg2, _ = T.page_days(f, "supervised")
    assert len(pg2) == 7


def test_pinned_outputs_reproduce():
    assert run(ch39) == (QA / "ch39_lab_output.txt").read_text()
    assert (
        run(ch39_exercises)
        == (QA / "ch39_exercises_output.txt").read_text()
    )
    for f in ("ch39_lab_output.txt", "ch39_exercises_output.txt"):
        for line in (QA / f).read_text().splitlines():
            assert len(line) <= 72, (f, line)


def test_lab_independent_of_hash_seed():
    want = (QA / "ch39_lab_output.txt").read_text()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch39"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        assert r.stdout == want
