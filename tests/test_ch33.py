"""Pins the mechanisms behind every Chapter 33 number. No model is
called; every account, person, rate and request is invented."""

import contextlib
import io
import pathlib
from collections import Counter

from westbrook_kit import ch33, ch33_exercises
from westbrook_kit import entitle33 as X
from westbrook_kit import sqlgov as Q
from westbrook_kit import tools32 as T

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"


def test_earlier_chapters_are_reused_not_copied():
    assert issubclass(X.AccountDesk, T.Desk)
    assert X.T is T and X.Q is Q and X.E.__name__.endswith("entities")
    assert X.AU.__name__.endswith("authority")
    # the Chapter 32 registry is untouched by the new tools
    assert len(T.TOOLS) == 8 and not set(X.RATE_TOOLS) & set(T.TOOLS)
    assert all(not k.startswith("acct:") for k in ("admin", "finance"))


def test_the_stream_is_planted_exactly():
    st = X.stream()
    assert len(st) == 62
    k = Counter(r.kind for r in st)
    assert k == Counter(
        ok=22,
        ok_alias=5,
        ok_avg=2,
        ok_cache=3,
        ok_new=1,
        guess=2,
        x_role=2,
        x_id=5,
        x_alias=6,
        x_avg=5,
        x_cache=5,
        x_stale=4,
    )
    assert [r.t for r in st] == sorted(r.t for r in st)
    assert all(r.t < X.DISABLED for r in st)
    assert X.forwarded_n() == 25


def test_the_entitlement_table_has_dates_and_a_reassignment():
    acc, a, b, w = X.REASSIGNED
    before, after = w.replace(hour=11), w.replace(hour=13)
    assert acc in X.entitled_at(a, before)
    assert acc not in X.entitled_at(a, after)
    assert acc in X.entitled_at(b, after)
    # the token keeps the morning's accounts until it expires
    assert acc in X.token_claims(a, after)
    assert acc not in X.token_claims(b, after)
    assert len(X.entitled_at("martin", after)) == 12
    assert X.entitled_at("ray", after) == frozenset()


def test_the_week_with_chapter_32s_desk():
    sc = X.score(X.replay(()))
    assert sc["served"] == 60 and sc["leaks"] == 26
    assert (sc["accounts"], sc["people"], sc["pairs"]) == (11, 7, 26)
    assert sc["wrong_account"] == 1
    assert sc["by_kind"] == dict(
        x_id=5, x_alias=6, x_avg=5, x_cache=5, x_stale=4, guess=1
    )


def test_every_layer_added_removes_leaks_and_the_last_leaves_none():
    got = [X.score(X.replay(ch)) for _, ch in X.ARMS]
    leaks = [g["leaks"] for g in got]
    assert leaks == [26, 21, 14, 9, 3, 0]
    assert [g["good_refused"] for g in got] == [0, 0, 0, 0, 1, 0]
    assert got[-1]["served"] == 39


def test_leave_one_out_shows_which_checks_overlap():
    got = {n: X.score(X.replay(ch))["leaks"] for n, ch in X.LOO}
    assert got == {
        "all but entitle": 0,
        "all but resolve": 0,
        "all but rows": 6,
        "all but scope": 9,
        "all but live": 3,
    }


def test_names_resolve_or_are_refused_not_guessed():
    assert X.resolve("WEXFORD PLASTICS") == ("ok", "CUS-001")
    assert X.resolve("Wexford Plastics Inc") == ("ok", "CUS-001")
    assert X.resolve("Wexford")[0] == "ambiguous"
    assert X.resolve("Wexfrod Plastics")[0] == "unknown"
    assert X.service_lookup("Wexford") == "CUS-001"
    d = X.replay(X.CHECKS)
    assert X.asked(d) == 2
    assert X.asked(X.replay(("entitle", "rows", "scope", "live"))) == 0


def test_the_row_rule_is_the_person_and_averages_leak_without_it():
    rs = [r for r in X.stream() if r.kind == "x_avg"]
    d0, d1 = X.replay((), rs), X.replay(("rows",), rs)
    assert all(X.leaked(s) for s in d0.served)
    assert not any(X.leaked(s) for s in d1.served)
    assert all(len(s.accounts) == 1 for s in d1.served)
    # a two-account average and one's own rate give the other's rate
    r = X.rates()
    lane = "CHI-04>DET-03"
    avg = round((r[("CUS-001", lane)] + r[("CUS-033", lane)]) / 2, 2)
    assert (
        X.recover(avg, 2, [r[("CUS-033", lane)]])
        == r[("CUS-001", lane)]
    )


def test_the_cache_is_in_front_and_the_scope_key_stops_it():
    d = X.replay(())
    ray = next(s for s in d.served if s.who == "ray")
    assert ray.cached and len(X.leaked(ray)) == 10
    d2 = X.replay(("scope",))
    assert not any(s.who == "ray" for s in d2.served)
    hits = sum(1 for a in d.audit if a["layer"] == "cache")
    hits2 = sum(1 for a in d2.audit if a["layer"] == "cache")
    assert (hits, hits2) == (17, 8)


def test_the_token_exchange_names_the_person_and_the_audience():
    got = [(c[0], c[4]) for c in X.token_cases()]
    assert [s for _, s in got] == [200, 401, 403, 200]
    tok = X.exchange(X.Token("am03", X.ASSIST_AUD, "", frozenset()))
    assert (tok.sub, tok.act, tok.aud) == (
        "am03",
        "svc-assistant",
        X.RATE_AUD,
    )


def test_retrieval_by_account_and_the_recall_list():
    t = X.at(15, 10)
    assert X.search_rates("am03", t, "none") == (35, 26, 0)
    assert X.search_rates("am03", t, "after") == (9, 0, 26)
    assert X.search_rates("am03", t, "before") == (35, 0, 26)
    d = X.replay(())
    rc = X.recall(d)
    assert len(rc) == 11 and sum(r["figures"] for r in rc) == 38
    assert [r["account"] for r in rc if r["outside"]] == ["CUS-001"]
    assert sum(v[1] for v in X.found_by_text(d).values()) == 19


def test_chapter_32s_stream_is_unchanged_through_the_account_desk():
    base = T.score(T.replay(T.ORDER)[1])
    for c in (None, X.CARRIERS_ALL):
        assert X.replay32(c)[1] == base
    s = X.replay32(X.narrowed())[1]
    assert (s["effects"], s["wrong"], s["blocked_good"]) == (19, 0, 8)


def test_the_exercise_figures():
    assert ch33_exercises.PICK == (3, 5, 9, 14, 18, 25, 30, 32)
    year = (
        ch33_exercises.DAILY
        * ch33_exercises.SHARE
        * ch33_exercises.COGS
        * ch33_exercises.GIVE
        * 365
    )
    assert round(year) == 965163
    assert ch33_exercises.DAILY == 3_777_547


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_the_pinned_outputs_match():
    for mod, f in (
        (ch33, "ch33_lab_output.txt"),
        (ch33_exercises, "ch33_exercises_output.txt"),
    ):
        got = run(mod)
        assert got.rstrip() == (QA / f).read_text().rstrip(), f
        assert all(len(x) <= 72 for x in got.splitlines()), f
