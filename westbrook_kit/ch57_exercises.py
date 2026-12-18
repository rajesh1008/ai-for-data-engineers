"""Chapter 57 exercises: four checks on the roadmap and six-quarter
ledger. Nothing is called; no model, network or vendor."""

from dataclasses import replace
from decimal import Decimal

from . import roadmap57 as R


def ex1():
    print("57.1 Saltmarsh Freight: L4 gate after closing 5 of 6 gaps")
    q6 = R.QUARTERS[-1]
    q_almost = replace(
        q6,
        pass_rate=0.965,
        wrong_share=0.004,
        p95_ms=2400,
        freshness_sla=0.996,
        clean_quarters=2,
        observed_match=0.960,  # still below 0.980
    )
    ok, fails = R.evaluate_gate("L4", q_almost)
    print(f"passed={ok}; fails={fails}")


def ex2():
    print("57.2 Harrow & Pike: unit cost if review labor is omitted")
    q6 = R.QUARTERS[-1]
    full_u = R.unit_cost(q6)
    no_rev = replace(q6, review_rework_usd=Decimal("0.00"))
    omit_u = R.unit_cost(no_rev)
    diff = R.money(full_u - omit_u)
    print(f"full TCA unit=${full_u}; omitted=${omit_u}; gap=${diff}")


def ex3():
    print("57.3 Calder Mutual: downside with 10% lower volume")
    rows = R.scenario_table(
        scenarios=(("stress", Decimal("0.65"), Decimal("1.25")),)
    )
    r = rows[0]
    print(
        f"net_hard=${r['net_hard']:,.0f}; roi={r['roi']:.2f}; "
        f"payback={r['payback']}"
    )


def ex4():
    print("57.4 Penrose Cloud: refusal rate drops below L3 floor")
    q6 = R.QUARTERS[-1]
    q_silent = replace(q6, refusal_rate=0.020)
    ok, fails = R.evaluate_gate("L3", q_silent)
    print(f"passed={ok}; fails={fails}")


def main():
    ex1()
    ex2()
    ex3()
    ex4()


if __name__ == "__main__":
    main()
