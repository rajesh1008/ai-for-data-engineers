"""Pins every Chapter 3 number quoted in the book. Model behaviour comes from the deterministic
stand-in; the optional tiktoken test pins the real-tokeniser output and is skipped without it."""
import pytest

from westbrook_kit import lm
from westbrook_kit import pods as P


def test_bpe_is_deterministic_and_learns_frequent_pieces():
    merges = lm.train_bpe(lm.training_texts(), n_merges=300)
    assert merges == lm.train_bpe(lm.training_texts(), n_merges=300)
    assert merges[:3] == [("e", "r"), ("o", "o"), (" ", "W")]
    toks = lm.encode(P.POD_0388.splitlines()[7][5:], merges)
    assert len(toks) == 37 and "Received" in toks and " T" in toks          # a known word whole, a new name in pieces
    assert len(lm.encode(P.POD_0388, merges)) == 340
    assert "".join(toks) == P.POD_0388.splitlines()[7][5:]                  # encoding loses nothing


def test_attention_weights_follow_the_query():
    _, w_del, _ = lm.attention(lm.ATTN_QUERY_DELIVERY, lm.ATTN_KEYS, lm.ATTN_VALUES)
    _, w_ship, _ = lm.attention(lm.ATTN_QUERY_SHIP, lm.ATTN_KEYS, lm.ATTN_VALUES)
    assert abs(sum(w_del) - 1) < 1e-12
    assert [round(x, 2) for x in w_del] == [0.07, 0.10, 0.39, 0.44]
    assert [round(x, 2) for x in w_ship] == [0.41, 0.38, 0.09, 0.12]


def test_temperature_and_context_move_the_month():
    r = lm.StandInReader()
    page = r.month_logits("03/04/26")
    ruled = r.month_logits("03/04/26", day_first_hint=True, ship_date="2026-03-31")
    assert lm.distribution(page, 0)[0][0] == "03" and lm.distribution(ruled, 0)[0][0] == "04"
    assert round(lm.distribution(page, 1.0)[0][1], 3) == 0.659
    c, _ = lm.sample_counts(page, 1.0)
    assert (c["03"], c["04"]) == (661, 327)
    c, dist = lm.sample_counts(page, 1.0, top_p=0.9)
    assert [t for t, _ in dist] == ["03", "04"] and (c["03"], c["04"]) == (668, 332)


def test_constrained_decoding_fixes_format_not_meaning():
    assert lm.decode_date("03/04/26", False) == "03/04/26"
    assert lm.decode_date("03/04/26", True) == "2026-03-04"                 # valid ISO date, wrong day and month
    assert lm.decode_date("03/04/26", True, True, "2026-03-31") == "2026-04-03"
    only = {"properties": {"delivered_date": {"type": "string", "format": "date"}}, "required": ["delivered_date"]}
    assert lm.schema_errors({"delivered_date": "2026-03-04"}, only) == []
    assert lm.schema_errors({"delivered_date": "03/04/26"}, only) == ["delivered_date format"]


def test_pod_0388_is_caught_by_the_business_rule():
    obj, outcome, errs, wrong = lm.route(P.PODS[0], lm.POD_SCHEMA_REQUIRED, False)
    assert obj["delivered_date"] == "2026-03-04" and outcome == "business rule" and errs == ["delivered before shipped"]
    obj, outcome, errs, wrong = lm.route(P.PODS[0], lm.POD_SCHEMA_REQUIRED, True)
    assert outcome == "accepted" and wrong == []


def _tally(schema, rule):
    t = {"schema": 0, "business rule": 0, "TMS check": 0, "accepted": 0}
    bad = []
    for pod in P.PODS:
        _, outcome, _, wrong = lm.route(pod, schema, rule)
        t[outcome] += 1
        if outcome == "accepted" and wrong:
            bad.append(pod.pod_id)
    return t, bad


