"""Chapter 7 worked exercises.

Run: python -m westbrook_kit.ch07_exercises
7.1 agreement before and after merging two question types; 7.2 which ranks the sample can tell apart;
7.3 the release analysis; 7.4 green but stale; 7.5 Harrow & Pike's sixty questions and the vacuous test.
"""
from collections import Counter

from . import question_bank as Q
from . import readiness as D


def merged(pairs, a, b):
    return [(x if x != b else a, y if y != b else a) for x, y in pairs]


def ex71():
    print("== Exercise 7.1: agreement before and after merging Q02 into Q01")
    pairs = Q.double_coded()
    po, pe, k = Q.cohen_kappa(pairs)
    print(f"16 types: observed {100 * po:.1f}%, kappa {k:.2f}")
    po2, pe2, k2 = Q.cohen_kappa(merged(pairs, "Q01", "Q02"))
    print(f"15 types (Q01+Q02 as 'status'): observed {100 * po2:.1f}%, kappa {k2:.2f}")
    rows = {r.qid + r.customer[0]: r.status for r in D.build()}
    print(f"but Q01 Halvorsen is {rows['Q01H']} and Q02 Halvorsen is {rows['Q02H']}: the merge hides the line "
          "between an answerable and an unanswerable question")


def ex72():
    print("== Exercise 7.2: which neighbouring ranks can the sample tell apart? (95% Wilson intervals)")
    ranked = sorted(Q.QUESTION_TYPES, key=lambda q: -Q.total(q))
    for a, b in zip(ranked, ranked[1:]):
        ka, kb = Q.total(a), Q.total(b)
        la, ha = Q.wilson(ka, Q.SAMPLE_SIZE)
        lb, hb = Q.wilson(kb, Q.SAMPLE_SIZE)
        verdict = "distinct" if lb > ha or hb < la else "overlap"
        if ka >= 29:
            print(f"{a.qid} {ka:>2} ({100 * la:4.1f}-{100 * ha:4.1f}) vs {b.qid} {kb:>2} "
                  f"({100 * lb:4.1f}-{100 * hb:4.1f}): {verdict}")


def ex73():
    print("== Exercise 7.3: release analysis (contacts released if one item alone were fixed)")
    rows = D.build()
    for item, owner, date, n, alone in sorted(D.holders(rows), key=lambda x: (-x[4], -x[3])):
        if alone:
            print(f"{item:<27} {owner:<15} {date}: blocks {n}, releases {alone}")
    z = [h[0] for h in D.holders(rows) if not h[4]]
    print(f"releases nothing on its own: {', '.join(z)}")


def ex74():
    print("== Exercise 7.4: green but stale (Q08 stock on hand, 2026-06-04 10:15)")
    tab = D.tables()["warehouse_inventory"]
    print(f"warehouse_inventory flags: contract {tab.contract}, content freshness check {tab.fresh_check}, "
          f"entitlement {tab.entitlement}, validated {tab.validated}, lineage {tab.lineage}")
    stalled = dict(D.LAST_LOAD_0603, **{"WMS inventory count": "2026-06-03 08:15"})
    for when in ("2026-06-03 09:00", "2026-06-04 10:15"):
        rows = {(r.qid, r.customer): r for r in D.build(when, stalled)}
        r = rows[("Q08", "Pellham Foods")]
        print(f"as of {when}: {r.status}" + "".join(f"\n    {b.prop}: {b.why} [{b.owner}]" for b in r.blocks))


def harrow_summary(label):
    src = D.harrow_sources()
    ready = [s for s in src if not D.source_blocks(s, src)]
    reg = D.harrow_register()
    fams = Counter(f for _, f, _, _ in reg)
    rfam = Counter(f for _, f, _, b in reg if not b)
    print(f"{label}: sources ready {len(ready)} of {len(src)} ({', '.join(ready)}); questions ready "
          f"{sum(rfam.values())} of {len(reg)}")
    print("    " + "; ".join(f"{f} {rfam[f]}/{fams[f]}" for f in fams))
    return reg


def ex75():
    print("== Exercise 7.5: Harrow & Pike, forty sources and sixty questions")
    src = D.harrow_sources()
    ownerless = [s for s in src if not src[s][0]]
    print(f"sources {len(src)}: ownerless {len(ownerless)}")
    reg = harrow_summary("with tests that can fail")
    rev = [b for _, f, _, b in reg if f == "revenue"]
    only = sum(1 for b in rev if len(b) == 1)
    print(f"revenue questions {len(rev)}: blocked only by reconciliation {only}; {rev[0][0]}")
    old = D.REQUIRE_TESTS_THAT_CAN_FAIL
    D.REQUIRE_TESTS_THAT_CAN_FAIL = False
    try:
        print(f"driver_roster tests: {src['driver_roster'][3]}")
        harrow_summary("counting any test")
    finally:
        D.REQUIRE_TESTS_THAT_CAN_FAIL = old


def main():
    ex71(); ex72(); ex73(); ex74(); ex75()


if __name__ == "__main__":
    main()
