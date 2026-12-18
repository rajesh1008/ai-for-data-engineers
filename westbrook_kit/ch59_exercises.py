"""Chapter 59 worked exercises (synthetic companies Alder & Finch,
Brampton Freight, Cromwell Marine, Dunmore Logistics).

Run: python -m westbrook_kit.ch59_exercises
"""

from decimal import Decimal
from . import patterns59 as P59


def ex59_1():
    print("======== 59.1 Alder & Finch: clean static lint, two revenues in production")
    est = P59.EstateConfig(
        name="Alder & Finch Logistics",
        flags={r.check_key: True for r in P59.PATTERNS},
        finance_revenue_usd=P59.money("9150200.00"),
        bi_revenue_usd=P59.money("8934700.00"),
        late_credit_filter_note="regional dashboard strips detention credits after governed mart",
    )
    res = P59.audit_estate_full(est)
    print(f"static_pass={res['static_pass']} ({res['passed_rules']}/{res['total_rules']}) | two_rev={res['two_revenues_detected']}")
    print(f"finance=${est.finance_revenue_usd:,.2f} | bi=${est.bi_revenue_usd:,.2f} | delta=${res['revenue_delta_usd']:,.2f} ({res['revenue_delta_pct']}%)")
    print(f"overall_clean={res['overall_clean']} -> static lint alone misses downstream overrides")


def ex59_2():
    print("\n======== 59.2 Brampton Freight: strict vs loose grading on a model migration")
    m = P59.evaluate_migration(max_regressed_items=0)
    m_loose_blind = P59.evaluate_migration(max_regressed_items=5)
    print(f"aggregate strict gain=+{m['aggregate_delta_pp']} pp | aggregate loose gain=+{m['loose_delta_pp']} pp")
    print(f"strict zero-regression gate: passed={m['gate_passed']} (blocks {m['regressed_count']} regressed items)")
    print(f"permissive ceiling (<=5):    passed={m_loose_blind['gate_passed']} (ships ${m['silent_revenue_shift_usd']:,.2f} silent revenue drift)")


def ex59_3():
    print("\n======== 59.3 Cromwell Marine: scoring a 'Context Layer 2.0' vendor pitch")
    pitch = P59.LayerPitch("Vendor Context Layer 2.0", "2027", True, False, True, False)
    r = P59.evaluate_layer_pitch(pitch)
    print(f"pitch={r['label']} ({r['era']}) | score={r['score']}/{r['max_score']} | verdict={r['verdict']}")
    print("missing: query_time_enforced=False, deterministic_test_gate=False -> steering without enforcement")


def ex59_4():
    print("\n======== 59.4 Dunmore Logistics: remediation order for Harrow & Pike's three open findings")
    hp = P59.audit_estate_full(P59.HARROW_PIKE_ESTATE)
    order = ["P02", "P06", "P12"]
    print(f"open findings: {[f['code'] for f in hp['findings']]} | revenue_delta=${hp['revenue_delta_usd']:,.2f}")
    for rank, code in enumerate(order, 1):
        rule = next(r for r in P59.PATTERNS if r.code == code)
        print(f"  priority {rank}: {rule.code} ({rule.name}): enforces {rule.enforces}")


def main():
    ex59_1()
    ex59_2()
    ex59_3()
    ex59_4()


if __name__ == "__main__":
    main()
