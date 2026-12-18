"""Chapter 59 lab: Patterns, Anti-Patterns and Where This Is Going —
estate catalogue linter, Harrow & Pike audit, failure injection
(two revenues past a clean lint), golden-set migration two model
generations forward, renaming-cycle test, and register line 79.

Run: python -m westbrook_kit.ch59
Nothing is called; no model, network or vendor.
"""

from . import patterns59 as P59


def rule(t):
    print(f"\n{'=' * 8} {t}")


def s1():
    rule("1. twelve patterns that held (verified: fixture)")
    for p in P59.PATTERNS:
        print(f"{p.code}  ch{p.chapter_anchor:>02d}  {p.name:<48}  [{p.check_key}]")


def s2():
    rule("2. twelve anti-patterns and paired rules (verified: fixture)")
    for a in P59.ANTIPATTERNS:
        print(f"{a.code}  ->{a.paired_pattern}  [{a.failure_class:<11}]  {a.name}")


def s3():
    rule("3. estate audits and shadow-revenue failure injection (verified)")
    for est in (P59.WESTBROOK_ESTATE, P59.HARROW_PIKE_ESTATE, P59.SHADOW_TWO_REVENUES_ESTATE):
        res = P59.audit_estate_full(est)
        print(
            f"{res['estate']:<36}  rules={res['passed_rules']:>2}/{res['total_rules']}  "
            f"static_pass={str(res['static_pass']):<5}  two_rev={str(res['two_revenues_detected']):<5}  "
            f"delta=${res['revenue_delta_usd']:>10,.2f} ({res['revenue_delta_pct']:>4.2f}%)  "
            f"clean={res['overall_clean']}"
        )
        for f in res["findings"]:
            print(f"   finding: {f['code']} ({f['check_key']}): {f['name']}")


def s4():
    rule("4. golden set on model gen N+2: aggregate vs item-level (verified)")
    m = P59.evaluate_migration()
    print(
        f"items={m['total_items']} | gen_N strict={m['gen_n_pass']}/{m['total_items']} ({m['gen_n_pct']}%) | "
        f"gen_N+2 strict={m['gen_n2_strict_pass']}/{m['total_items']} ({m['gen_n2_strict_pct']}%, +{m['aggregate_delta_pp']} pp)"
    )
    print(
        f"gen_N+2 loose={m['gen_n2_loose_pass']}/{m['total_items']} ({m['gen_n2_loose_pct']}%, +{m['loose_delta_pp']} pp) | "
        f"improved={m['improved_count']} | regressed={m['regressed_count']} | gate_passed={m['gate_passed']}"
    )
    print(f"regressed items: {', '.join(m['regressed_ids'])}")
    print(f"  caught by typed/SQL contract : {', '.join(m['caught_by_contract_ids'])}")
    print(f"  missed by contract (silent!) : {', '.join(m['missed_by_contract_ids'])} | revenue shift=${m['silent_revenue_shift_usd']:,.2f}")


def s5():
    rule("5. renaming-cycle evaluation against four durable tests (verified)")
    print("era   label                                  score  verdict")
    for p in P59.RENAMING_PITCHES:
        r = P59.evaluate_layer_pitch(p)
        print(f"{r['era']}  {r['label']:<37}  {r['score']}/{r['max_score']}    {r['verdict']}")


def s6():
    rule("6. chapter 59 closing gate summary (verified)")
    s = P59.chapter59_summary()
    print(
        f"closing={s['closing_on']} | westbrook={s['westbrook_rules']} clean={s['westbrook_clean']} | "
        f"harrow_pike={s['harrow_pike_rules']} open={','.join(s['harrow_pike_findings'])}"
    )
    print(
        f"shadow_fi: static_pass={s['shadow_static_pass']} two_rev={s['shadow_two_revenues']} "
        f"delta=${s['shadow_delta_usd']:,.2f}"
    )
    print(
        f"migration: +{s['migration_delta_pp']} pp aggregate, {s['migration_regressed']} regressed "
        f"(contract={s['migration_contract_caught']}, silent={s['migration_contract_missed']}), "
        f"gate_passed={s['migration_gate_passed']}"
    )


def s7():
    rule("7. register line 79 (chaining from ch58 line 78) (verified)")
    reg = P59.register59()
    prev, cur = reg[-2], reg[-1]
    print(f"register lines={len(reg)} | prev(78)={prev['chain'][:12]} | head(79)={cur['chain'][:12]}")
    print(f"recorded={cur['recorded']} | digest={cur['digest'][:12]}")
    print(f"kind={cur['kind']}")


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
