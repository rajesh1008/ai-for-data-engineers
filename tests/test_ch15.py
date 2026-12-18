"""Pins every Chapter 15 number quoted in the book. No model is called:
the pages are seeded fixtures (pagecorpus.py); the OCR is a stand-in
with assumed error rates; the triage, classifier, splitter, provenance
check, intake queue and router are real code."""
from collections import Counter

from westbrook_kit import ch15 as C
from westbrook_kit import docclass as D
from westbrook_kit import intake as I
from westbrook_kit import lm
from westbrook_kit import pagecorpus as P

FILES = C.corpus()
PAGES = C.pages()


def test_corpus_counts_determinism_and_rescans():
    assert (len(FILES), len(PAGES)) == (600, 1534)
    assert sum(p.doc_page == 1 for p in PAGES) == 1238
    kinds = Counter(p.kind for p in PAGES)
    assert kinds == {"born_digital": 646, "scan_text_layer": 253,
                     "image_only": 635}
    again = P.make_corpus(**C.TEST)
    assert [f.sha() for f in again] == [f.sha() for f in FILES]
    g = P.rescan(FILES[0], 2)       # same paper, different bytes
    assert g.content_id == FILES[0].content_id
    assert g.sha() != FILES[0].sha()


def test_born_digital_pages_are_read_exactly_and_scans_are_not():
    bd = next(p for p in PAGES if p.kind == "born_digital")
    assert [w.text for w in P.ocr_page(bd).words] == \
        [w.text for w in P.truth_words(bd)]
    wa = C.word_accuracy()
    ok = {b: wa[(b, "all")][0] / wa[(b, "all")][1]
          for b in ("good", "fair", "poor")}
    assert ok["good"] > ok["fair"] > ok["poor"]
    assert wa[("good", "handwritten")][0] / \
        wa[("good", "handwritten")][1] < 0.7


def test_text_layer_triage_counts():
    rows = C.layer_study()
    assert len(rows) == 253
    assert sum(r[1] >= 0.95 for r in rows) == 60
    assert sum(r[3] == "layer" for r in rows) == 30
    empty = P.OcrPage([], "mfp-firmware", "1")
    junk = P.OcrPage([P.Word("#%~|", (0, 0, 1, 1))] * 20, "x", "1")
    assert I.layer_trust(empty) == 0.0 and I.layer_trust(junk) == 0.0


def test_confidence_misses_digit_errors_more_often():
    rel = C.reliability()
    for k, want in (("words", (1164, 139)), ("digits", (355, 115))):
        bad = sum(x[1] - x[0] for x in rel[k])
        hid = sum(x[1] - x[0] for x in rel[k][8:])
        assert (bad, hid) == want
    assert 115 / 355 > 139 / 1164


def test_rules_resolve_most_pages_and_one_rule_misfiles_a_class():
    res = C.classify_all(FILES)
    c = Counter(h for *_, h, _ in res)
    assert (c["rule"], c["model"], c["review"]) == (1218, 316, 0)
    wrong = Counter((y, l) for _, y, l, h, _ in res
                    if h == "rule" and y != l)
    assert wrong == {("rate_confirmation", "bill_of_lading"): 54}
    reads = [(p, I.read_page(p)[0]) for f in FILES for p in f.pages]
    for lines, (resolved, bad) in {1: (1094, 0), 2: (1164, 0),
                                   3: (1218, 54)}.items():
        n = w = 0
        for p, o in reads:
            lab, _ = D.rule_classify(o, scan_lines=lines)
            n += bool(lab)
            w += bool(lab) and lab != D.page_label(p)
        assert (n, w) == (resolved, bad)


def test_a_damaged_header_still_matches_within_one_edit():
    o = P.OcrPage([P.Word(t, (50.0 + i * 40, 56.0, 80.0 + i * 40, 67.0))
                   for i, t in enumerate(["BILL", "0F", "LAD1NG", "No.",
                                          "BL123456"])], "x", "1")
    assert D.rule_classify(o) == ("bill_of_lading", "header")
    assert D.rule_classify(o, tolerance=0)[0] is None


def test_threshold_trades_coverage_for_accuracy():
    nc = P.make_corpus(**C.NEWCUST)
    scored = C.scored_model_path(FILES) + C.scored_model_path(nc)
    sw = D.sweep(scored, [0.5, 0.7, 0.9, 0.99])
    got = [(t, round(100 * k, 1), round(100 * a, 1)) for t, k, a in sw]
    assert got == [(0.5, 89.3, 76.1), (0.7, 74.1, 85.0),
                   (0.9, 62.6, 97.6), (0.99, 60.0, 99.8)]
    _, ece = D.calibration(scored)
    assert round(ece, 3) == 0.164


