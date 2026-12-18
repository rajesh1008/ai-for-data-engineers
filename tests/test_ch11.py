"""Pins every Chapter 11 number quoted in the book. No model is called:
Ridgeway's payloads, the readers, the test file, the arrivals and the
Harrow & Pike and Saltmarsh rows are seeded fixtures (contracts.py);
the parsers, compatibility rules, contract checks, validation and
arithmetic are real code."""
from westbrook_kit import contracts as C
from westbrook_kit import streams as S

M = S.estimate_day()


def test_payloads_and_the_july_parser():
    m = next(x for x in M if x.carrier == C.RIDGEWAY)
    v1, v2 = C.payload(m, 1), C.payload(m, 2)
    assert "appt_time" in v1 and "appt_time" not in v2
    assert v2["eta"].endswith("Z") and not v1["eta"].endswith("Z")
    assert C.minute(v1["eta"], False) == m.eta
    assert C.minute(v2["eta"], False) == m.eta + 300      # five hours
    assert C.minute(v2["eta"], True) == m.eta
    assert C.minute("2026-10-01T11:25:00-05:00", True) == 685
    assert C.parse(m, v2, "july").appt is None


def test_census_finds_readers_nobody_listed():
    hit, by, orphans = C.census()
    assert len(hit) == 7 and by == {"known": 3, "consumer groups": 2,
                                    "query log": 2}
    assert orphans == ["Brightline shadow dashboard",
                       "Finance on-time notebook"]


def test_avro_resolution_rules():
    a, b = C.Fld("x", "int"), C.Fld("x", "long")
    assert C.can_read([b], [a]) == []                   # promotion
    assert C.can_read([a], [b]) == ["x: long to int"]
    assert C.can_read([C.Fld("y", "int")], [a]) == ["y: missing, no default"]
    assert C.can_read([C.Fld("y", "int", aliases=("x",))], [a]) == []
    assert C.compatible([C.Fld("y", "int")], [[a]], "NONE")[0]


def test_compatibility_table():
    assert C.compatibility_table() == [
        ("zone added to the time text", [True, True, True]),
        ("rename, nullable fields", [True, True, True]),
        ("rename, no default", [False, False, False]),
        ("rename with alias", [True, True, True]),
        ("eta as epoch millis", [False, False, False])]


def test_transitive_history():
    got = [[ok for ok, _ in res] for _, res in C.history_check()]
    assert got == [[True, True, True], [True, False, True]]


def test_four_ways_through_the_gateway():
    r = {n: C.scenario(mp, v) for n, mp, v in C.SCENARIOS}
    a, b = r["A July gateway"], r["B read the new name"]
    c, d = r["C contract v1, fail closed"], r["D contract v2 and parser"]
    assert a["ridgeway_tickets"] == 153 and a["no_appt"] == 2588
    assert (a["lost"], a["eta_wrong"], a["missed"]) == (153, 2588, 0)
    assert (b["lost"], b["wrong_text"], b["eta_wrong"], b["missed"]) == \
        (0, 153, 2588, 0)
    assert (c["held"], c["lost"], c["no_estimate"], c["missed"]) == \
        (2588, 153, 225, None)
    assert (d["lost"], d["extra"], d["eta_wrong"], d["missed"]) == \
        (0, 0, 0, 14)
    assert d["dropped"] == 1041


def test_contract_check_and_test_file():
    c = C.ridgeway_contract("2")
    m = M[0]
    assert c.check(C.payload(m, 1)) == (["status_time: no offset",
                                         "eta: no offset",
                                         "appointment_window_start: "
                                         "no offset"], [])
    v, extra = c.check(C.payload(m, 2, phone=True))
    assert v == [] and extra == ["driver_mobile"]
    bad, kinds, phones = C.sample_report(C.ridgeway_samples(), c)
    assert (bad, phones) == (10, 158) and set(kinds.values()) == {10}


def test_contract_cards():
    a = C.contract_cards("8 September")
    assert sum(len(x.gaps()) for x in a) == 15 and a[0].owner is None
    b = C.contract_cards("30 September")
    assert [x.gaps() for x in b] == [[], [], [], ["change"]]


def test_q02_validation_and_offer():
    act = C.actual_arrivals(M)
    v = C.validate(M, act)
    assert {c: (n, med, round(s, 3)) for c, (n, med, s) in v.items()} == {
        "Lakeshore Line": (225, 8, 0.893),
        "Ridgeway Haulage": (225, 9, 0.907),
        "Prairie Express": (225, 18, 0.711),
        "Kestrel Freight": (225, 9, 0.911)}
    assert C.offer(v)["Prairie Express"] is False
    bad = C.validate(C.replay("renamed")[0], act)[C.RIDGEWAY]
    assert (bad[1], bad[2]) == (300, 0.0)


def test_drafted_contract_says_only_the_schema():
    v1 = [C.payload(m, 1) for m in M if m.carrier == C.RIDGEWAY][:50]
    said, ndt, fail = C.grade_draft(C.draft_contract(v1), v1)
    assert (said, ndt, fail) == (["schema"], 3, 150)


def test_harrow_and_saltmarsh():
    assert C.dbt_contract_check(C.REV_COLUMNS, C.REV_COLUMNS) == []
    assert C.dbt_contract_check(C.REV_COLUMNS, C.REV_COLUMNS[:2]) == \
        ["removed order_total", "removed ordered_at"]
    truth, got, gap = C.harrow_tax_change()
    assert round(gap) == 49025 and gap > C.TOLERANCE
    rows, bad = C.saltmarsh_test()
    assert (rows, len(bad)) == (1200, 4)
    assert len(C.SALTMARSH_CONTRACT.splitlines()) == 13


def test_ch11_outputs_match_pinned(capsys):
    import pathlib
    from westbrook_kit import ch11, ch11_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch11.main()
    lab = capsys.readouterr().out
    ch11_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch11_{name}_output.txt"
        if pinned.exists():
            assert out == pinned.read_text()
    assert "D contract v2 and parser       0    0          0         0" \
        in lab
    assert "gap $49,025" in ex
