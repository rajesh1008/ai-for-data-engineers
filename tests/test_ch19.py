"""Pins the mechanisms behind every Chapter 19 number. No model,
speech recogniser or face detector is called; every message,
recording, photograph and rate is invented."""
from westbrook_kit import ch19 as L
from westbrook_kit import ch19_exercises as X
from westbrook_kit import dockphotos as D
from westbrook_kit import mailthreads as MT
from westbrook_kit import voicenotes as N


def test_relay_duplicates_share_a_message_id():
    _, inbox, msgs = L.mail()
    assert len(inbox) - len(msgs) == 31
    assert len({m.mid for m in msgs}) == len(msgs)


def test_threading_by_headers_splits_and_subject_merges():
    ths, _, msgs = L.mail()
    assert MT.score(MT.thread_by(msgs, True, False, False), ths) == \
        (219, 0, 21)
    assert MT.score(MT.thread_by(msgs, True, True, False), ths) == \
        (129, 5, 0)
    assert MT.score(MT.thread_by(msgs, True, True, True), ths) == \
        (234, 1, 4)


def test_hand_thread_exercise():
    msgs = X.five_messages()
    g = MT.thread_by(msgs, True, True, True)
    assert sorted(len(x) for x in g) == [1, 4]
    assert len(MT.thread_by(msgs, True, True, False)) == 1


def test_strip_quotes_keeps_only_new_text():
    body = "Any update?\n\nOn 14 Dec 2026 09:00, a wrote:\n> 3 pallets"
    assert MT.strip_quotes(body) == "Any update?"


def test_latest_customer_count_survives_corrections():
    ths, _, _ = L.mail()
    corr = [t for t in ths if len(t.pallets) > 1]
    assert len(corr) == 48
    assert all(MT.count_latest_customer(t) == t.pallets[-1]
               for t in ths)
    assert sum(MT.count_last_in_body(t) == t.pallets[-1]
               for t in corr) == 13


def test_wer_counts_each_kind_of_error():
    assert N.wer("a b c d".split(), "a x c d e".split()) == (1, 0, 1, 4)
    assert N.wer("a b c".split(), "a c".split()) == (0, 1, 0, 3)
    assert N.wer([], []) == (0, 0, 0, 0)


def test_invented_words_lie_in_silence_and_are_confident():
    ns, trs = L.notes()
    c = L.checks(ns, trs)
    assert c["invented"] == 27 and c["invented_low"] == 0
    for n in ns:
        for w in N.evidence(trs[n.nid], n):
            assert w[1] > n.speech_end and w[3] >= 0.80


def test_every_wrong_reference_fails_the_order_lookup():
    ns, trs = L.notes()
    c = L.checks(ns, trs)
    assert c["ref_wrong"] == c["ref_caught"] == 45


def test_photo_clocks_need_the_record():
    ps, seals = L.photos()
    assert sum(D.placed(p, seals, D.read_time(p)) for p in ps) == 519
    sh = D.clock_shifts(ps, seals)
    assert sh == {"D13": -360, "D14": 46}
    assert all(D.placed(p, seals, D.read_time(p, device_shift=sh))
               for p in ps)


def test_crops_lose_metadata_but_the_record_keeps_it():
    st = L.store()
    crops = [e for e in st.ent.values() if e.kind == "crop"]
    assert len(crops) == 44
    for e in crops:
        assert any(st.ent[a].attrs.get("exif")
                   for a in st.ancestors(e.eid))


def test_masking_policies_are_ordered_and_blur_is_reversible():
    ps, _ = L.photos()
    shown = {k: sum(bool(D.mask(p, pol)["shown"]) for p in ps)
             for k, pol in L.POLICIES.items()}
    assert shown["A whole photo"] >= shown["B boxes, no pad"] >= \
        shown["C boxes, pad 40"] >= shown["D crop + boxes"] == 23
    blur = sum(len(D.mask(p, L.POLICIES["E crop + blur"])["reversible"])
               for p in ps)
    assert blur == 125


def test_erasure_finds_recordings_by_record_not_by_text():
    ns, trs = L.notes()
    st = L.store()
    mine = [n for n in ns if n.driver.pid == 65]
    rec = [e for e in st.ent.values() if e.kind == "audio" and
           e.attrs.get("driver") == 65]
    srch = [n for n in mine
            if any(w[0] == n.driver.first for w in trs[n.nid])]
    assert len(mine) == len(rec) == 19 and len(srch) == 7
