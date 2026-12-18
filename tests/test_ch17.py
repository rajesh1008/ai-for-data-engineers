"""Pins every Chapter 17 number quoted in the book. No model is
called: the pages are Chapter 15's seeded fixture, the personal data
is invented and planted with an answer key, the lm stand-in reads that
key at assumed rates, and the patterns, list, tagger, redaction
geometry, leak test and arithmetic are real code."""
import datetime as dt

from westbrook_kit import ch16 as C16
from westbrook_kit import ch17 as L
from westbrook_kit import detect as D
from westbrook_kit import pagecorpus as P
from westbrook_kit import personal as PE
from westbrook_kit import redact as R
from westbrook_kit import rights as RT
from westbrook_kit import validation as V

PDS = L.pds()


def _w(text):
    return [P.Word(t, (0, 0, 1, 1)) for t in text.split(" ")]


def test_luhn_and_the_fixture_licences():
    assert PE.luhn_ok("79927398713")                 # the textbook case
    assert not PE.luhn_ok("79927398714")
    assert all(PE.luhn_ok("".join(c for c in p.licence[1:]
                                  if c.isdigit()))
               for p in PE.PEOPLE)


def test_fixture_counts_and_alignment():
    assert len(C16.docs()) == 1066 and len(PDS) == 1100
    assert all(len(pd.labels) == len(L.words(pd)) for pd in PDS)
    assert sum(len(L.idents(pd)) for pd in PDS) == 3565
    assert all(d.page.file_id.endswith("#16") for d in C16.docs())
    assert all(pd.page.file_id.endswith("#17") for pd in PDS)


def test_patterns_context_rule_and_check_digit():
    ok = [(0, _w("Tel: 312-555-0143"))]
    ref = [(0, _w("Customer reference: 312-555-0143"))]
    assert D.patterns(ok) and not D.patterns(ref)
    bad = [(0, _w("Booking: S482-1309-1754"))]       # fails Luhn
    good = [(0, _w("DL No S482-1309-1753"))]         # passes
    assert PE.luhn_ok("48213091753") and not PE.luhn_ok("48213091754")
    assert not D.patterns(bad) and D.patterns(good)
    assert D.patterns(bad, strict=False)
    assert not D.patterns([(0, _w("Tel: 312-555-O143"))])
    assert D.patterns([(0, _w("Tel: 312-555-O143"))], fuzzy=True)


def test_list_near_match_and_tagger_cues():
    names = ["Dana Whitcombe"]
    line = [(0, _w("Contact: Dana Whitcomba"))]
    assert not D.listed(line, names) and D.listed(line, names, True)
    assert set(D.tagger([(0, _w("Driver: Quillon Yarrow"))])) == {1, 2}
    assert not D.tagger([(0, _w("Pickup at: Sterling Cold Storage"))])


def test_detector_pins():
    pins = {"patterns, strict": (1415, 1100),
            "list, near match": (1263, 1100),
            "tagger": (1680, 1100), "lm stand-in": (3340, 200),
            "stack of three": (3288, 214),
            "stack + lm, independent": (3524, 40),
            "stack + lm, 60% shared": (3374, 158)}
    for k, (caught, leaking) in pins.items():
        r = L.evaluate(L.DETECTORS[k])
        assert (r["caught"], r["leaking"]) == (caught, leaking), k
        assert r["n"] == 3565
    r = L.evaluate(L.DETECTORS["patterns, strict"])
    assert r["by"]["name"][0] == 0 and r["fp"] == 2370


def test_misses_follow_the_page_kind():
    k = L.by_kind()
    assert k["born_digital"] == (1403, 1430)
    assert k["image_only"] == (1432, 1619)
    assert sum(L.cause_table().values()) == 277


def _born(kind="proof_of_delivery"):
    return next(p for p in PDS if p.page.kind == "born_digital"
                and p.kind == kind and L.idents(p))


def test_redaction_modes_and_the_text_layer():
    pd = _born()
    w, fl = L.words(pd), L.stack(pd)
    n = len(w)
    ov = R.redact(pd, w, fl, "overlay")
    ex = R.redact(pd, w, fl, "excise")
    ra = R.redact(pd, w, fl, "raster")
    assert len(ov.layer) == n                      # live text remains
    assert len(ex.layer) == n - len(fl) and not ra.layer
    assert R.true_leaks(ov) and "meta-author" in R.true_leaks(ra)
    clean = R.redact(pd, w, L.stack_lm(pd), "raster", strip_meta=True)
    assert "meta-author" not in R.true_leaks(clean)


