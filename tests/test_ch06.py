"""Pins every Chapter 6 number quoted in the book. No model is called: the April deliveries are a
synthetic record with planted counts, and the register and the definitions checker are real code."""
from westbrook_kit import register as R


def _d(reg, did):
    return next(d for t in reg.values() for d in t.definitions if d.did == did)


def test_april_counts():
    w = R.build_april()
    assert len(w) == 3050
    assert sum(d.customer == "Pellham Foods" for d in w) == 1840
    assert sum(d.customer_caused for d in w) == 68


def test_on_time_under_each_definition():
    w, reg = R.build_april(), R.build_register()
    got = {(c, did): R.figure(w, c, _d(reg, did)) for c, did in
           [("Pellham Foods", "OT-SC"), ("Pellham Foods", "OT-v2"), ("Pellham Foods", "OT-P"), ("Pellham Foods", "OT-PSP"),
            ("Halvorsen Home", "OT-SC"), ("Halvorsen Home", "OT-v2"), ("Halvorsen Home", "OT-H")]}
    assert got == {("Pellham Foods", "OT-SC"): (1718, 1840), ("Pellham Foods", "OT-v2"): (1718, 1794),
                   ("Pellham Foods", "OT-P"): (1704, 1794), ("Pellham Foods", "OT-PSP"): (1636, 1840),
                   ("Halvorsen Home", "OT-SC"): (1145, 1210), ("Halvorsen Home", "OT-v2"): (1145, 1188),
                   ("Halvorsen Home", "OT-H"): (1089, 1188)}


def test_credits():
    assert R.credit("Pellham Foods", 100 * 1636 / 1840) == (3, 4.5, 127800)
    assert R.credit("Halvorsen Home", 100 * 1089 / 1188) == (1, 2.0, 39200)
    assert R.credit("Pellham Foods", 100 * 1704 / 1794) == (0, 0.0, 0)


def test_opening_delivery():
    o = R.OPENING
    assert o["pod_signed"][:10] == o["tms_event"][:10] == o["requested"] < o["receipt_posted"][:10]


def test_register_shape_and_conflicts():
    w, reg = R.build_april(), R.build_register()
    defs = [d for t in reg.values() for d in t.definitions]
    assert (len(reg), len(defs)) == (6, 19)
    assert [t.term for t in reg.values() if t.steward not in R.WESTBROOK_PEOPLE] == ["exception"]
    cs = R.conflicts(reg, w, "2026-05-22")
    assert len(cs) == 17
    assert ("delivered", "DEL-1", "DEL-2", "26 April deliveries change status") in cs
    assert ("on time", "OT-P", "OT-PSP", "76 April deliveries change status") in cs


def test_checker_verdicts():
    reg = R.build_register()
    res = {a.aid: R.check(a, reg) for a in R.artefacts()}
    assert [k for k, v in res.items() if not v] == ["A3", "A7", "A8"]
    assert [f.split()[0] for f in res["A1"]] == ["S2", "S5"]
    assert res["A4"] == ["S4 OT-v1 is superseded on 2026-05-22"]
    assert res["A5"][0].startswith("S3 'delivered' has 2 definitions")
    assert res["A6"] == ["S2 'exception' has no named steward", "S2 EX-2 has no named owner"]
    assert res["A9"][0].startswith("S6 Halvorsen receiving advice (EDI) last loaded 2026-05-19 07:05 (74 h")


def test_ch06_exercise_output(capsys):
    from westbrook_kit import ch06_exercises as e
    e.main()
    out = capsys.readouterr().out
    assert "Pellham Foods   on time on both 1,698; contract only 6; scorecard only 20; neither 116" in out
    assert "Pellham's programme: 1,693 of 1,840 on time by receipt to reach 92.0%; April had 1,636, 57 short" in out
    assert "as of 2026-05-21 09:00: REFUSE  S6" in out
    assert "version 3: PASS" in out and "version 4: REFUSE" in out
    assert "exception  Pellham Foods   not ready: no steward" in out


def test_single_definition_is_still_checked():
    """An artefact that names no definition, where exactly one is in force, is checked as if it named it."""
    reg = R.build_register()
    ok = R.Artefact("T1", "credit field, unnamed", "operations", [R.Use("credit-bearing field")])
    assert R.check(ok, reg) == []
    late = R.Artefact("T2", "credit field, unnamed, a day later", "operations", [R.Use("credit-bearing field")],
                      as_of="2026-05-23 09:00")
    assert R.check(late, reg) == ["S6 Contract register last loaded 2026-05-21 17:30 (40 h; allowed 24 h)"]
