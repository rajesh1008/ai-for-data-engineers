"""Chapter 3 lab: follow one proof of delivery through a language model, token by token.

Run: python -m westbrook_kit.ch03
Sections: 1 tokens, 2 attention, 3 next-token scores and sampling, 4 decoding and validation,
5 context budget, 6 cost per token and per document.
Every "model" output here comes from the deterministic stand-in in lm.py, not from a real model.
"""
from . import lm
from . import pods as P

DATE_ONLY = {"properties": {"delivered_date": {"type": "string", "format": "date"}}, "required": ["delivered_date"]}


def main():
    print("== 1. Tokens")
    merges = lm.train_bpe(lm.training_texts(), n_merges=300)
    print("first merges learned:", ", ".join(repr(a + b) for a, b in merges[:12]))
    line = P.POD_0388.splitlines()[7][5:]          # without the OCR handwriting marker
    toks = lm.encode(line, merges)
    print(f"line 8 ({len(line)} characters) -> {len(toks)} tokens:")
    print(" | ".join(toks))
    whole = lm.encode(P.POD_0388, merges)
    print(f"whole page: {len(P.POD_0388):,} characters, {len(P.POD_0388.split()):,} words, {len(whole):,} kit-BPE tokens")

    print("== 2. Attention: which context tokens does the query look at?")
    for name, q in (("delivery-date query", lm.ATTN_QUERY_DELIVERY), ("ship-date query", lm.ATTN_QUERY_SHIP)):
        scores, w, out = lm.attention(q, lm.ATTN_KEYS, lm.ATTN_VALUES)
        cells = "  ".join(f"{t} {x:.2f}" for t, x in zip(lm.ATTN_TOKENS, w))
        print(f"{name:<20} weights: {cells}")

    print("== 3. Scores for the month token of the delivery date (stand-in)")
    reader = lm.StandInReader()
    for label, kw in (("page only", {}), ("with consignee rule and ship date", dict(day_first_hint=True, ship_date="2026-03-31"))):
        s = reader.month_logits("03/04/26", **kw)
        print(f"{label}: scores " + ", ".join(f"{t} {v:+.1f}" for t, v in s.items()))
        for T in (0.0, 0.7, 1.0):
            counts, dist = lm.sample_counts(s, T)
            top = ", ".join(f"{t} {p:.3f}" for t, p in dist[:3])
            print(f"   T={T:.1f}: p = {top}; 1,000 samples: 03 x{counts['03']}, 04 x{counts['04']}, other x{1000 - counts['03'] - counts['04']}")
        counts, dist = lm.sample_counts(s, 1.0, top_p=0.9)
        print(f"   T=1.0, top-p 0.9: kept {[t for t, _ in dist]}; 1,000 samples: 03 x{counts['03']}, 04 x{counts['04']}")

    print("== 4. Decoding the date, then validating POD-0388")
    for hint in (False, True):
        u = lm.decode_date("03/04/26", False, hint, "2026-03-31")
        c = lm.decode_date("03/04/26", True, hint, "2026-03-31")
        print(f"rule={hint!s:<5}  unconstrained: {u!r:<11} schema errors {lm.schema_errors({'delivered_date': u}, DATE_ONLY)}"
              f"  constrained: {c!r} schema errors {lm.schema_errors({'delivered_date': c}, DATE_ONLY)}")
    pod = P.PODS[0]
    for hint in (False, True):
        obj, outcome, errs, wrong = lm.route(pod, lm.POD_SCHEMA_REQUIRED, day_first_rule=hint)
        print(f"rule={hint!s:<5}  {obj}  -> {outcome}; {'; '.join(errs) or 'no errors'}")

    print("== 5. Context budget")
    one = [("instructions and schema", 1_150), ("OCR text", 420), ("page image", P.VISUAL_TOKENS_PER_PAGE)]
    used, kept, _ = lm.assemble(one, P.CONTEXT_WINDOW, reserve_output=1_200)
    print(f"one POD: {used:,} input tokens + 1,200 reserved for output and reasoning, of {P.CONTEXT_WINDOW:,}")
    per_pod = 420 + P.VISUAL_TOKENS_PER_PAGE
    bundle = [("instructions and schema", 1_150)] + [(f"POD {i + 1}", per_pod) for i in range(400)]
    for window in (200_000, 1_000_000):
        used, kept, dropped = lm.assemble(bundle, window, reserve_output=400 * 140, mode="truncate")
        print(f"400 PODs in one request, window {window:,}: truncating client keeps {len(kept) - 1}, drops {len(dropped)} silently")
        try:
            lm.assemble(bundle, window, reserve_output=400 * 140)
            print("   fail-closed assembler: request accepted")
        except lm.ContextOverflow as e:
            print(f"   fail-closed assembler refuses: {e}")

    print("== 6. Cost per document (pilot ledger, 1,000 PODs and 1,000 BoLs, middle-tier list prices)")
    rows = P.pilot_ledger()
    by, mean = lm.cost_summary(rows, P.PILOT_CARD)
    comp = lm.cost_components(rows, P.PILOT_CARD)
    for k, v in comp.items():
        print(f"POD {k:<34} ${v:.5f}  ({v / by['proof_of_delivery']:.0%})")
    print(f"POD ${by['proof_of_delivery']:.4f}  BoL ${by['bill_of_lading']:.4f}  blended ${mean:.4f}")
    print(f"at 120,000 documents a month: ${mean * 120_000 * 12:,.0f} a year (Chapter 2 used $0.03, ${0.03 * 120_000 * 12:,.0f})")


def real_tokeniser():
    """Optional section: the same strings through tiktoken (a real tokeniser, not a model)."""
    import tiktoken
    print(f"== Real tokeniser run: tiktoken {tiktoken.__version__}")
    line = P.POD_0388.splitlines()[7][5:]
    for enc in ("o200k_base", "cl100k_base"):
        toks = lm.real_tokens(line, enc)
        print(f"{enc}: line 8 -> {len(toks)} tokens: {' | '.join(toks)}")
        page = lm.real_tokens(P.POD_0388, enc)
        print(f"{enc}: whole page -> {len(page)} tokens")
    for label, ident in P.IDENTIFIERS:
        toks = lm.real_tokens(ident, "o200k_base")
        print(f"o200k_base {label:<20} {ident:<22} {len(toks):>2} tokens: {' | '.join(toks)}")


if __name__ == "__main__":
    import sys
    real_tokeniser() if "--real-tokeniser" in sys.argv else main()
