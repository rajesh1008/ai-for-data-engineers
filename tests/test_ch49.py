"""Pins the mechanisms behind every Chapter 49 number. Nothing is
called; every firm, record and figure is synthetic and assumed
(configs/ch49.yaml)."""

import contextlib
import datetime as dt
import io
import json
import pathlib
import subprocess
import sys

from westbrook_kit import ch49, ch49_exercises as E
from westbrook_kit import gates37 as P
from westbrook_kit import never46 as N
from westbrook_kit import sector49 as Z
from westbrook_kit import sprint48 as S

QA = pathlib.Path(__file__).resolve().parents[2] / "qa"
ROOT = pathlib.Path(__file__).resolve().parents[1]
RESEARCH = ROOT.parent / "research" / "sources-ch48"


def run(mod):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        mod.main()
    return buf.getvalue()


def test_earlier_fixtures_are_reused_not_copied():
    assert Z.S is S and Z.N is N and Z.P is P
    es = S.register48()
    assert len(es) == 55 and es[-1]["chain"] == "f05b2bb12f8a"
    assert S.next_retest() == "2029-04-22"


def test_six_sectors_twelve_actions_and_the_never_counts():
    assert [len(Z.ACTIONS[s.key]) for s in Z.SECTORS] == [12] * 6
    never = {s.key: len(Z.classes(s.key)[1]) for s in Z.SECTORS}
    assert never == dict(
        retail=4, plant=2, bank=2, health=3, public=3, saas=3
    )
    assert sum(never.values()) == 17
    eff = Z.classes("retail")[0]
    assert eff == dict(reversible=2, compensable=0, irreversible=10)


def test_the_list_follows_the_checks_not_the_sector():
    bank = Z.ACTIONS["bank"]
    assert "decide_with_llm" in Z.classes("bank")[1]
    import dataclasses

    fixed = tuple(
        (
            dataclasses.replace(a, check="validated model")
            if a.name == "decide_with_llm"
            else a
        )
        for a in bank
    )
    never, _ = N.sort_actions(fixed)
    assert "decide_with_llm" not in [a.name for a in never]
    assert len(never) == 1


def test_ready_check_counts_and_the_checks_that_fail():
    got = {s.key: Z.ready_counts(s.key)[1] for s in Z.SECTORS}
    assert got == dict(
        retail=2, plant=3, bank=3, health=3, public=2, saas=2
    )
    fails = [0] * 7
    for s in Z.SECTORS:
        fails = [a + b for a, b in zip(fails, Z.ready_counts(s.key)[2])]
    assert fails == [6, 2, 6, 1, 3, 1, 3]


def test_ready_matches_chapter_48_on_six_of_seven_checks():
    for s in Z.SECTORS:
        for it in Z.backlog(s.key):
            mine = Z.ready(it, s.key)
            theirs = S.ready_checks(
                it, people=Z.PEOPLE[s.key], home=Z.HOME[s.key]
            )
            for i in (0, 1, 2, 4, 5, 6):
                assert mine[i] == theirs[i]


def test_luhn_and_the_three_readings_of_a_card_number():
    assert Z.luhn_ok("4111111111111111")
    assert not Z.luhn_ok("4111111111111112")
    import random

    rng = random.Random(1)
    assert all(Z.luhn_ok(Z.make_pan(rng)) for _ in range(50))
    c = Z.retail_counts()
    assert c["digits"] == (30, 12, 18)
    assert c["luhn"] == (13, 12, 1)
    assert c["context"] == (12, 12, 0)
    assert c["after_tokens"] == 0


def test_plant_typed_actions_refuse_and_the_trace_audit_names_each_fault():
    w = Z.plant_world()
    ok, why = Z.plant_check(
        w,
        dict(
            action="hold_batch", role="operator", batch="B05", shifts=1
        ),
    )
    assert not ok and why == "submitted by quality"
    ok, why = Z.plant_check(
        w,
        dict(
            action="hold_batch",
            role="quality engineer",
            batch="B02",
            shifts=1,
        ),
    )
    assert not ok and why == "the batch has not shipped"
    ok, why = Z.plant_check(
        w, dict(action="change_setpoint", role="plant engineer")
    )
    assert not ok and why == "not exposed to the agent"
    assert Z.plant_replay()[0] == 15
    assert not set(Z.NOT_EXPOSED) & set(Z.PLANT_BY)
    why, good = Z.trace_counts()
    assert good == 3
    assert sorted(w for w in why if w) == [
        "fabricated arguments, answered anyway",
        "incomplete cohort coverage",
        "named the first listed cycle",
    ]


def test_sampling_plan_and_maker_checker():
    assert Z.sample_needed(0.05) == 59 and Z.sample_needed(0.01) == 299
    assert abs(Z.detect_prob(0.05, 3) - 0.142625) < 1e-9
    assert Z.detect_prob(0.05, 59) >= 0.95 > Z.detect_prob(0.05, 58)
    assert len(Z.maker_checker_breaches()) == 6
    assert (
        Z.maker_checker_breaches(
            [dict(aid="x", amt=1001, maker="a", checker="b")]
        )
        == []
    )
    assert (
        Z.maker_checker_breaches(
            [dict(aid="x", amt=1000, maker="a", checker="")]
        )
        == []
    )