def test_stream_splitting_headers_versus_marker_and_id():
    nc = P.make_corpus(**C.NEWCUST)
    assert C.split_study(FILES, False)[3] == 600
    assert C.split_study(FILES, True)[3] == 600
    h = C.split_study(nc, False)
    i = C.split_study(nc, True)
    assert (h[0], h[2], h[3]) == (264, 150, 121)
    assert (i[0], i[2], i[3]) == (398, 16, 185)


def test_coordinate_conventions_round_trip_and_a_flipped_origin_fails():
    nb = (0.1, 0.2, 0.3, 0.25)
    for conv in ("px_tl", "ratio_tl", "pt_bl"):
        b = I.from_norm(nb, 612.0, 792.0, conv)
        back = I.to_norm(b, 612.0, 792.0, conv)
        assert all(abs(x - y) < 1e-9 for x, y in zip(nb, back))
    whole = I.to_norm((0, 0, 612, 792), 612, 792, "pt_bl")
    assert whole == (0, 0, 1, 1)
    assert I.to_norm((0, 700, 100, 780), 612, 792, "pt_bl")[1] < 0.02


def test_provenance_check_refuses_by_reason():
    cands = I.candidates(FILES)
    idx = {(f.sha(), p.page_no): P.ocr_page(p)
           for f in FILES for p in f.pages}
    res = Counter((pl, I.check_ref(r, idx) or "passed")
                  for r, t, pl in cands)
    assert len(cands) == 400
    assert res[("none", "passed")] == 340
    assert res[("no_locator", "no_page")] == 18
    assert res[("rewritten", "text_mismatch")] == 14
    assert res[("wrong_line", "text_mismatch")] == 11
    assert sum(v for (a, b), v in res.items() if b != "passed") == 59
    honest = [(r, t) for r, t, pl in cands if pl == "none"]
    assert sum(r.value != t for r, t in honest) == 25


def test_second_reader_finds_misreads_the_box_check_cannot():
    cands = I.candidates(FILES)
    pg = {(f.sha(), p.page_no): p for f in FILES for p in f.pages}
    caught = held = 0
    for r, t, pl in cands:
        if pl != "none":
            continue
        s = I.second_read(pg[(r.file_sha, r.page_no)], r)
        differ = P.norm(s) != P.norm(r.value)
        caught += differ and r.value != t
        held += differ and r.value == t
    assert (caught, held) == (24, 18)


def test_intake_dedupes_holds_and_replays_to_the_same_state():
    arr = P.make_arrivals(FILES)
    assert Counter(h for _, h in arr) == {"original": 600,
                                          "exact_resend": 19,
                                          "rescan": 13}
    q = I.Intake(k=6)
    st = Counter((h, q.arrive(f, h)) for f, h in arr)
    assert st[("exact_resend", "exact_duplicate")] == 19
    assert st[("rescan", "probable_duplicate")] == 8
    assert st[("original", "rescan_requested")] == 17
    d = q.digest()
    for f, h in arr:
        q.arrive(f, h)
    assert q.digest() == d and len(q.log) == 2 * len(arr)
    study = I.dup_study(arr)
    assert [(r[0], r[1], r[2], r[3]) for r in study] == [
        (3, 263, 30, 26), (6, 328, 30, 26),
        (10, 1798, 32, 28), (16, 16960, 32, 28)]
    assert all(r[3] == r[4] for r in study)


def test_routing_and_volumes():
    rt = I.route_pages(FILES)
    rc = Counter(path for _, path, _ in rt)
    assert rc == {"layer": 676, "ocr": 799, "ocr_rotated": 24,
                  "rescan": 35}
    assert sum(v for *_, v in rt) == 149
    assert lm.visual_tokens(2550, 3300)[0] == 1496


def test_ch15_outputs_match_pinned(capsys):
    import pathlib
    from westbrook_kit import ch15, ch15_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch15.main()
    lab = capsys.readouterr().out
    ch15_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch15_{name}_output.txt"
        if pinned.exists():
            assert out == pinned.read_text()
    assert "planted rewritten   -> text_mismatch" in lab
    assert "at k 10: keeps 28 of 32" in ex


def test_every_page_sent_for_a_rescan_in_the_month_is_a_blank_sheet():
    paths = [(p, I.read_page(p)[1]) for f in FILES for p in f.pages]
    empty = [p for p, path in paths if path == "rescan"]
    assert len(empty) == 35
    assert all(p.doc_type == "blank" and not p.lines for p in empty)
