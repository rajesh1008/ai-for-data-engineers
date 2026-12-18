"""Chapter 1 lab tests. These pin the numbers quoted in the chapter text, so a
change to the fixtures that would silently change the book fails CI instead."""
from westbrook_kit import fixtures as fx
from westbrook_kit.capability_map import TASKS, classification_baseline, method_counts, rule_classifier
from westbrook_kit.freshness import content_check, partition_date_check
from westbrook_kit.scrub import context_scrub, naive_scrub, score
from westbrook_kit.shipment_answer import governed_answer, lake_answer, on_time_figures

SHIPS = fx.make_shipments()
TMS = [{"shipment_id": s.shipment_id, "customer": s.customer, "promised_date": s.promised_date,
        "status": s.status, "delivered_date": s.delivered_date} for s in SHIPS]
LAKE = fx.lake_copy(SHIPS)
LOG = fx.load_log()
DOCS = fx.make_documents(SHIPS)


def test_fixtures_are_deterministic():
    assert [s.shipment_id for s in fx.make_shipments()][:3] == ["WB-260000", "WB-260001", "WB-260002"]
    assert fx.make_documents(fx.make_shipments())[17].text == DOCS[17].text


def test_partition_check_passes_but_content_check_fails():
    assert partition_date_check(LOG, fx.AS_OF).passed
    c = content_check(LOG, fx.AS_OF)
    assert not c.passed and "lag 9 day(s)" in c.detail


def test_lake_figure_differs_from_system_of_record():
    tms_rate, _, _ = on_time_figures(TMS, "Halvorsen Home", fx.AS_OF)
    lake = lake_answer(LAKE, "Halvorsen Home", fx.AS_OF)
    assert round(tms_rate, 3) == 0.917 and round(lake.on_time_rate, 3) == 0.417
    assert lake.route == "served"  # the naive path serves the stale figure


def test_governed_answer_blocks_and_names_owner():
    g = governed_answer(LAKE, TMS, LOG, "Halvorsen Home", fx.AS_OF)
    assert g.route == "blocked" and g.on_time_rate is None and "Erik Lundgren" in g.note


def test_naive_scrubber_destroys_references():
    s = score("naive", naive_scrub, DOCS)
    assert s.recall == 1.0 and s.references_destroyed == 50 and round(s.precision, 3) == 0.805


def test_context_scrubber_fails_on_holdout_format():
    hold = fx.make_holdout_documents(SHIPS)
    assert score("ctx", context_scrub, DOCS).references_destroyed == 0
    assert score("ctx", context_scrub, hold).references_destroyed == 60


def test_rules_leave_a_residue_and_make_mistakes():
    b = classification_baseline(DOCS)
    assert (b.resolved, b.records) == (193, 240)
    assert round(b.accuracy_on_resolved, 3) == 0.948
    assert rule_classifier("BILL 0F LAD1NG No. 1") is None


def test_every_task_has_a_method_class():
    assert all(cls in "DMHN" for _, _, cls, _ in TASKS)
    assert method_counts() == {"D": 2, "M": 6, "H": 2, "N": 2}


def test_ch01_exercises_numbers(capsys):
    from westbrook_kit import ch01_exercises
    ch01_exercises.main()
    out = capsys.readouterr().out
    assert "stalled  2d  partition=PASS  content=FAIL  lake  91.7%  gap   0.0 pts" in out
    assert "stalled  9d  partition=PASS  content=FAIL  lake  41.7%  gap  50.0 pts" in out
    assert "night 5: content=PASS  trailing=PASS (median 944)  lagged=FAIL (median 2019)" in out
    assert "held-out set B (EDI, unseen)         precision=0.500 recall=1.000 references_destroyed=60" in out
    assert "email rule first: resolved 193/240, correct 193, accuracy 1.000" in out
    assert "overall 95% needs 35.0 of 47 residue correct -> model accuracy 74.5%" in out
