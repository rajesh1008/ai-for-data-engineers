"""Chapter 11 worked exercises.

Run: python -m westbrook_kit.ch11_exercises
11.1 a topic's history under plain and transitive modes; 11.2 grade
a contract a model drafted; 11.3 Q02's validation horizon; 11.4
Harrow & Pike's tax change past a dbt contract; 11.5 Saltmarsh's
one-page contract and its test. No model is called (the drafted
contract comes from a rule-based stand-in); all data synthetic.
"""
from . import contracts as C
from . import streams as S


def main():
    print("Exercise 11.1: three versions of carrier_estimate")
    modes = ("BACKWARD", "BACKWARD_TRANSITIVE", "FULL")
    print("version                          BACKWARD  TRANSITIVE"
          "      FULL")
    for name, res in C.history_check(modes):
        print(f"{name:<31}" + "".join(
            f"{'accept' if ok else 'reject':>11}" for ok, _ in res))
        for ok, probs in res:
            for p in sorted(set(probs)):
                print(f"    {p}")
            if probs:
                break

    print("Exercise 11.2: grade a contract drafted from 50 samples")
    v1 = [C.payload(m, 1) for m in S.estimate_day()
          if m.carrier == C.RIDGEWAY][:50]
    d = C.draft_contract(v1)
    for f, t, req in d["fields"]:
        print(f"  {f:<12} {t:<10} {'required' if req else 'optional'}")
    said, ndt, fail = C.grade_draft(d, v1)
    print(f"says {len(said)} of 7 ({', '.join(said)}); date-time fields "
          f"{ndt}")
    print(f"values that fail if format is asserted: {fail} of "
          f"{ndt * len(v1)}; as an annotation: 0")

    print("Exercise 11.3: Q02 validation by horizon (within 30 min)")
    M = S.estimate_day()
    act = C.actual_arrivals(M)
    print("horizon  " + "  ".join(f"{c.split()[0]:>10}"
                                  for c in S.CARRIERS))
    for h in (60, 120, 240):
        v = C.validate(M, act, horizon=h)
        print(f"{h:>4} min " + "  ".join(f"{v[c][2]:>10.1%}"
                                          for c in S.CARRIERS))

    print("Exercise 11.4: Harrow & Pike, order_total without tax from 18:00")
    print(f"dbt contract breaking changes: "
          f"{len(C.dbt_contract_check(C.REV_COLUMNS, C.REV_COLUMNS))}")
    truth, got, gap = C.harrow_tax_change()
    print(f"revenue ${truth:,.0f}; table ${got:,.0f}; gap ${gap:,.0f}")
    print(f"reconciliation tolerance ${C.TOLERANCE:,}: "
          f"{'fail' if gap > C.TOLERANCE else 'pass'}")

    print("Exercise 11.5: Saltmarsh, one page and one test")
    rows, bad = C.saltmarsh_test()
    print(f"contract lines {len(C.SALTMARSH_CONTRACT.splitlines())}; "
          f"rows tested {rows:,}; failing {len(bad)}")
    for ref, why in bad:
        print(f"  {ref} {why}")


if __name__ == "__main__":
    main()
