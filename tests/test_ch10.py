"""Pins every Chapter 10 number quoted in the book. No model is called:
the Joliet gate day, the carriers' estimates, the outages, the crash
and the app events are planted in seeded fixtures (streams.py); the
watermarks, windows, alert job, sinks and arithmetic are real code."""
from westbrook_kit import streams as S

A = S.gate_day()
M = S.estimate_day()
REF = S.run_alerts(M)


def test_the_gate_day():
    assert len(A) == 480 and sum(a.missed for a in A) == 53
    assert sum(a.cause == "no coverage" for a in A) == 24
    assert sum(a.cause == "gateway backlog" for a in A) == 18
    assert all(a.seen >= a.event for a in A)


def test_board_by_clock_differs_from_event_time():
    tr, pt = S.truth(A), S.by_processing_time(A)
    assert tr[780] == (53, 8) and pt[780] == (43, 6)
    assert tr[900] == (31, 4) and pt[900] == (54, 8)
    assert sum(pt[w] != tr[w] for w in tr) == 10
    assert sum(v[0] for v in tr.values()) == 480


def test_watermark_moves_with_slowest_carrier_and_never_back():
    wm = S.Watermark(bound=10)
    for i, c in enumerate(S.CARRIERS[:3]):
        wm.observe(c, 400 + i, 400 + i)
        assert wm.advance(400 + i) is None     # one carrier unseen
    wm.observe(S.CARRIERS[3], 500, 500)
    assert wm.advance(500) == 390
    wm.observe(S.CARRIERS[0], 300, 501)        # an old event
    assert wm.advance(501) == 390
    idle = S.Watermark(bound=10, idle=15)
    for c in S.CARRIERS:
        idle.observe(c, 400, 400)
    idle.observe(S.CARRIERS[0], 430, 430)
    assert idle.advance(430) == 420            # the others are idle


def test_five_strategies():
    got = {}
    for name, kw in S.STRATEGIES:
        e, d, p = S.event_windows(A, **kw)
        s = S.score(e, d, p, A)
        got[name[0]] = (s["dropped"], s["updates"], s["median_latency"],
                        s["max_latency"], s["peak_windows"], s["err"])
    assert got == {"A": (20, 0, 25, 120, 3, 20),
                   "B": (29, 0, 19, 31, 2, 29),
                   "C": (0, 0, 108, 128, 4, 0),
                   "D": (22, 0, 15, 120, 3, 22),
                   "E": (0, 22, 15, 120, 5, 0)}
    assert S.causes(S.event_windows(A, **S.STRATEGIES[1][1])[1]) == \
        {"gateway backlog": 12, "no coverage": 17, "other": 0}


def test_answers_carry_completeness():
    assert [S.answers(A, p) for p in S.POLICIES] == \
        [(45, 24, 0), (45, 16, 0), (27, 3, 18)]


def test_estimate_stream_and_ordering():
    assert len(M) == 10354 and len({m.load for m in M}) == 900
    assert len({(m.load, m.sent) for m in M}) == 9961
    assert (len(REF), sum(t.kind == "late" for t in REF)) == (571, 438)
    assert S.compare(S.run_alerts(M, order="received"), REF) == (12, 4)
    assert S.compare(S.run_alerts(M), REF) == (0, 0)


def test_crash_and_sinks():
    got = {k: S.effects(S.run_with_crash(M, 649, k), REF)
           for k in S.SINKS}
    assert [got[k]["extra"] for k in S.SINKS] == [238, 12, 12, 0, 0]
    assert got["none"]["lost"] == 9
    assert got["plain"]["worded_twice"] == 12
    assert (got["outbox"]["median_delay"],
            got["outbox"]["max_delay"]) == (6, 10)
    assert got["key"]["tickets"] == 571


def test_idempotency_key_comes_from_input_not_text():
    m = M[0]
    a = S.Ticket(m.load, "late", m.eta, m.sent, 600,
                 S.draft_text(m, "late", 1, 600))
    b = S.Ticket(m.load, "late", m.eta, m.sent, 603,
                 S.draft_text(m, "late", 2, 603))
    assert a.text != b.text and a.key == b.key
    desk = S.TicketDesk("key")
    desk.raise_ticket(a, 600)
    desk.raise_ticket(b, 603)
    assert len(desk.rows) == 1


def test_state_ttl():
    assert S.ttl_sweep(M) == [(60, 622, 53, 2, 12),
                              (240, 571, 0, 0, 272),
                              (None, 571, 0, 0, 900)]


def test_stream_cards():
    a = S.stream_cards("20 July")
    assert sum(len(c.gaps()) for c in a) == 9
    assert a[1].owner is None and "owner" in a[1].gaps()
    b = S.stream_cards("4 September")
    assert [c.gaps() for c in b] == [[], ["replay"], []]


def test_replay_grading_and_sessions():
    tr = S.truth(A)
    for seed in (1, 2, 3):
        B = S.redeliver(A, seed)
        ev = S.latest(S.event_windows(B, **S.STRATEGIES[4][1])[0])
        assert all(ev[w] == tr[w] for w in tr)
        pt = S.by_processing_time(B)
        assert sum(pt[w] != tr[w] for w in tr) == 11
    e = S.pantry_events()
    assert S.sessions(e) == (1789, 456)
    assert S.sessions(e, clock="seen") == (2131, 456)
    assert S.saltmarsh_recompute()["rows_read"] == 252396


def test_ch10_outputs_match_pinned(capsys):
    import pathlib
    from westbrook_kit import ch10, ch10_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch10.main()
    lab = capsys.readouterr().out
    ch10_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch10_{name}_output.txt"
        if pinned.exists():
            assert out == pinned.read_text()
    assert "A wait for every carrier      20" in lab
    assert "10:49        238      12      12       0       0" in ex
