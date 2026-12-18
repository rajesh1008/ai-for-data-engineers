"""Pins every Chapter 16 number quoted in the book. No model is called:
the pages are Chapter 15's seeded fixture; the extractor is a stand-in
with assumed error rates; the records are built from the answer key and
damaged on purpose; the checks, verdicts and arithmetic are real
code."""
import datetime as dt
import pathlib

from westbrook_kit import ch15 as C15
from westbrook_kit import ch16 as C
from westbrook_kit import extraction as X
from westbrook_kit import intake as I
from westbrook_kit import sor
from westbrook_kit import validation as V

DOCS = C.docs()
REC = C.records()


def test_check_digits_match_the_published_examples():
    assert X.iso6346_check("CSQU305438") == 3        # R432
    assert X.iso6346_ok("CSQU3054383")
    assert not X.iso6346_ok("CSQU3054388")
    assert X.gs1_check("629104150021") == 3          # R431
    assert X.gs1_check("62910415002") != 3


def test_check_digit_study_properties():
    rows = {(s, e): a / b for s, e, a, b in C.check_digit_study()}
    assert rows[("GS1 mod 10", "one digit changed")] == 1.0
    # pairs of digits five apart cannot be told apart by weights 3 and 1
    assert abs(rows[("GS1 mod 10", "two neighbours swapped")]
               - 8 / 9) < 0.01
    assert rows[("ISO 6346", "one digit changed")] < 1.0   # 0 and 10
    assert rows[("ISO 6346", "one letter changed")] < 0.95


def test_extraction_counts_and_schema_gap():
    assert len(DOCS) == 1066
    assert sum(len(d.fields) for d in DOCS) == 5542
    ok = [(d, f) for d in DOCS for f in d.fields.values()
          if not V.schema_errors(f.name, f.value)]
    wrong = sum(not X.is_right(f, d.truth) for d, f in ok)
    assert (len(ok), wrong) == (5051, 129)
    assert all(f.defect for d in DOCS for f in d.fields.values()
               if f.defect == "header_fill" and f.name not in d.truth)


def test_the_extractor_is_deterministic_and_leaves_ch15_reads_alone():
    d = X.extract_file(C15.corpus()[3])
    e = X.extract_file(C15.corpus()[3])
    assert [{k: f.value for k, f in x.fields.items()} for x in d] == \
        [{k: f.value for k, f in x.fields.items()} for x in e]
    p = next(p for f in C15.corpus() for p in f.pages
             if p.doc_type == "proof_of_delivery" and p.lines
             and p.lines[-1].style == "hw")
    assert "03/04/26" in p.lines[-1].text        # chapter 15's constant
    assert X.page_view(p).lines[-1].text != p.lines[-1].text


def test_address_check_and_document_span():
    docs = DOCS
    pages = X.page_map(docs)
    swapped = [(d, f) for d in docs for f in d.fields.values()
               if f.defect == "cross_document"]
    assert len(swapped) == 18
    refused = [V.judge(d, f, pages, REC, ("address",)).reasons[0]
               for d, f in swapped]
    assert set(refused) == {"outside_document"}
    d, f = swapped[0]
    # chapter 15's check passes
    assert I.check_ref(f.ref, pages) is None


def test_dates_resolve_with_the_record_and_not_by_guessing():
    assert V.date_candidates("03/04/26") == [dt.date(2026, 3, 4),
                                             dt.date(2026, 4, 3)]
    assert V.date_candidates("13.4.26") == [dt.date(2026, 4, 13)]
    assert V.date_candidates("31/02/26") == []
    d, how = V.resolve_date("03/04/26", dt.date(2026, 4, 3))
    assert (d, how) == (dt.date(2026, 4, 3), "record")
    assert V.resolve_date("03/04/26")[1] == "convention"
    assert V.resolve_date("03/04/26", dt.date(2026, 6, 1))[1] == "held"
    n, amb, rt = C.date_study()
    assert (n, amb) == (191, 50)
    assert rt[("record", "ok")] == 50
    assert rt[("month first", "ok")] == 25


def test_identifier_space_density_and_repair_risk():
    a, b = C.density([d.truth["shipment"] for d in DOCS
                      if "shipment" in d.truth])
    s, sb = C.density([x.shipment_id for x in
                       C.F.make_shipments()])
    assert a < 0.01 and s > 0.3 and sb == 1.0
    fixed, wrong, nonb, ok, bad = C.repair_study()
    assert (fixed, wrong, bad) == (21, 4, 14)


def test_record_faults_and_collisions():
    from collections import Counter
    assert Counter(REC.fault.values()) == {
        "collision": 4, "keying": 20, "missing": 58, "paper": 18,
        "real": 12}
    assert (len(REC.orders), len(REC.loads), len(REC.billing)) == \
        (836, 106, 150)
    again = sor.build(DOCS)
    assert again.fault == REC.fault


def test_the_ladder():
    got = [C.tally(C.run(l, 0.9, 0.0, None, None, a))[:3]
           for n, l, a in C.LADDER]
    assert got == [(5542, 5049, 141), (5542, 4817, 51),
                   (5542, 5031, 123), (5542, 4379, 33),
                   (5542, 4061, 0), (5542, 4334, 1)]


def test_leave_one_out_and_repeated_mistakes():
    wrong = {L: C.tally(C.run(tuple(x for x in V.LAYERS if x != L)))[2]
             for L in V.LAYERS}
    assert wrong == {"address": 7, "format": 8, "record": 11,
                     "second": 33}
    w = [C.tally(C.run(V.LAYERS, 0.9, c))[2] for c in (0.0, 0.3, 0.6)]
    assert w == [1, 9, 17]
    f = [C.tally(C.run(("format", "address", "second"), 0.9, c))[2]
         for c in (0.0, 0.3, 0.6)]
    assert f == [11, 46, 80]


def test_the_one_wrong_value_is_inside_the_tolerance():
    res = C.run()
    bad = [(d, v) for d, v in res if v.status == "accept"
           and not v.right]
    assert len(bad) == 1
    d, v = bad[0]
    assert v.name == "weight" and v.notes
    got, want = int(v.value.replace(",", "")), int(
        d.truth["weight"].replace(",", ""))
    assert 0 < abs(got - want) <= 0.02 * want


def test_a_misread_key_strands_its_siblings():
    rt = C.route_table(C.run())
    assert rt[("review", "anchor read wrong")] == 122
    assert rt[("refuse", "read error")] == 18


def test_audit_bound_and_hours():
    assert abs(V.upper_bound(0, 300) - (1 - 0.05 ** (1 / 300))) < 1e-6
    assert round(V.upper_bound(0, 300), 4) == 0.0099
    assert V.upper_bound(1, 1000) > V.upper_bound(0, 1000)
    assert round(V.hours(3600, 20), 3) == 20.0


def test_ch16_outputs_match_pinned(capsys):
    from westbrook_kit import ch16, ch16_exercises
    qa = pathlib.Path(__file__).resolve().parents[2] / "qa"
    ch16.main()
    lab = capsys.readouterr().out
    ch16_exercises.main()
    ex = capsys.readouterr().out
    for name, out in (("lab", lab), ("exercises", ex)):
        pinned = qa / f"ch16_{name}_output.txt"
        if pinned.exists():
            assert out == pinned.read_text()
    assert "sample 598" in ex
