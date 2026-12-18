"""Chapter 3 worked exercises. Run: python -m westbrook_kit.ch03_exercises
All "model" behaviour comes from the deterministic stand-in in lm.py."""
from . import lm
from . import pods as P


def ex1_identifiers():
    print("== Exercise 3.1: how do Westbrook's identifiers tokenise? (kit BPE, 300 merges)")
    merges = lm.train_bpe(lm.training_texts(), n_merges=300)
    for label, ident in P.IDENTIFIERS:
        toks = lm.encode(ident, merges)
        print(f"{label:<20} {ident:<22} {len(toks):>2} tokens: {' | '.join(toks)}")


def ex2_temperature():
    print("== Exercise 3.2: how often is the month wrong? (POD-0388, truth 04; 1,000 samples per setting, seed 3)")
    reader = lm.StandInReader()
    for label, kw in (("page only", {}), ("with rule", dict(day_first_hint=True, ship_date="2026-03-31"))):
        s = reader.month_logits("03/04/26", **kw)
        cells = []
        for T in (0.0, 0.3, 0.7, 1.0, 1.5):
            counts, _ = lm.sample_counts(s, T)
            cells.append(f"T={T:.1f} {1000 - counts['04']:>4}")
        print(f"{label:<10} wrong of 1,000: " + "  ".join(cells))


def ex3_layers():
    print("== Exercise 3.3: which layer catches what? (twelve hard-case PODs)")
    configs = (("A required receiver, no rule", lm.POD_SCHEMA_REQUIRED, False),
               ("B required receiver, rule", lm.POD_SCHEMA_REQUIRED, True),
               ("C nullable receiver, rule", lm.POD_SCHEMA_NULLABLE, True))
    for name, schema, hint in configs:
        tally = {"schema": 0, "business rule": 0, "TMS check": 0, "accepted": 0}
        wrong_accepted, detail = 0, []
        for pod in P.PODS:
            obj, outcome, errs, wrong = lm.route(pod, schema, hint)
            tally[outcome] += 1
            if outcome == "accepted" and wrong:
                wrong_accepted += 1
                detail.append(f"{pod.pod_id} {','.join(wrong)}")
        print(f"{name:<30} schema-invalid {tally['schema']}, stopped by rules {tally['business rule']}, "
              f"stopped by TMS {tally['TMS check']}, accepted {tally['accepted']}, accepted but wrong {wrong_accepted}"
              + (f" ({'; '.join(detail)})" if detail else ""))
    for pod in P.PODS:
        if pod.receiver is None:
            r_obj = lm.standin_extract(pod, lm.POD_SCHEMA_REQUIRED, True)
            n_obj = lm.standin_extract(pod, lm.POD_SCHEMA_NULLABLE, True)
            print(f"{pod.pod_id} blank receiver line: required -> {r_obj['received_by']!r}; nullable -> {n_obj['received_by']!r}")


def ex4_cost():
    print("== Exercise 3.4: what changes the bill? (pilot ledger; 52,000 PODs and 120,000 documents a month)")
    rows = P.pilot_ledger()
    base_by, base = lm.cost_summary(rows, P.PILOT_CARD)
    options = [
        ("pilot: middle tier, standard", dict(card=P.PILOT_CARD)),
        ("batch (half price, results within a day)", dict(card=P.PILOT_CARD, batch=True)),
        ("cached instruction prefix", dict(card=P.PILOT_CARD, cache_prefix=True)),
        ("batch and cached prefix", dict(card=P.PILOT_CARD, batch=True, cache_prefix=True)),
        ("tokeniser producing 30% more tokens", dict(card=P.PILOT_CARD, token_factor=1.3)),
        ("top tier, standard", dict(card="top tier")),
        ("small tier, standard", dict(card="small tier")),
    ]
    for name, kw in options:
        card = kw.pop("card")
        by, mean = lm.cost_summary(rows, card, **kw)
        print(f"{name:<42} POD ${by['proof_of_delivery']:.5f}  blended ${mean:.5f}  "
              f"${mean * 120_000 * 12:>9,.0f} a year  ({mean / base:.2f}x pilot)")
    no_reason = [dict(r, reasoning=0) for r in rows]
    by, mean = lm.cost_summary(no_reason, P.PILOT_CARD)
    print(f"{'reasoning switched off (accuracy unknown)':<42} POD ${by['proof_of_delivery']:.5f}  blended ${mean:.5f}  "
          f"${mean * 120_000 * 12:>9,.0f} a year  ({mean / base:.2f}x pilot)")
    small_4x = [dict(r, reasoning=r["reasoning"] * 4, attempts=r["attempts"] + (1 if i % 5 == 0 else 0)) for i, r in enumerate(rows)]
    by, mean = lm.cost_summary(small_4x, "small tier")
    print(f"{'small tier, 4x reasoning, 20% more retries':<42} POD ${by['proof_of_delivery']:.5f}  blended ${mean:.5f}  "
          f"${mean * 120_000 * 12:>9,.0f} a year  ({mean / base:.2f}x pilot)")
    pod_fields = 4
    print(f"model cost per POD field read: ${base_by['proof_of_delivery'] / pod_fields:.5f}")


def ex5_context():
    print("== Exercise 3.5: how many PODs fit in one request?")
    per_pod_in, per_pod_out, prefix = 420 + P.VISUAL_TOKENS_PER_PAGE, 140, 1_150
    for window in (200_000, 1_000_000):
        n = (window - prefix) // (per_pod_in + per_pod_out)
        print(f"window {window:>9,}: at most {n} PODs (input {per_pod_in:,} + output {per_pod_out} tokens each, prefix {prefix:,})")
    rivals = 399
    print(f"in a 400-POD request, every delivery date shares the context with {rivals} other dates in the same format")


if __name__ == "__main__":
    ex1_identifiers(); ex2_temperature(); ex3_layers(); ex4_cost(); ex5_context()