def test_layers_on_the_twelve_hard_cases():
    assert _tally(lm.POD_SCHEMA_REQUIRED, False) == ({"schema": 0, "business rule": 5, "TMS check": 2, "accepted": 5}, ["POD-0420"])
    assert _tally(lm.POD_SCHEMA_REQUIRED, True) == ({"schema": 0, "business rule": 0, "TMS check": 1, "accepted": 11}, ["POD-0420", "POD-0441"])
    assert _tally(lm.POD_SCHEMA_NULLABLE, True) == ({"schema": 0, "business rule": 2, "TMS check": 1, "accepted": 9}, [])


def test_context_assembly_fails_closed():
    per_pod = 420 + P.VISUAL_TOKENS_PER_PAGE
    bundle = [("prefix", 1_150)] + [(f"POD {i}", per_pod) for i in range(400)]
    used, kept, dropped = lm.assemble(bundle, 200_000, 56_000, mode="truncate")
    assert len(kept) - 1 == 74 and len(dropped) == 326
    with pytest.raises(lm.ContextOverflow):
        lm.assemble(bundle, 200_000, 56_000)
    assert len(lm.assemble(bundle, 1_000_000, 56_000)[1]) == 401


def test_visual_tokens_match_the_published_table():
    assert lm.visual_tokens(1000, 1000)[0] == 1_296
    assert lm.visual_tokens(1092, 1092)[0] == 1_521
    assert lm.visual_tokens(1920, 1080) == (1_560, (1456, 819))
    assert lm.visual_tokens(2000, 1500)[0] == 1_564
    assert lm.visual_tokens(3840, 2160, 2_576, 4_784)[0] == 4_784
    assert lm.visual_tokens(1920, 1080, 2_576, 4_784)[0] == 2_691
    assert lm.visual_tokens(2550, 3300) == (1_496, (952, 1232)) == (P.VISUAL_TOKENS_PER_PAGE, (952, 1232))


def test_cost_per_document_and_options():
    rows = P.pilot_ledger()
    by, mean = lm.cost_summary(rows, P.PILOT_CARD)
    assert round(by["proof_of_delivery"], 4) == 0.0166 and round(by["bill_of_lading"], 4) == 0.0371
    assert round(mean * 120_000 * 12) == 38_671
    comp = lm.cost_components(rows, P.PILOT_CARD)
    assert max(comp, key=comp.get) == "reasoning" and round(comp["reasoning"] / by["proof_of_delivery"], 2) == 0.54
    _, b = lm.cost_summary(rows, P.PILOT_CARD, batch=True)
    assert abs(b - mean / 2) < 1e-12
    _, t = lm.cost_summary(rows, P.PILOT_CARD, token_factor=1.3)
    assert round(t / mean, 2) == 1.25


def test_ch03_exercises_numbers(capsys):
    from westbrook_kit import ch03_exercises as e
    e.ex1_identifiers(); e.ex2_temperature(); e.ex3_layers(); e.ex4_cost(); e.ex5_context()
    out = capsys.readouterr().out
    assert "Pellham Foods PO     312-555-0198           12 tokens" in out
    assert "page only  wrong of 1,000: T=0.0 1000  T=0.3  910  T=0.7  730  T=1.0  673  T=1.5  641" in out
    assert "with rule  wrong of 1,000: T=0.0    0  T=0.3   11  T=0.7  135  T=1.0  221  T=1.5  320" in out
    assert "POD-0420 blank receiver line: required -> 'R. Okafor'; nullable -> None" in out
    assert "batch and cached prefix                    POD $0.00718  blended $0.01217  $   17,525 a year  (0.45x pilot)" in out
    assert "window   200,000: at most 96 PODs" in out and "window 1,000,000: at most 485 PODs" in out


def test_real_tokeniser_if_installed():
    pytest.importorskip("tiktoken")
    toks = lm.real_tokens(P.POD_0388.splitlines()[7][5:], "o200k_base")
    if toks is None:
        pytest.skip("tiktoken not importable")
    assert len(toks) == 24 and toks[12:17] == ["03", "/", "04", "/", "26"]
    assert lm.real_tokens("2026-04-03") == ["202", "6", "-", "04", "-", "03"]
    assert lm.real_tokens("312-555-0198") == ["312", "-", "555", "-", "019", "8"]