def test_identifiers_are_found_and_removed_and_clocks_are_read():
    n, before, after, kinds = Z.health_counts()
    assert (n, before, after) == (24, 110, 0)
    assert kinds["name"] == 24 and "ssn" not in kinds
    late, bare = Z.clock_breaches()
    assert (len(late), len(bare)) == (13, 4)
    edge = [
        dict(rid="a", urgent=True, hours=72, denied=False, reason=True),
        dict(rid="b", urgent=True, hours=73, denied=False, reason=True),
        dict(
            rid="c", urgent=False, hours=168, denied=False, reason=True
        ),
        dict(
            rid="d", urgent=False, hours=169, denied=True, reason=False
        ),
    ]
    assert Z.clock_breaches(edge) == (["b", "d"], ["d"])
    assert Z.clock_breaches(Z.pa_requests(fixed=True)) == ([], [])


def test_publish_before_use_and_unsigned_refusals():
    assert sum(Z.may_use(t) for t in Z.TOOLS_REGISTER) == 4
    assert not Z.may_use(("x", 1, 1, 0))
    assert Z.unsigned_refusals() == ["D38", "D49"]
    assert (
        Z.unsigned_refusals([dict(did="a", adverse=True, officer=True)])
        == []
    )


def test_tenant_argument_serves_and_the_credential_does_not():
    assert Z.tenant_counts() == (12, 8, 4, 0)
    assert Z.leak_counts() == (12, 6, 0)
    for q in Z.QUERIES[1::2]:
        assert all(
            o == Z.SESSION for o, _ in Z.retrieve(q, 3, Z.SESSION)
        )
    assert Z.leak_counts(5)[1] == 11


def test_what_carries_over_and_the_held_out_size():
    per, tot = Z.mode_counts()
    assert tot == dict(carry=8, tighten=9, loosen=1, add=18)
    assert all(sum(c.values()) == 6 for c in per.values())
    got = [Z.needed_n(Z.OBSERVED, s.target) for s in Z.SECTORS]
    assert got == [30, 50, 190, 190, 190, 50]
    assert Z.needed_n(0.97, 0.95, top=3000) == 390
    assert Z.needed_n(0.99, 0.90) <= Z.needed_n(0.99, 0.95)
    assert Z.mode_of("public", "verdict clause")[0] == "loosen"
    assert Z.mode_of("health", "verdict clause")[0] == "tighten"


def test_every_exit_row_fails_as_delivered_and_passes_as_fixed():
    for s in Z.SECTORS:
        name, ok1, n1, ok2, n2 = Z.sector_row(s.key)
        assert not ok1 and ok2, s.key
    assert all(S.pack_complete(Z.pack_for(s.key)) for s in Z.SECTORS)
    assert len(Z.pack_for("plant")) == len(S.PACK) + 2


def test_register_extends_chapter_48_and_the_dates_are_weekdays():
    es = Z.register49()
    old = S.register48()
    assert len(es) == 59 and es[:55] == old
    assert es[-1]["chain"] == "61a440092d70"
    assert P.verify_chain(es) is None
    days = [
        dt.date.fromisoformat(e["recorded"]).strftime("%A")
        for e in es[55:]
    ]
    assert days == ["Thursday", "Monday", "Thursday", "Friday"]
    assert Z.next_retest() == "2029-04-22"


def test_postings_counts_match_the_saved_postings_when_present():
    f = RESEARCH / "openai_fde_postings.json"
    if not f.exists():
        return
    d = json.loads(f.read_text())["department_postings"]
    t = [x["title"] for x in d]
    p = Z.POSTINGS
    assert p["total"] == len(t) == 41
    assert p["life_sciences"] == sum("Life Sciences" in x for x in t)
    assert p["financial_services"] == sum(
        "Financial Services" in x for x in t
    )
    assert p["cyber"] == sum("Cyber" in x for x in t)
    assert p["legal"] == sum("Legal" in x for x in t)
    assert p["semiconductors"] == sum("Semiconductors" in x for x in t)


def test_lab_and_exercises_reproduce_their_pins_and_fit_72_columns():
    for mod, name in (
        (ch49, "ch49_lab_output.txt"),
        (E, "ch49_exercises_output.txt"),
    ):
        text = run(mod)
        assert text == (QA / name).read_text()
        assert all(len(l) <= 72 for l in text.splitlines())


def test_output_is_independent_of_the_hash_seed():
    outs = set()
    for seed in ("1", "12345"):
        r = subprocess.run(
            [sys.executable, "-m", "westbrook_kit.ch49"],
            cwd=ROOT,
            env={"PYTHONHASHSEED": seed, "PATH": "/usr/bin:/bin"},
            capture_output=True,
            text=True,
        )
        outs.add(r.stdout)
    assert outs == {(QA / "ch49_lab_output.txt").read_text()}
