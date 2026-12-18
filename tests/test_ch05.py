"""Pins every Chapter 5 number quoted in the book. No model is called: the week of PODs is a
synthetic record of outcomes, and the ledger, the status rules and the board-pack check are real code."""
from westbrook_kit import ledger as G

AS_OF = "2026-05-08"


def test_week_counts_and_the_eight_numbers():
    w = G.build_week()
    assert len(w) == 2600 and sum(bool(r.rejected) for r in w) == 104
    got = [(a, b) for _, a, b in G.definitions(w)]
    assert got == [(2256, 2496), (2256, 2600), (9709, 9984), (4821, 4992), (451, 452), (2256, 12000),
                   (2256, 27692), (1173, 23571)]
    routed = sum(f.route == "routed" for r in w for f in r.fields.values())
    wrong_acc = sum(f.route == "accepted" and not f.right for r in w for f in r.fields.values())
    assert (routed, wrong_acc) == (275, 11)


def test_sites_differ():
    w = G.build_week()
    chi = {lab[0]: (a, b) for lab, a, b in G.definitions(w, "CHI11")}
    jol = {lab[0]: (a, b) for lab, a, b in G.definitions(w, "JOL")}
    assert chi["A"] == (1404, 1536) and jol["A"] == (852, 960)
    assert chi["E"] == (304, 304) and jol["E"] == (147, 148)


def test_trace_has_four_documents_and_three_changes_of_word():
    assert len(G.TRACE) == 4
    assert "90.4% STP" in G.TRACE[1][3] and "accuracy" in G.TRACE[2][3] and "live at 90% accuracy" in G.TRACE[3][3]


def test_recorded_status_never_exceeds_evidence():
    L = G.build_ledger()
    assert all(G.supported_status(c, AS_OF, L) == c.status for c in L.values())
    meas = [c.status for c in L.values() if c.kind == "measurement"]
    assert [meas.count(s) for s in G.STATUSES] == [7, 1, 2, 1, 2]


def test_slide_as_drafted_is_refused_line_by_line():
    L = G.build_ledger()
    res = {cid: G.board_check(cid, line, L, AS_OF) for cid, line in G.ORIGINAL_SLIDE}
    assert all(res.values())
    assert [f.split()[0] for f in res["C01"]] == ["B1", "B4", "B4", "B5", "B6"]
    assert res["C03"] == ["B1 a forecast needs grade A or B lines only and the word 'forecast'"]
    assert any("valid extraction" in f for f in res["C04"])


def test_restated_slide_passes():
    L = G.build_ledger()
    assert all(not G.board_check(cid, line, L, AS_OF) for cid, line in G.restated_slide(L))
    assert "86.8% of 2,600 scanned PODs" in L["C14"].text and "0.04% to 1.24%" in L["C14"].text
    assert "5.0% of Westbrook's keying minutes" in L["C15"].text


def test_moves_and_demotion():
    import copy, pytest
    L = G.build_ledger()
    with pytest.raises(ValueError):
        G.move(copy.deepcopy(L["C06"]), G.PROD, "case study", "Aidan Dunleavy", AS_OF)
    with pytest.raises(ValueError):
        G.move(copy.deepcopy(L["C11"]), G.TESTED, "results sheet", "Luc Moreau", AS_OF)
    c14 = copy.deepcopy(L["C14"]); c14.evidence[0].monitor_last_check = "2026-04-29"
    assert G.supported_status(c14, AS_OF, dict(L, C14=c14)) == G.TESTED


def test_audit_arithmetic():
    lo, hi = G.wilson(1, 452)
    assert (round(100 * lo, 2), round(100 * hi, 2)) == (0.04, 1.24)
    assert G.audit_needed(1 - 0.9991) == 3328
    assert round(100 * G.zero_error_upper(226), 2) == 1.32


def test_ch05_exercise_output(capsys):
    from westbrook_kit import ch05_exercises as e
    e.main()
    out = capsys.readouterr().out
    assert "transformation office: 90.4% x PODs' share of documents 43.3% = 39.2% (rounded to 40%)" in out
    assert "keying minutes no longer needed / all keying minutes: 1,173 / 23,571 = 5.0%" in out
    assert "auditing 10% of straight-through PODs:   226 dates a week -> 15 weeks with no error found" in out
    assert "C11 demonstration -> tested on our records: refused (Luc Moreau is not a named Westbrook person)" in out
    assert "rewrite 2: REFUSE  B4" in out and "rewrite 3: PASS" in out