def test_drift_geometry_and_padding():
    pd = next(p for p in PDS if p.page.kind != "born_digital"
              and abs(p.page.skew) > 2.0)
    wd = L.words(pd)[0]
    assert R.drift(pd.page, wd) != 0
    from dataclasses import replace
    flat = replace(pd.page, skew=0.0)
    assert R.drift(flat, wd) == 0
    assert L.drift_causes(L.stack, 2.0) == (277, 118)
    assert L.drift_causes(L.stack, 5.0) == (277, 25)


def test_leak_modes_and_the_silent_rescan():
    o = L.leak_summary(L.stack, "overlay")
    r = L.leak_summary(L.stack, "raster")
    f = L.leak_summary(L.stack_lm, "raster", 5.0)
    assert (o["docs"], o["alarm"], o["blind"]) == (786, 668, 125)
    assert (r["docs"], r["alarm"], r["blind"]) == (261, 81, 187)
    assert (f["docs"], f["blind"]) == (54, 38)
    assert r["chan"].get("text layer", 0) == 0


def test_width_of_a_gap_names_the_signer():
    rows = {a: (n, alone) for a, n, alone, _ in L.width_study()}
    assert rows["signers on the dock list (5)"] == (5, 3)
    assert R.glyph_width("W") > R.glyph_width("i")


def test_deadlines_tokens_and_linkage():
    d = dt.date
    assert RT.due_date(d(2026, 1, 31), "gdpr") == d(2026, 2, 28)
    assert RT.due_date(d(2026, 11, 27), "ccpa") == d(2027, 1, 11)
    assert RT.due_date(dt.date(2026, 11, 27), "ccpa", True) == \
        dt.date(2027, 2, 25)
    assert RT.token("(312) 555-0143") == RT.token("312.555.0143")
    assert RT.token("312-555-0143") != RT.token("312-555-0144")
    phones = sorted({p.phone for p in PE.PEOPLE})
    assert len(RT.reverse_hashes({RT.plain_hash(p) for p in phones})) \
        == 120
    assert len(RT.reverse_hashes({RT.token(p) for p in phones})) == 0
    rows = L.pod_rows()
    assert len(rows) == 327
    u = RT.unique_share(rows, ("customer", "date"))[0]
    assert round(u, 3) == .083
    assert round(RT.unique_share(rows, ("customer", "date",
                                        "pieces"))[0], 3) == .899
    assert L.join_study() == (119, 54, 86)


def test_erasure_soft_hard_and_resend():
    texts = {pd.page.doc_id: " ".join(w.text for w in L.words(pd))
             for pd in PDS}
    from collections import Counter
    cnt = Counter(p for pd in PDS for p in L.printed(pd))
    per = PE.PEOPLE[cnt.most_common(1)[0][0]]
    soft = RT.Stores(texts, L.TODAY)
    n, last = soft.erase(per, True, hard_index=False)
    assert n == 105 and len(soft.hits(per)) == 21
    hard = RT.Stores(texts, L.TODAY)
    hard.erase(per, True, hard_index=True)
    assert len(hard.hits(per)) == 0
    assert sum(hard.backup_hits(per).values()) == 63
    assert last == dt.date(2027, 1, 3)
    back = sum(hard.reingest(per, pd.page.doc_id, texts[pd.page.doc_id])
               for pd in PDS if per.pid in L.printed(pd))
    assert back == 4


def test_audit_bounds_reuse_chapter_16():
    assert round(V.upper_bound(0, 300), 4) == 0.0099
    assert round(V.upper_bound(0, 598), 4) == 0.0050
    assert V.upper_bound(47, 1000) > 0.047


def test_heldout_references_pin():
    from westbrook_kit import ch17 as L
    assert L.heldout_references() == (200, 200, 200, 160)


def test_ch17_outputs_match_pinned(capsys):
    import pathlib
    from westbrook_kit import ch17, ch17_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch17.main()
    lab = capsys.readouterr().out
    ch17_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch17_{name}_output.txt"
        assert out == pinned.read_text()
    assert "clean pages for a 1% bound 299" in ex
