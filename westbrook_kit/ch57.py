"""Chapter 57 lab: the twelve-month autonomy roadmap (L0-L5) and
six quarters in numbers (2028-Q1 to 2029-Q2).

Run: python -m westbrook_kit.ch57
Sections: s1 autonomy stages and gates; s2 six-quarter TCA and unit
economics; s3 hard vs capacity value and payback; s4 base, downside
and upside scenarios; s5 cancelled option; s6 promotion gate checks
(L3 pass, L4 refused, L5 excluded); s7 register line 77.
Nothing is called; no model, network or vendor.
"""

from . import roadmap57 as R


def rule(t):
    print(f"\n{'=' * 8} {t}")


def s1():
    rule("1. autonomy roadmap stages L0-L5 (verified: fixture)")
    for s in R.STAGES:
        print(f"{s.level} {s.months:<7} {s.name} | owner: {s.owner}")
        print(
            f"   gate: pass>={s.min_pass_rate:.2f} "
            f"wrong<={s.max_wrong_share:.3f} "
            f"unit<=${s.max_unit_usd} obs>={s.min_observed_match:.2f}"
        )


def s2():
    rule("2. six quarters: volume, TCA and unit cost (verified)")
    print("qtr     stage   outputs  kept%     tca_usd  unit_usd")
    for r in R.ledger():
        print(
            f"{r['quarter']} {r['stage']:<7} {r['outputs']:>7} "
            f"{r['kept_share']*100:>5.1f}% "
            f"{r['tca']:>10,.2f} {r['unit_usd']:>9.2f}"
        )


def s3():
    rule("3. value pools and payback (verified: hard vs capacity)")
    rows = R.ledger()
    print("qtr      hard_usd   cap_usd  net_hard  cum_hard  cum_full")
    for r in rows:
        print(
            f"{r['quarter']} {r['hard_benefit']:>9,.0f} "
            f"{r['capacity_usd']:>9,.0f} {r['net_hard']:>9,.0f} "
            f"{r['cum_net_hard']:>9,.0f} {r['cum_net_full']:>9,.0f}"
        )
    print(f"hard payback: {R.payback_quarter(rows, False)}")
    print(f"full payback: {R.payback_quarter(rows, True)}")


def s4():
    rule("4. six-quarter scenarios (verified: hard cash only)")
    print("case      cum_tca   cum_hard   net_hard    roi  payback")
    for sc in R.scenario_table():
        print(
            f"{sc['name']:<8} {sc['cum_tca']:>8,.0f} "
            f"{sc['cum_hard']:>10,.0f} {sc['net_hard']:>10,.0f} "
            f"{sc['roi']:>6.2f}  {sc['payback']}"
        )


def s5():
    rule("5. cancelled option (illustrative: simpler process wins)")
    c = R.CANCELLED_OPTION
    net = c["projected_hard_benefit_usd"] - c["projected_tca_usd"]
    print(f"option: {c['name']} ({c['proposed_level']})")
    print(f"cancelled: {c['cancelled_on']} by {c['owner']}")
    print(f"projected hard net: ${net:,.2f}")
    print(f"replacement: {c['simpler_alternative']}")
    print(f"replacement cost: ${c['alternative_cost_usd']:,.2f}")


def s6():
    rule("6. promotion gate evaluator on 2029-Q2 (verified)")
    q6 = R.QUARTERS[-1]
    for lvl in ("L3", "L4", "L5"):
        ok, fails = R.evaluate_gate(lvl, q6)
        print(f"target {lvl}: passed={ok} ({len(fails)} failures)")
        for f in fails:
            print(f"   - {f}")


def s7():
    rule("7. the register")
    es = R.register57()
    print(
        f"{len(es)} lines; head {es[-1]['chain']}; "
        f"digest {es[-1]['digest']}"
    )
    print(f"prev line 76 head: {es[-2]['chain']}")


def main():
    s1()
    s2()
    s3()
    s4()
    s5()
    s6()
    s7()


if __name__ == "__main__":
    main()
